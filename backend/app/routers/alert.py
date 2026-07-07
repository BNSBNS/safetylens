"""POST /api/alert — the action loop. A confirmed violation is logged server-side
and optionally forwarded to a webhook.

AlertRequest (schemas.py) whitelists fields: unknown keys are dropped, so a caller
can't forge arbitrary entries into the structured log or the webhook payload."""
import httpx
from fastapi import APIRouter, Depends, Request

from ..logging_util import log_event
from ..models import User
from ..ratelimit import limiter
from ..schemas import AlertRequest
from ..security import get_current_user
from ..settings import get_settings

_settings = get_settings()
router = APIRouter(prefix="/api", tags=["alerts"])


@router.post("/alert")
@limiter.limit("30/second")
async def alert(request: Request, body: AlertRequest, user: User = Depends(get_current_user)):
    payload = body.model_dump()
    log_event(evt="violation", **payload)

    if not _settings.alert_webhook_url:
        return {"ok": True, "forwarded": False}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(_settings.alert_webhook_url, json=payload)
    except httpx.HTTPError as exc:
        log_event(evt="alert_failed", error=str(exc))
        return {"ok": True, "forwarded": False, "reason": str(exc)}
    return {"ok": True, "forwarded": True}
