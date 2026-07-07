"""PPE Compliance Verdict — Roboflow Custom Workflow Block (Dynamic Python).

This file is the version-controlled reference of the code that runs INSIDE
the Roboflow Workflow as a Dynamic Python block.  The ``run`` function below
is the ACTUAL code deployed in the Workflow Editor.

Inside a workflow, the detection model passes predictions as an
``sv.Detections`` object (supervision library), NOT a list of dicts.
Access patterns:
  predictions.confidence        — numpy array of floats
  predictions.data["class_name"] — list of class name strings
  predictions.xyxy[i]           — [x_min, y_min, x_max, y_max] per detection

Workflow wiring
---------------
  Image Input
      |
  Object Detection Model (safetylens-z1luc/2)
      |
  PPE Compliance Verdict  [THIS BLOCK]  <-  predictions + parameters
      |
  Dataset Upload (active learning)
      |
  Workflow Output:  predictions + ppe_verdict + ppe_severity + ...

Inputs (configured in the Workflow Editor):
  predictions          — object_detection_prediction from the detection model
  confidence_threshold — float, default 0.5
  zone_name            — string, default "default"
  zone_risk_level      — string, default "normal" ("normal"|"high_risk"|"low_risk")
  min_violation_count  — integer, default 1
  compliance_target    — float, default 1.0
  shift_id             — string, default ""

Outputs (mapped in Workflow Outputs block with ppe_ prefix):
  verdict           — "compliant" | "violation" | "no_person"
  severity          — "none" | "medium" | "high" | "critical"
  compliance_rate   — float 0.0-1.0  (hat-wearers / total persons)
  meets_target      — bool (compliance_rate >= compliance_target)
  total_persons     — int
  compliant_count   — int
  violation_count   — int
  zone_name         — string (pass-through for downstream routing/reporting)
  shift_id          — string (pass-through for shift-based reporting)
  violations_json   — JSON string of violation detail list
"""

import json


def run(
    self,
    predictions,
    confidence_threshold: float = 0.5,
    zone_name: str = "default",
    zone_risk_level: str = "normal",
    min_violation_count: int = 1,  # must be >= 1; 0 would invert compliant verdicts
    compliance_target: float = 1.0,
    shift_id: str = "",
):
    hat_count = 0
    no_hat_count = 0
    violations = []

    confidences = predictions.confidence
    class_names = predictions.data.get("class_name", [])

    for i, conf in enumerate(confidences):
        cls = class_names[i] if i < len(class_names) else ""

        if conf < confidence_threshold:
            continue

        if cls == "no-hat":
            no_hat_count += 1

            x_min, y_min, x_max, y_max = predictions.xyxy[i]

            violations.append({
                "class": cls,
                "confidence": round(float(conf), 3),
                "x_min": float(x_min),
                "y_min": float(y_min),
                "x_max": float(x_max),
                "y_max": float(y_max),
            })

        elif cls == "hat":
            hat_count += 1

    total = hat_count + no_hat_count
    rate = hat_count / total if total > 0 else 1.0
    meets_target = rate >= compliance_target
    min_violation_count = max(min_violation_count, 1)

    if total == 0:
        verdict = "no_person"
        severity = "none"
    elif no_hat_count < min_violation_count:
        verdict = "compliant"
        severity = "none"
    else:
        verdict = "violation"
        severity = "critical" if no_hat_count >= 3 else "high" if no_hat_count >= 2 else "medium"

        if zone_risk_level == "high_risk":
            severity = {"medium": "high", "high": "critical"}.get(severity, severity)
        elif zone_risk_level == "low_risk":
            severity = {"critical": "high", "high": "medium"}.get(severity, severity)

    return {
        "verdict": verdict,
        "severity": severity,
        "compliance_rate": round(rate, 3),
        "meets_target": meets_target,
        "total_persons": total,
        "compliant_count": hat_count,
        "violation_count": no_hat_count,
        "zone_name": zone_name,
        "shift_id": shift_id,
        "violations_json": json.dumps(violations),
    }
