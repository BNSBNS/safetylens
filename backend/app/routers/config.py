"""Central config API. SiteConfig GET/PUT + Zone GET/PUT.

GET is open to any authed user (a device reading its config);
PUT is admin-only (changing a threshold or zone without redeploying to N boxes)."""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from ..db import get_or_create_siteconfig, get_session
from ..models import SiteConfig, User, Zone
from ..schemas import ZoneIn
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/api/config", tags=["config"])


_MUTABLE_FIELDS = frozenset({
    "camera_id", "deployment_mode", "workflow_id", "workspace",
    "confidence_threshold", "shadow_enabled", "fallback_to_cloud",
})


class SiteConfigIn(BaseModel):
    site_id: str
    camera_id: Optional[str] = None
    deployment_mode: Optional[str] = None
    workflow_id: Optional[str] = None
    workspace: Optional[str] = None
    confidence_threshold: Optional[float] = Field(None, ge=0.0, le=1.0)
    shadow_enabled: Optional[bool] = None
    fallback_to_cloud: Optional[bool] = None


@router.get("")
def get_config(
    site_id: str = "site-default",
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
):
    cfg = session.exec(select(SiteConfig).where(SiteConfig.site_id == site_id)).first()
    # Don't 404 a fresh deployment — hand back sane defaults so it still runs.
    return cfg or SiteConfig(site_id=site_id)


@router.put("")
def upsert_config(
    body: SiteConfigIn,
    session: Session = Depends(get_session),
    admin: User = Depends(require_admin),
):
    cfg = get_or_create_siteconfig(session, body.site_id)
    updates = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in updates.items():
        if key in _MUTABLE_FIELDS:
            setattr(cfg, key, value)
    cfg.config_version += 1  # devices poll for this and apply on change
    cfg.updated_at = datetime.now(timezone.utc)
    session.add(cfg)
    session.commit()
    session.refresh(cfg)
    return cfg


@router.get("/zones")
def list_zones(
    site_id: str = "site-default",
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
):
    return session.exec(select(Zone).where(Zone.site_id == site_id)).all()


@router.put("/zones")
def upsert_zone(
    body: ZoneIn,
    session: Session = Depends(get_session),
    admin: User = Depends(require_admin),
):
    zone = session.exec(
        select(Zone).where(Zone.site_id == body.site_id, Zone.zone_name == body.zone_name)
    ).first()
    if not zone:
        zone = Zone(site_id=body.site_id, zone_name=body.zone_name)
    zone.risk_level = body.risk_level
    zone.compliance_target = body.compliance_target
    zone.min_violation_count = body.min_violation_count
    zone.updated_at = datetime.now(timezone.utc)
    session.add(zone)

    cfg = get_or_create_siteconfig(session, body.site_id)
    cfg.config_version += 1
    cfg.updated_at = datetime.now(timezone.utc)
    session.add(cfg)

    session.commit()
    session.refresh(zone)
    return zone
