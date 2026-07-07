"""Sink callbacks — what to do with each inference result.

Three outputs:
  1. Display — OpenCV window showing workflow's annotated image
  2. Terminal — live status line with FPS and interval
  3. CSV log — compliance_log.csv, one row per frame (shift report)
"""
import base64
import csv
import os
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

VIOLATION_CLASSES = {"no-hat"}
COMPLIANT_CLASSES = {"hat"}
LOG_FILE = Path("compliance_log.csv")
SHIFT_ID = os.getenv("SHIFT_ID", "")

_frame_count = 0
_last_sink_time = None
_fps_window = deque(maxlen=30)

_CSV_FIELDS = [
    "timestamp", "verdict", "severity", "compliance_rate",
    "violation_count", "zone_name",
    "shift_id", "fps", "sink_interval_ms", "frame_number",
]

_COMPLIANCE_KEYS = (
    "verdict", "severity", "compliance_rate",
    "violation_count", "violations_json", "zone_name",
)


def _init_csv():
    if LOG_FILE.exists():
        with open(LOG_FILE, "r", newline="") as f:
            header = next(csv.reader(f), [])
        if header != _CSV_FIELDS:
            LOG_FILE.unlink()
    if not LOG_FILE.exists():
        with open(LOG_FILE, "w", newline="") as f:
            csv.writer(f).writerow(_CSV_FIELDS)


def _log_csv(row: dict):
    with open(LOG_FILE, "a", newline="") as f:
        csv.writer(f).writerow([row.get(k, "") for k in _CSV_FIELDS])


def extract_predictions(result):
    """Extract predictions from workflow result (flat or wrapped)."""
    preds = result.get("predictions")
    if isinstance(preds, dict):
        return preds.get("predictions", [])
    if isinstance(preds, list):
        return preds

    for block in result.get("outputs", []):
        if not isinstance(block, dict):
            continue
        container = block.get("predictions")
        if isinstance(container, dict):
            return container.get("predictions", [])
        if isinstance(container, list):
            return container
    return []


def extract_compliance(result):
    """Extract compliance verdict fields (flat or wrapped)."""
    if "ppe_verdict" in result:
        return {k: result.get(f"ppe_{k}") for k in _COMPLIANCE_KEYS}
    if "verdict" in result:
        return {k: result.get(k) for k in _COMPLIANCE_KEYS}

    for block in result.get("outputs", []):
        if not isinstance(block, dict):
            continue
        if "ppe_verdict" in block:
            return {k: block.get(f"ppe_{k}") for k in _COMPLIANCE_KEYS}
        if "verdict" in block:
            return {k: block.get(k) for k in _COMPLIANCE_KEYS}
    return None


def _decode_b64(raw):
    arr = np.frombuffer(base64.b64decode(raw), dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def _to_bgr(img):
    """Convert workflow output_image to a BGR numpy array for OpenCV."""
    if img is None:
        return None
    if isinstance(img, np.ndarray):
        return img
    if isinstance(img, dict) and "value" in img:
        return _decode_b64(img["value"])
    if isinstance(img, str):
        return _decode_b64(img)
    return None


_window_created = False


def display(output_image, raw_frame):
    """Show the workflow's annotated image (with boxes, labels, zone polygons)."""
    global _window_created
    img = _to_bgr(output_image)
    if img is None:
        img = raw_frame
    if not _window_created:
        cv2.namedWindow("SafetyLens", cv2.WINDOW_NORMAL)
        _window_created = True
    cv2.imshow("SafetyLens", img)
    cv2.waitKey(1)


_init_csv()


def _compute_metrics():
    """FPS and sink interval (capture + inference + postprocessing)."""
    global _frame_count, _last_sink_time
    _frame_count += 1
    now = time.monotonic()
    interval_ms = 0.0
    if _last_sink_time is not None:
        interval_ms = (now - _last_sink_time) * 1000
    _last_sink_time = now
    _fps_window.append(now)
    fps = 0.0
    if len(_fps_window) >= 2:
        elapsed = _fps_window[-1] - _fps_window[0]
        if elapsed > 0:
            fps = (len(_fps_window) - 1) / elapsed
    return fps, interval_ms, _frame_count


def on_prediction(compliance, predictions):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fps, interval_ms, frame_num = _compute_metrics()
    metrics_str = f"fps={fps:.1f}  interval={interval_ms:.0f}ms  frame={frame_num}"

    if not compliance:
        violations = [p for p in predictions if p.get("class") in VIOLATION_CLASSES]
        if violations:
            print(f"[{now}]  {len(violations)} bare head(s) detected  {metrics_str}")
        else:
            print(f"[{now}]  no_person  {metrics_str}")
        return

    row = {
        "timestamp": now, **compliance,
        "shift_id": compliance.get("shift_id") or SHIFT_ID,
        "fps": round(fps, 1),
        "sink_interval_ms": round(interval_ms, 0),
        "frame_number": frame_num,
    }
    _log_csv(row)

    v = compliance.get("verdict")
    if v == "violation":
        sev = compliance.get("severity", "?")
        cnt = compliance.get("violation_count", 0)
        rate = compliance.get("compliance_rate") or 0
        print(f"[{now}]  VIOLATION  severity={sev}  count={cnt}  rate={rate:.0%}  {metrics_str}")
    elif v == "compliant":
        rate = compliance.get("compliance_rate") or 1.0
        print(f"[{now}]  compliant  rate={rate:.0%}  {metrics_str}")
    else:
        print(f"[{now}]  no_person  {metrics_str}")
