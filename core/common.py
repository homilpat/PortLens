"""Shared helpers: user-safe domain errors, time, ids, role checks."""
import uuid
from datetime import datetime, timezone


class DomainError(Exception):
    """kind: not_found | forbidden | conflict | invalid. message is shown to users as-is, so keep it plain English."""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


def now_iso(now=None):
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_iso(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)


def new_id():
    return str(uuid.uuid4())


def require_role(actor, *roles):
    if actor["role"] not in roles:
        raise DomainError("forbidden", "Your account is not allowed to do this. Ask a records manager.")
