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


def vn_naive(value):
    """Normalize an aware instant or Vietnam wall time for a naive VN column."""
    return to_vietnam(value, source=VIETNAM_TZ).replace(tzinfo=None)


def vn_iso(value):
    """Serialize new VN naive timestamps and aware instants with explicit +07."""
    converted = to_vietnam(value, source=VIETNAM_TZ)
    return converted.isoformat() if converted is not None else None


def unix_seconds(value):
    """Protocol epoch; a naive business clock is VN, never a UTC epoch offset."""
    return to_vietnam(value, source=VIETNAM_TZ).timestamp()


def vn_from_timestamp(value):
    return datetime.fromtimestamp(value, timezone.utc).astimezone(VIETNAM_TZ).replace(tzinfo=None)
