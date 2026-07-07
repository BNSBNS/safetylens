"""Edge-box liveness: probe the local inference server, record heartbeats, alert
on the up→down transition. The fleet router reads what the loop writes — together
they form the fleet control plane."""
import asyncio
import time

import httpx
from sqlmodel import Session

from .db import engine
from .logging_util import log_event
from .models import Heartbeat
from .settings import get_settings

_settings = get_settings()
PROBE_TIMEOUT_S = 5.0
HEARTBEAT_INTERVAL_S = 30
FAILURES_TO_ALERT = 2  # consecutive misses before we call the box down (debounce)
SITE_ID = _settings.heartbeat_site_id


async def probe_edge() -> dict:
    """One liveness probe: /info (identity) + /model/registry (GPU/VRAM telemetry).
    Any failure → {'status': 'down'} — the caller never sees an exception."""
    base = _settings.roboflow_api_url_local
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=PROBE_TIMEOUT_S) as client:
            res_info = await client.get(f"{base}/info")
            res_info.raise_for_status()
            info = res_info.json()
            res_reg = await client.get(f"{base}/model/registry")
            res_reg.raise_for_status()
            registry = res_reg.json()
    except (httpx.HTTPError, ValueError) as exc:
        return {"status": "down", "error": str(exc)}
    return {
        "status": "up",
        "latency_ms": int((time.monotonic() - started) * 1000),
        "server_name": info.get("name"),
        "server_version": info.get("version"),
        "uuid": info.get("uuid"),
        "models_loaded": len(registry.get("models", [])),
        "gpu_memory_used": registry.get("gpu_memory_used"),
        "gpu_memory_total": registry.get("gpu_memory_total"),
    }


async def _notify_webhook(payload: dict) -> None:
    if not _settings.alert_webhook_url:
        return
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(_settings.alert_webhook_url, json=payload)
    except httpx.HTTPError as exc:
        log_event(evt="alert_failed", error=str(exc))


async def heartbeat_loop() -> None:
    """Background task (started in main.py lifespan). Writes a Heartbeat row per
    probe; fires the alert webhook once per outage, not once per failed probe."""
    failures = 0
    alerted = False
    while True:
        try:
            failures, alerted = await _tick(failures, alerted)
        except Exception as exc:  # never let one bad tick kill the loop
            log_event(evt="heartbeat_error", error=str(exc))
        await asyncio.sleep(HEARTBEAT_INTERVAL_S)


async def _tick(failures: int, alerted: bool) -> tuple[int, bool]:
    probe = await probe_edge()
    with Session(engine) as session:
        session.add(Heartbeat(
            site_id=SITE_ID,
            status=probe["status"],
            latency_ms=probe.get("latency_ms"),
            server_version=probe.get("server_version"),
            gpu_memory_used=probe.get("gpu_memory_used"),
            gpu_memory_total=probe.get("gpu_memory_total"),
            models_loaded=probe.get("models_loaded"),
        ))
        session.commit()

    if probe["status"] == "down":
        failures += 1
        if failures >= FAILURES_TO_ALERT and not alerted:
            alerted = True
            log_event(evt="edge_down", site_id=SITE_ID, error=probe.get("error"))
            await _notify_webhook({"type": "edge_down", "site_id": SITE_ID})
    else:
        if alerted:
            log_event(evt="edge_up", site_id=SITE_ID)
            await _notify_webhook({"type": "edge_up", "site_id": SITE_ID})
        failures = 0
        alerted = False
    return failures, alerted
