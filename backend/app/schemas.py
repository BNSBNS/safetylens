"""Pydantic models for API request/response validation.

Literal types constrain domain values at the API boundary. DB models and the
Roboflow workflow block use plain strings — validation happens here, once.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class WorkflowParams(BaseModel):
    """Parameters forwarded to the Roboflow Workflow alongside the image.

    Built per-request from SiteConfig + Zone. to_workflow_inputs() returns the
    flat dict that Roboflow's /infer/workflows endpoint expects in `inputs`.
    """

    confidence_threshold: float = Field(0.5, ge=0.0, le=1.0)
    zone_name: str = "default"
    zone_risk_level: Literal["low_risk", "normal", "high_risk"] = "normal"
    min_violation_count: int = Field(1, ge=1)
    compliance_target: float = Field(1.0, ge=0.0, le=1.0)
    shift_id: str = ""

    def to_workflow_inputs(self) -> dict:
        return self.model_dump()


class InferRequest(BaseModel):
    image: str
    mode: Optional[Literal["cloud", "local"]] = None
    version: Optional[int] = None
    site_id: str = "site-default"
    camera_id: str = "cam-1"
    zone_name: Optional[str] = None


class AlertRequest(BaseModel):
    type: str
    at: Optional[str] = None
    mode: Optional[Literal["cloud", "local"]] = None
    version: Optional[int] = None
    site_id: str = "site-default"
    camera_id: str = "cam-1"
    severity: Optional[Literal["none", "medium", "high", "critical"]] = None
    zone_name: Optional[str] = None
    shift_id: Optional[str] = None


class ZoneIn(BaseModel):
    site_id: str
    zone_name: str
    risk_level: Literal["low_risk", "normal", "high_risk"] = "normal"
    compliance_target: float = Field(1.0, ge=0.0, le=1.0)
    min_violation_count: int = Field(1, ge=1)
