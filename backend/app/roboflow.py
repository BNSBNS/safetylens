"""Server-side Roboflow inference client — the new home of the old Node BFF.

The browser POSTs a frame to /api/infer; this attaches the secret key and forwards
to Roboflow. The key never leaves the server, and server-to-server calls aren't
subject to browser CORS.
"""
import time

import httpx

from .schemas import WorkflowParams
from .settings import get_settings

_settings = get_settings()
REQUEST_TIMEOUT_S = 15.0


def _hosts() -> dict:
    return {"cloud": _settings.roboflow_api_url, "local": _settings.roboflow_api_url_local}


def _extract_predictions(outputs: list | None) -> tuple[list, str | None]:
    """Robustly locate the predictions block.

    The old client hardcoded outputs[0].predictions.predictions, which silently
    yielded [] when a Workflow ordered/named its output blocks differently. Scan
    for the first block that actually has a `predictions` key instead.
    """
    if not isinstance(outputs, list) or not outputs:
        return [], None
    chosen = next(
        (b for b in outputs if isinstance(b, dict) and "predictions" in b),
        outputs[0] if isinstance(outputs[0], dict) else {},
    )
    container = chosen.get("predictions")
    if isinstance(container, dict):
        predictions = container.get("predictions", [])
    elif isinstance(container, list):
        predictions = container
    else:
        predictions = []
    return predictions, chosen.get("upload_message")


_COMPLIANCE_FIELDS = ("verdict", "severity", "compliance_rate", "meets_target",
                      "total_persons", "compliant_count", "violation_count",
                      "zone_name", "shift_id", "violations_json")


def _extract_compliance(outputs: list | None) -> dict | None:
    """Extract the custom PPE Compliance Verdict block output, if present.

    The workflow Outputs block maps the custom block's fields with a ``ppe_``
    prefix (e.g. ``ppe_verdict``).  We also accept unprefixed keys so the
    extraction works regardless of how the user names the output fields.
    Returns a dict with unprefixed keys or None (graceful degradation).
    """
    if not isinstance(outputs, list):
        return None
    for block in outputs:
        if not isinstance(block, dict):
            continue
        prefix = "ppe_" if "ppe_verdict" in block else "" if "verdict" in block else None
        if prefix is not None:
            return {k: block.get(f"{prefix}{k}") for k in _COMPLIANCE_FIELDS}
    return None


async def _call_workflow(host, ws, wf, body):
    """One attempt against one host. Returns (status_code, payload_dict)."""
    url = f"{host}/infer/workflows/{ws}/{wf}"
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_S) as client:
            res = await client.post(url, json=body)
        latency_ms = int((time.monotonic() - started) * 1000)
    except httpx.TimeoutException:
        return 504, {"error": f"Inference timed out (>{int(REQUEST_TIMEOUT_S)}s) talking to Roboflow."}
    except httpx.HTTPError as exc:
        return 502, {"error": f"Upstream request failed: {exc}"}

    try:
        data = res.json()
    except ValueError:
        return res.status_code, {
            "error": f"Non-JSON response from Roboflow (HTTP {res.status_code})",
            "body": res.text[:300],
        }

    if res.status_code >= 400:
        msg = data.get("message") or data.get("error") or f"Roboflow HTTP {res.status_code}"
        return res.status_code, {"error": msg, "_latencyMs": latency_ms, "_workflow": wf}

    raw_outputs = data.get("outputs")
    predictions, upload_message = _extract_predictions(raw_outputs)
    compliance = _extract_compliance(raw_outputs)
    payload = {
        "predictions": predictions,
        "upload_message": upload_message,
        "_latencyMs": latency_ms,
        "_workflow": wf,
    }
    if compliance is not None:
        payload["compliance_summary"] = compliance
    return 200, payload


async def run_inference(*, image, mode="cloud", version=1, workspace=None, workflow=None, fallback=False, workflow_params=None):
    """Returns (status_code, payload_dict). Never raises into the request handler.

    fallback=True: if the local box is unreachable (502/504, not an HTTP 4xx), the
    frame is retried once against the cloud host — degrade, don't drop."""
    api_key = _settings.roboflow_api_key
    ws = workspace or _settings.roboflow_workspace
    if version == 2 and _settings.roboflow_workflow_id_v2:
        default_wf = _settings.roboflow_workflow_id_v2
    else:
        default_wf = _settings.roboflow_workflow_id
    wf = workflow or default_wf

    if not api_key or not ws:
        return 500, {"error": "Backend misconfigured: set ROBOFLOW_API_KEY and ROBOFLOW_WORKSPACE."}
    if not wf:
        return 500, {"error": "Backend misconfigured: set ROBOFLOW_WORKFLOW_ID."}
    if not image:
        return 400, {"error": "Missing image in request body."}

    served_by = "local" if mode == "local" else "cloud"
    inputs = {"image": {"type": "base64", "value": image}}
    if workflow_params is not None:
        inputs.update(workflow_params.to_workflow_inputs())
    body = {"api_key": api_key, "inputs": inputs}

    status_code, payload = await _call_workflow(_hosts().get(mode, _hosts()["cloud"]), ws, wf, body)
    if status_code in (502, 504) and mode == "local" and fallback:
        served_by = "cloud-fallback"
        status_code, payload = await _call_workflow(_hosts()["cloud"], ws, wf, body)

    if status_code == 200:
        payload["_servedBy"] = served_by
    return status_code, payload
