"""SQLite (via SQLModel) — file-based, zero infra. Swap DATABASE_URL for Postgres
in production without code changes."""
from sqlmodel import SQLModel, Session, create_engine, select

from .settings import get_settings

_settings = get_settings()
_connect_args = (
    {"check_same_thread": False}
    if _settings.database_url.startswith("sqlite")
    else {}
)
engine = create_engine(_settings.database_url, echo=False, connect_args=_connect_args)


def init_db() -> None:
    # Import models so SQLModel registers the tables before create_all.
    from . import models  # noqa: F401

    SQLModel.metadata.create_all(engine)
    _migrate_siteconfig()


def _migrate_siteconfig() -> None:
    # create_all never ALTERs an existing table, so columns added to SiteConfig
    # after a DB was first created have to be bolted on here. SQLite-only (PRAGMA);
    # Postgres gets a real migration tool (alembic) instead.
    if not _settings.database_url.startswith("sqlite"):
        return
    new_columns = {
        "config_version": "INTEGER NOT NULL DEFAULT 1",
        "shadow_enabled": "BOOLEAN NOT NULL DEFAULT 0",
        "fallback_to_cloud": "BOOLEAN NOT NULL DEFAULT 0",
    }
    with engine.connect() as conn:
        existing = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(siteconfig)")}
        for name, ddl in new_columns.items():
            if name not in existing:
                assert name.isidentifier(), f"Invalid column name: {name}"
                conn.exec_driver_sql(f"ALTER TABLE siteconfig ADD COLUMN {name} {ddl}")
        conn.commit()


def get_session():
    with Session(engine) as session:
        yield session


def get_or_create_siteconfig(session: Session, site_id: str):
    from .models import SiteConfig
    cfg = session.exec(select(SiteConfig).where(SiteConfig.site_id == site_id)).first()
    return cfg if cfg else SiteConfig(site_id=site_id)
