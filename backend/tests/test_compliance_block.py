"""Tests for the PPE Compliance Verdict custom workflow block logic.

Imports the `run` function from the version-controlled reference copy and
validates its classification/severity logic.  The real Roboflow runtime
passes sv.Detections objects; we use a lightweight mock with the same API.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "workflow_blocks"))
from ppe_compliance_verdict import run


class _MockDetections:
    """Mimics the sv.Detections interface used inside Roboflow workflows."""

    def __init__(self, preds: list[dict]):
        self.confidence = [p["confidence"] for p in preds]
        self.xyxy = [
            [p.get("x", 0), p.get("y", 0),
             p.get("x", 0) + p.get("width", 50),
             p.get("y", 0) + p.get("height", 50)]
            for p in preds
        ]
        self.data = {"class_name": [p.get("class", "") for p in preds]}


def _run(predictions_list, threshold=0.5, **kwargs):
    class Stub:
        pass
    detections = _MockDetections(predictions_list)
    return run(Stub(), detections, threshold, **kwargs)


class TestComplianceVerdict:
    def test_no_persons(self):
        result = _run([])
        assert result["verdict"] == "no_person"
        assert result["severity"] == "none"
        assert result["compliance_rate"] == 1.0
        assert result["total_persons"] == 0
        assert result["meets_target"] is True

    def test_all_compliant(self):
        preds = [
            {"class": "hat", "confidence": 0.9, "x": 10, "y": 10, "width": 50, "height": 50},
            {"class": "hat", "confidence": 0.85, "x": 100, "y": 10, "width": 50, "height": 50},
        ]
        result = _run(preds)
        assert result["verdict"] == "compliant"
        assert result["compliance_rate"] == 1.0
        assert result["compliant_count"] == 2
        assert result["violation_count"] == 0
        assert result["meets_target"] is True

    def test_single_violation_medium_severity(self):
        preds = [
            {"class": "hat", "confidence": 0.9, "x": 10, "y": 10, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.8, "x": 100, "y": 10, "width": 50, "height": 50},
        ]
        result = _run(preds)
        assert result["verdict"] == "violation"
        assert result["severity"] == "medium"
        assert result["compliance_rate"] == 0.5
        violations = json.loads(result["violations_json"])
        assert len(violations) == 1

    def test_two_violations_high_severity(self):
        preds = [
            {"class": "no-hat", "confidence": 0.8, "x": 10, "y": 10, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.7, "x": 100, "y": 10, "width": 50, "height": 50},
        ]
        result = _run(preds)
        assert result["severity"] == "high"
        assert result["violation_count"] == 2

    def test_three_violations_critical_severity(self):
        preds = [
            {"class": "no-hat", "confidence": 0.8, "x": 0, "y": 0, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.7, "x": 60, "y": 0, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.6, "x": 120, "y": 0, "width": 50, "height": 50},
        ]
        result = _run(preds)
        assert result["severity"] == "critical"

    def test_below_threshold_ignored(self):
        preds = [
            {"class": "no-hat", "confidence": 0.3, "x": 10, "y": 10, "width": 50, "height": 50},
            {"class": "hat", "confidence": 0.9, "x": 100, "y": 10, "width": 50, "height": 50},
        ]
        result = _run(preds, threshold=0.5)
        assert result["verdict"] == "compliant"
        assert result["total_persons"] == 1

    def test_violations_json_is_valid(self):
        preds = [{"class": "no-hat", "confidence": 0.9, "x": 5, "y": 5, "width": 30, "height": 40}]
        result = _run(preds)
        violations = json.loads(result["violations_json"])
        assert isinstance(violations, list)
        assert violations[0]["x_min"] == 5.0
        assert violations[0]["y_max"] == 45.0

    # --- New parameter tests ---

    def test_zone_name_passthrough(self):
        result = _run([], zone_name="Excavation Zone A")
        assert result["zone_name"] == "Excavation Zone A"

    def test_shift_id_passthrough(self):
        result = _run([], shift_id="night-shift-2")
        assert result["shift_id"] == "night-shift-2"

    def test_high_risk_zone_escalates_severity(self):
        preds = [
            {"class": "no-hat", "confidence": 0.9, "x": 0, "y": 0, "width": 50, "height": 50},
        ]
        result = _run(preds, zone_risk_level="high_risk")
        assert result["severity"] == "high"  # medium → high

    def test_high_risk_zone_escalates_high_to_critical(self):
        preds = [
            {"class": "no-hat", "confidence": 0.9, "x": 0, "y": 0, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.8, "x": 60, "y": 0, "width": 50, "height": 50},
        ]
        result = _run(preds, zone_risk_level="high_risk")
        assert result["severity"] == "critical"  # high → critical

    def test_low_risk_zone_deescalates_severity(self):
        preds = [
            {"class": "no-hat", "confidence": 0.9, "x": 0, "y": 0, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.8, "x": 60, "y": 0, "width": 50, "height": 50},
        ]
        result = _run(preds, zone_risk_level="low_risk")
        assert result["severity"] == "medium"  # high → medium

    def test_min_violation_count_suppresses_single(self):
        preds = [
            {"class": "hat", "confidence": 0.9, "x": 10, "y": 10, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.8, "x": 100, "y": 10, "width": 50, "height": 50},
        ]
        result = _run(preds, min_violation_count=2, compliance_target=0.0)
        assert result["verdict"] == "compliant"
        assert result["violation_count"] == 1  # still counted, just not flagged

    def test_min_violation_count_zero_clamped_to_one(self):
        preds = [
            {"class": "hat", "confidence": 0.9, "x": 10, "y": 10, "width": 50, "height": 50},
        ]
        result = _run(preds, min_violation_count=0, compliance_target=0.0)
        assert result["verdict"] == "compliant"

    def test_min_violation_count_flags_when_met(self):
        preds = [
            {"class": "no-hat", "confidence": 0.8, "x": 10, "y": 10, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.7, "x": 100, "y": 10, "width": 50, "height": 50},
        ]
        result = _run(preds, min_violation_count=2)
        assert result["verdict"] == "violation"

    def test_compliance_target_below_target(self):
        preds = [
            {"class": "hat", "confidence": 0.9, "x": 10, "y": 10, "width": 50, "height": 50},
            {"class": "hat", "confidence": 0.9, "x": 60, "y": 10, "width": 50, "height": 50},
        ]
        result = _run(preds, compliance_target=1.0)
        assert result["verdict"] == "compliant"
        assert result["meets_target"] is True

    def test_compliance_target_not_met(self):
        preds = [
            {"class": "hat", "confidence": 0.9, "x": 10, "y": 10, "width": 50, "height": 50},
            {"class": "no-hat", "confidence": 0.8, "x": 60, "y": 10, "width": 50, "height": 50},
        ]
        # 50% compliance, target 95%, but min_violation_count=2 suppresses the violation verdict
        result = _run(preds, min_violation_count=2, compliance_target=0.95)
        assert result["verdict"] == "compliant"
        assert result["meets_target"] is False

