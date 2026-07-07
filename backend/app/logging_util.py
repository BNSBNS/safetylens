"""Structured one-line JSON logging — the basis for centralized fleet logging.
Every event is tagged with site_id / camera_id so a multi-site deployment can be
correlated in Loki/CloudWatch/etc."""
import json
import sys
from datetime import datetime, timezone


def log_event(**fields) -> None:
    record = {"t": datetime.now(timezone.utc).isoformat()}
    record.update({k: v for k, v in fields.items() if v is not None})
    print(json.dumps(record), file=sys.stdout, flush=True)
