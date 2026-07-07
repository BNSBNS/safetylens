"""Fleet operations API — the admin /fleet page's backend. Edge liveness +
heartbeat history, shadow-eval summary, model registry/preload (the OTA "install"
step), and version promote/rollback (the rollout act)."""
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from ..db import get_or_create_siteconfig, get_session
from ..logging_util import log_event
from ..models import EvalRecord, Heartbeat, SiteConfig, User
from ..monitor import probe_edge
from ..security import get_current_user, require_admin
from ..settings import get_settings

_settings = get_settings()
router = APIRouter(prefix="/api/fleet", tags=["fleet"])

EVAL_WINDOW = 500  # summarize over the most recent N shadow frames


@router.get("/edge")
async def edge(
    user: User = Depends(get_current_user), session: Session = Depends(get_session)
):
    """Live probe of the local inference server + when it was last seen up."""
    probe = await probe_edge()
    last_up = session.exec(
        select(Heartbeat)
        .where(Heartbeat.status == "up")
        .order_by(Heartbeat.ts.desc())
    ).first()
    probe["last_seen"] = last_up.ts.isoformat() if last_up else None
    return probe


@router.get("/heartbeats")
def heartbeats(
    limit: int = 60,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    rows = session.exec(
        select(Heartbeat).order_by(Heartbeat.ts.desc()).limit(min(limit, 500))
    ).all()
    return list(reversed(rows))  # oldest→newest, ready for the uptime ticks


def _percentile(values: list[int | float], pct: float) -> int | float | None:
    if not values:
        return None
    values = sorted(values)
    return values[min(int(len(values) * pct), len(values) - 1)]


@router.get("/eval")
def eval_summary(
    site_id: str = "site-default",
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Per-version stats over recent shadow frames — the promote/rollback evidence."""
    rows = session.exec(
        select(EvalRecord)
        .where(EvalRecord.site_id == site_id)
        .order_by(EvalRecord.ts.desc())
        .limit(EVAL_WINDOW)
    ).all()

    def stats(ok, latency, detections, violation):
        oks = [r for r in rows if ok(r)]
        lats = [latency(r) for r in oks if latency(r) is not None]
        return {
            "requests": len(oks),
            "p50_latency_ms": _percentile(lats, 0.50),
            "p95_latency_ms": _percentile(lats, 0.95),
            "avg_detections": round(sum(detections(r) for r in oks) / len(oks), 2) if oks else None,
            "violation_rate": round(sum(violation(r) for r in oks) / len(oks), 3) if oks else None,
        }

    both_ok = [r for r in rows if r.ok_v1 and r.ok_v2]
    agree = sum(r.violation_v1 == r.violation_v2 for r in both_ok)
    return {
        "site_id": site_id,
        "frames": len(rows),
        "v1": stats(lambda r: r.ok_v1, lambda r: r.latency_ms_v1, lambda r: r.detections_v1, lambda r: r.violation_v1),
        "v2": stats(lambda r: r.ok_v2, lambda r: r.latency_ms_v2, lambda r: r.detections_v2, lambda r: r.violation_v2),
        "agreement": round(agree / len(both_ok), 3) if both_ok else None,
    }


@router.get("/models")
async def models(user: User = Depends(get_current_user)):
    """Proxy the edge box's model registry (what's loaded + VRAM)."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            res = await client.get(f"{_settings.roboflow_api_url_local}/model/registry")
        res.raise_for_status()
        return res.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Edge box unreachable: {exc}")


class PreloadRequest(BaseModel):
    model_id: str = Field(pattern=r"^[\w.-]+/\d+$")  # e.g. "hard-hat-detection/3"


@router.post("/models/preload")
async def preload_model(body: PreloadRequest, admin: User = Depends(require_admin)):
    """Pre-warm weights on the edge box BEFORE promoting — the staged-rollout
    'install' step (config flip is the 'commit'; the old weights stay cached)."""
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:  # first load downloads weights
            res = await client.post(
                f"{_settings.roboflow_api_url_local}/model/add",
                json={"model_id": body.model_id, "api_key": _settings.roboflow_api_key},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Edge box unreachable: {exc}")
    if res.status_code >= 400:
        raise HTTPException(status_code=res.status_code, detail=res.text[:300])
    log_event(evt="model_preloaded", model_id=body.model_id, by=admin.username)
    return res.json()


class PromoteRequest(BaseModel):
    site_id: str = "site-default"
    version: int  # 1 (rollback) | 2 (promote)


@router.post("/promote")
def promote(
    body: PromoteRequest,
    session: Session = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Point the site at workflow v1/v2 and bump config_version — dashboards pull
    the change on their next config poll. Workflow ids stay server-side."""
    workflow = {1: _settings.roboflow_workflow_id, 2: _settings.roboflow_workflow_id_v2}.get(body.version)
    if not workflow:
        raise HTTPException(status_code=400, detail="That version is not configured")

    cfg = get_or_create_siteconfig(session, body.site_id)
    cfg.workflow_id = workflow
    cfg.config_version += 1
    cfg.updated_at = datetime.now(timezone.utc)
    session.add(cfg)
    session.commit()
    session.refresh(cfg)
    log_event(evt="promote", site_id=body.site_id, version=body.version, workflow=workflow, by=admin.username)
    return cfg
