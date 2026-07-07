"""Database models. Kept deliberately small for the POC."""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    hashed_password: str
    is_admin: bool = False
    created_at: datetime = Field(default_factory=_now)


class SiteConfig(SQLModel, table=True):
    """Central, per-site configuration — the single source of truth that replaces
    hardcoded thresholds and "SSH into N boxes to tweak a value"."""

    id: Optional[int] = Field(default=None, primary_key=True)
    site_id: str = Field(index=True, unique=True)
    camera_id: str = "cam-1"
    deployment_mode: str = "local"  # 'cloud' | 'local'
    workflow_id: Optional[str] = None  # None → fall back to the server default
    workspace: Optional[str] = None  # None → fall back to the server default
    confidence_threshold: float = 0.4
    config_version: int = 1  # bumped on every PUT; devices apply on change (pull-based rollout)
    shadow_enabled: bool = False  # run v2 alongside v1 on every frame, record an EvalRecord
    fallback_to_cloud: bool = False  # local box unreachable → retry the frame on the cloud host
    updated_at: datetime = Field(default_factory=_now)


class Zone(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("site_id", "zone_name"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    site_id: str = Field(index=True)
    zone_name: str = "default"
    risk_level: str = "normal"
    compliance_target: float = 1.0
    min_violation_count: int = 1
    updated_at: datetime = Field(default_factory=_now)


class Heartbeat(SQLModel, table=True):
    """One probe of the local inference server. The fleet page reads the recent
    rows; the background loop writes them and alerts on the up→down transition."""

    id: Optional[int] = Field(default=None, primary_key=True)
    site_id: str = Field(index=True)
    ts: datetime = Field(default_factory=_now)
    status: str  # 'up' | 'down'
    latency_ms: Optional[int] = None
    server_version: Optional[str] = None
    gpu_memory_used: Optional[int] = None
    gpu_memory_total: Optional[int] = None
    models_loaded: Optional[int] = None


class EvalRecord(SQLModel, table=True):
    """One shadow-mode frame: the same image through workflow v1 AND v2.
    /api/fleet/eval aggregates these into the promote/rollback decision."""

    id: Optional[int] = Field(default=None, primary_key=True)
    site_id: str = Field(index=True)
    ts: datetime = Field(default_factory=_now)
    ok_v1: bool = False
    ok_v2: bool = False
    latency_ms_v1: Optional[int] = None
    latency_ms_v2: Optional[int] = None
    detections_v1: int = 0
    detections_v2: int = 0
    violation_v1: bool = False
    violation_v2: bool = False
