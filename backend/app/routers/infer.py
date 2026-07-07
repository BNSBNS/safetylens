"""POST /api/infer — auth-required, rate-limited inference proxy.

Resolves per-site config (workspace/workflow/mode) from the DB, falls back to the
server defaults, calls Roboflow, and emits a structured log line tagged with
site_id / camera_id."""
import asyncio

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from ..constants import VIOLATION_CLASS
from ..db import get_session
from ..logging_util import log_event
from ..models import EvalRecord, SiteConfig, User, Zone
from ..ratelimit import limiter
from ..roboflow import run_inference
from ..schemas import InferRequest, WorkflowParams
from ..security import get_current_user
from ..settings import get_settings

_settings = get_settings()
router = APIRouter(prefix="/api", tags=["inference"])


def _verdict(payload, threshold):
    """Would this frame's predictions count as a violation at the site threshold?

    Prefers the workflow block's compliance_summary verdict when available (it
    incorporates min_violation_count and zone_risk_level). Falls back to a raw
    prediction scan for workflows without the custom block.
    """
    cs = payload.get("compliance_summary")
    if cs and "verdict" in cs:
        return cs["verdict"] == "violation"
    return any(
        p.get("class") == VIOLATION_CLASS and p.get("confidence", 0) >= threshold
        for p in payload.get("predictions") or []
    )


def _record_eval(session, site_id, threshold, results):
    (s1, p1), (s2, p2) = results
    session.add(EvalRecord(
        site_id=site_id,
        ok_v1=s1 == 200, ok_v2=s2 == 200,
        latency_ms_v1=p1.get("_latencyMs"), latency_ms_v2=p2.get("_latencyMs"),
        detections_v1=len(p1.get("predictions") or []),
        detections_v2=len(p2.get("predictions") or []),
        violation_v1=_verdict(p1, threshold), violation_v2=_verdict(p2, threshold),
    ))
    session.commit()


_VALID_RISK_LEVELS = {"low_risk", "normal", "high_risk"}


def _resolve_workflow_params(cfg: SiteConfig | None, zone: Zone | None, zone_name: str) -> WorkflowParams:
    risk = zone.risk_level if zone and zone.risk_level in _VALID_RISK_LEVELS else "normal"
    return WorkflowParams(
        confidence_threshold=cfg.confidence_threshold if cfg else 0.4,
        zone_name=zone_name,
        zone_risk_level=risk,
        min_violation_count=zone.min_violation_count if zone else 1,
        compliance_target=zone.compliance_target if zone else 1.0,
    )


@router.post("/infer")
@limiter.limit("10/second")
async def infer(
    request: Request,
    body: InferRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    cfg = session.exec(
        select(SiteConfig).where(SiteConfig.site_id == body.site_id)
    ).first()

    zone_name = body.zone_name or "default"
    zone = session.exec(
        select(Zone).where(Zone.site_id == body.site_id, Zone.zone_name == zone_name)
    ).first()
    wp = _resolve_workflow_params(cfg, zone, zone_name)

    mode = body.mode or (cfg.deployment_mode if cfg else "cloud")
    version = body.version or 1
    workspace = cfg.workspace if cfg else None
    workflow = cfg.workflow_id if cfg else None
    fallback = bool(cfg and cfg.fallback_to_cloud)
    shadow = bool(cfg and cfg.shadow_enabled and _settings.roboflow_workflow_id_v2)

    if shadow:
        results = await asyncio.gather(
            run_inference(image=body.image, mode=mode, version=1, workspace=workspace, workflow=workflow, fallback=fallback, workflow_params=wp),
            run_inference(image=body.image, mode=mode, version=2, workspace=workspace, workflow=workflow, fallback=fallback, workflow_params=wp),
        )
        _record_eval(session, body.site_id, cfg.confidence_threshold, results)
        status_code, payload = results[1] if version == 2 else results[0]
    else:
        status_code, payload = await run_inference(
            image=body.image,
            mode=mode,
            version=version,
            workspace=workspace,
            workflow=workflow,
            fallback=fallback,
            workflow_params=wp,
        )
    log_event(
        evt="infer",
        site_id=body.site_id,
        camera_id=body.camera_id,
        mode=mode,
        version=version,
        workflow=payload.get("_workflow"),
        served_by=payload.get("_servedBy"),
        shadow=shadow or None,
        status=status_code,
        latency_ms=payload.get("_latencyMs"),
    )
    return JSONResponse(status_code=status_code, content=payload)
