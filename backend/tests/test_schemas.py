"""Tests for Pydantic schemas — validation, defaults, and WorkflowParams serialization."""
import pytest
from pydantic import ValidationError

from app.schemas import WorkflowParams, InferRequest, AlertRequest, ZoneIn


class TestWorkflowParams:
    def test_defaults(self):
        wp = WorkflowParams()
        assert wp.confidence_threshold == 0.5
        assert wp.zone_name == "default"
        assert wp.zone_risk_level == "normal"
        assert wp.min_violation_count == 1
        assert wp.compliance_target == 1.0
        assert wp.shift_id == ""

    def test_to_workflow_inputs(self):
        wp = WorkflowParams(
            confidence_threshold=0.6,
            zone_name="Welding Bay",
            zone_risk_level="high_risk",
            min_violation_count=2,
            compliance_target=0.95,
            shift_id="night-1",
        )
        inputs = wp.to_workflow_inputs()
        assert inputs == {
            "confidence_threshold": 0.6,
            "zone_name": "Welding Bay",
            "zone_risk_level": "high_risk",
            "min_violation_count": 2,
            "compliance_target": 0.95,
            "shift_id": "night-1",
        }

    def test_rejects_invalid_risk_level(self):
        with pytest.raises(ValidationError):
            WorkflowParams(zone_risk_level="extreme")

    def test_rejects_negative_confidence(self):
        with pytest.raises(ValidationError):
            WorkflowParams(confidence_threshold=-0.1)

    def test_rejects_confidence_above_one(self):
        with pytest.raises(ValidationError):
            WorkflowParams(confidence_threshold=1.5)

    def test_rejects_min_violation_count_zero(self):
        with pytest.raises(ValidationError):
            WorkflowParams(min_violation_count=0)

    def test_rejects_compliance_target_above_one(self):
        with pytest.raises(ValidationError):
            WorkflowParams(compliance_target=1.01)


class TestInferRequest:
    def test_defaults(self):
        req = InferRequest(image="abc123")
        assert req.mode is None
        assert req.version is None
        assert req.site_id == "site-default"
        assert req.camera_id == "cam-1"
        assert req.zone_name is None

    def test_rejects_invalid_mode(self):
        with pytest.raises(ValidationError):
            InferRequest(image="abc", mode="hybrid")

    def test_accepts_valid_modes(self):
        assert InferRequest(image="x", mode="cloud").mode == "cloud"
        assert InferRequest(image="x", mode="local").mode == "local"
        assert InferRequest(image="x", mode=None).mode is None


class TestAlertRequest:
    def test_rejects_invalid_severity(self):
        with pytest.raises(ValidationError):
            AlertRequest(type="test", severity="extreme")

    def test_accepts_valid_severity(self):
        for sev in ("none", "medium", "high", "critical"):
            assert AlertRequest(type="test", severity=sev).severity == sev


class TestZoneIn:
    def test_defaults(self):
        z = ZoneIn(site_id="site-1", zone_name="Loading Dock")
        assert z.risk_level == "normal"
        assert z.compliance_target == 1.0
        assert z.min_violation_count == 1

    def test_rejects_invalid_risk_level(self):
        with pytest.raises(ValidationError):
            ZoneIn(site_id="s", zone_name="z", risk_level="extreme")
