"""Tests for roboflow.py prediction extraction — the brittlest integration point.

Workflow output shapes vary between Roboflow versions, workflow configs, and
block ordering.  These tests guard against silent regressions.
"""
from app.roboflow import _extract_predictions, _extract_compliance


# ---------------------------------------------------------------------------
# _extract_predictions
# ---------------------------------------------------------------------------

class TestExtractPredictions:
    def test_nested_predictions(self):
        outputs = [{"predictions": {"predictions": [{"class": "hat", "confidence": 0.9}]}}]
        preds, upload = _extract_predictions(outputs)
        assert len(preds) == 1
        assert preds[0]["class"] == "hat"
        assert upload is None

    def test_flat_predictions_list(self):
        outputs = [{"predictions": [{"class": "no-hat", "confidence": 0.8}]}]
        preds, _ = _extract_predictions(outputs)
        assert len(preds) == 1
        assert preds[0]["class"] == "no-hat"

    def test_upload_message_extracted(self):
        outputs = [{"predictions": [], "upload_message": "Image uploaded successfully"}]
        _, upload = _extract_predictions(outputs)
        assert upload == "Image uploaded successfully"

    def test_empty_outputs(self):
        preds, upload = _extract_predictions([])
        assert preds == []
        assert upload is None

    def test_none_outputs(self):
        preds, upload = _extract_predictions(None)
        assert preds == []
        assert upload is None

    def test_non_list_outputs(self):
        preds, upload = _extract_predictions("unexpected")
        assert preds == []
        assert upload is None

    def test_predictions_key_not_in_first_block(self):
        outputs = [
            {"some_other_key": "value"},
            {"predictions": [{"class": "hat", "confidence": 0.95}]},
        ]
        preds, _ = _extract_predictions(outputs)
        assert len(preds) == 1
        assert preds[0]["class"] == "hat"

    def test_no_predictions_key_anywhere(self):
        outputs = [{"verdict": "compliant"}, {"upload_message": "ok"}]
        preds, _ = _extract_predictions(outputs)
        assert preds == []

    def test_predictions_key_is_none(self):
        outputs = [{"predictions": None}]
        preds, _ = _extract_predictions(outputs)
        assert preds == []


# ---------------------------------------------------------------------------
# _extract_compliance  (custom PPE Compliance Verdict block)
# ---------------------------------------------------------------------------

class TestExtractCompliance:
    def test_extracts_ppe_prefixed_keys(self):
        """Workflow Outputs block maps custom block fields with ppe_ prefix."""
        outputs = [{
            "predictions": [{"class": "hat"}],
            "ppe_verdict": "violation",
            "ppe_severity": "high",
            "ppe_compliance_rate": 0.5,
            "ppe_meets_target": False,
            "ppe_total_persons": 2,
            "ppe_compliant_count": 1,
            "ppe_violation_count": 1,
            "ppe_zone_name": "Excavation A",
            "ppe_shift_id": "day",
            "ppe_violations_json": '[{"class":"no-hat"}]',
        }]
        cs = _extract_compliance(outputs)
        assert cs is not None
        assert cs["verdict"] == "violation"
        assert cs["severity"] == "high"
        assert cs["compliance_rate"] == 0.5
        assert cs["total_persons"] == 2
        assert cs["zone_name"] == "Excavation A"
        assert cs["meets_target"] is False

    def test_extracts_unprefixed_keys(self):
        """Also works if the user maps outputs without the ppe_ prefix."""
        outputs = [
            {"predictions": [{"class": "hat"}]},
            {
                "verdict": "violation",
                "severity": "high",
                "compliance_rate": 0.5,
                "total_persons": 2,
                "compliant_count": 1,
                "violation_count": 1,
                "violations_json": '[{"class":"no-hat"}]',
            },
        ]
        cs = _extract_compliance(outputs)
        assert cs is not None
        assert cs["verdict"] == "violation"

    def test_compliance_in_same_block_as_predictions(self):
        outputs = [{
            "predictions": [],
            "ppe_verdict": "no_person",
            "ppe_severity": "none",
            "ppe_compliance_rate": 1.0,
            "ppe_total_persons": 0,
            "ppe_compliant_count": 0,
            "ppe_violation_count": 0,
            "ppe_violations_json": "[]",
        }]
        cs = _extract_compliance(outputs)
        assert cs is not None
        assert cs["verdict"] == "no_person"

    def test_returns_none_when_no_custom_block(self):
        outputs = [{"predictions": [{"class": "hat"}]}]
        assert _extract_compliance(outputs) is None

    def test_returns_none_for_empty(self):
        assert _extract_compliance([]) is None
        assert _extract_compliance(None) is None

    def test_missing_optional_fields_are_none(self):
        outputs = [{"ppe_verdict": "compliant"}]
        cs = _extract_compliance(outputs)
        assert cs is not None
        assert cs["verdict"] == "compliant"
        assert cs["severity"] is None
