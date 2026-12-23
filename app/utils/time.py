from datetime import datetime, timezone


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_aware_utc(value) -> datetime:
    """Return a timezone-aware UTC datetime.

    None or a non-datetime value falls back to the current time.
    A naive datetime is treated as already being in UTC.
    """
    if not isinstance(value, datetime):
        return utc_now()

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)
