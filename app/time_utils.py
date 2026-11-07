"""Explicit clocks for legacy UTC instants and Vietnam business wall times.

Naive values must always carry their source convention at the call site. Never
guess a timezone from the hour, and never shift JWT/TOTP epoch timestamps.
"""
from datetime import datetime, timedelta, timezone

VIETNAM_TZ = timezone(timedelta(hours=7))


def utc_now():
    """Naive UTC for existing UTC database columns and protocol calculations."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def vn_now():
    """Naive Vietnam wall time, independent of the server timezone."""
    return datetime.now(VIETNAM_TZ).replace(tzinfo=None)


def to_vietnam(value, *, source=timezone.utc):
    """Return an aware Vietnam datetime; naive inputs use the explicit source."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=source)
    return value.astimezone(VIETNAM_TZ)


def vn_to_utc_naive(value):
    """Translate a Vietnam business boundary to an existing UTC DB column."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=VIETNAM_TZ)
    return value.astimezone(timezone.utc).replace(tzinfo=None)
