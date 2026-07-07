"""SafetyLens FastAPI app. Run from the backend/ directory:

    conda activate testroboflow
    uvicorn app.main:app --reload --port 8000
"""
# Use the OS trust store for outbound TLS. This lets httpx verify Roboflow's cert
# behind a corporate TLS-inspection proxy (whose root CA is in the OS store but
# not in certifi's bundle). No-op-safe where there's no interception.
try:
    import truststore

    truststore.inject_into_ssl()
except Exception:  # pragma: no cover - truststore is best-effort
    pass

import asyncio
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

from .db import init_db
from .models import User
from .monitor import heartbeat_loop
from .ratelimit import limiter
from .routers import alert, auth, config, fleet, infer
from .security import get_current_user
from .settings import get_settings

_settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    heartbeat = asyncio.create_task(heartbeat_loop())
    yield
    heartbeat.cancel()


app = FastAPI(title="SafetyLens API", version="1.0.0", lifespan=lifespan)

# Rate limiting (slowapi wires onto app state + a 429 handler).
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS is only needed if the browser calls the backend directly (no Next proxy).
# allow_credentials=True requires explicit origins, not "*".
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(infer.router)
app.include_router(alert.router)
app.include_router(config.router)
app.include_router(fleet.router)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/meta")
def meta(user: User = Depends(get_current_user)):
    """Non-secret capabilities for the UI (e.g. whether the v1/v2 A/B is enabled)."""
    return {"v2_available": bool(_settings.roboflow_workflow_id_v2)}
