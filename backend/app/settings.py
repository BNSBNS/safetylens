"""Server-only configuration: the typed SCHEMA + loader, NOT a store of values.

Values live in backend/.env (see .env.example). This file only declares which vars
exist and their types. Secret / per-deployment fields have NO default, so .env is
their single source of truth and the app fails fast at boot if one is missing. Only
genuine platform constants / safe non-secret fallbacks keep a default here. Nothing
is ever shipped to the browser (no build-time inlining in Python).
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env (settings.py lives at backend/app/settings.py)
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE), env_file_encoding="utf-8", extra="ignore"
    )

    # --- REQUIRED: secret / per-deployment / security. No default → sourced ONLY
    #     from .env; the app fails fast at boot if any is missing. ---------------
    roboflow_api_key: str        # secret
    roboflow_workspace: str
    roboflow_workflow_id: str    # e.g. active-learning-2
    roboflow_api_url: str        # cloud endpoint, e.g. https://serverless.roboflow.com
    roboflow_api_url_local: str  # local inference server, e.g. http://localhost:9001
    secret_key: str              # signs the JWT session cookie
    database_url: str            # e.g. sqlite:///./safetylens.db (Postgres in prod)
    cors_origins: str            # allowed browser origin(s), comma-separated
    cookie_secure: bool          # true behind HTTPS, false for local http
    allow_registration: bool     # open signup on/off

    # --- Optional features / universal constants (sensible defaults) ------------
    roboflow_workflow_id_v2: str = ""               # optional A/B; "" disables it
    alert_webhook_url: str = ""                     # optional violation webhook
    access_token_expire_minutes: int = 60 * 12      # session lifetime
    cookie_name: str = "safetylens_session"
    heartbeat_site_id: str = "site-default"         # edge box identity for heartbeats


@lru_cache
def get_settings() -> Settings:
    return Settings()
