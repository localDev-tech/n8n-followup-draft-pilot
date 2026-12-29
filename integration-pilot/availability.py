"""Generate proposed UTC slots from one local working window. No bookings occur."""
import datetime as dt
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def unique_utc(local, zone):
    """Reject missing and repeated wall times instead of guessing a DST fold."""
    candidates = set()
    for fold in (0, 1):
        utc = local.replace(tzinfo=zone, fold=fold).astimezone(dt.timezone.utc)
        if utc.astimezone(zone).replace(tzinfo=None) == local:
            candidates.add(utc)
    return next(iter(candidates)) if len(candidates) == 1 else None


def preview(day, start, end, timezone, minutes, current=None):
    if type(minutes) is not int or not 5 <= minutes <= 240:
        raise ValueError("Slot length must be an integer from 5 to 240 minutes")
    if not all(isinstance(x, str) for x in (day, start, end, timezone)):
        raise ValueError("Date, start, end and timezone are required")
    try:
        date = dt.date.fromisoformat(day)
        first, last = dt.time.fromisoformat(start), dt.time.fromisoformat(end)
        zone = ZoneInfo(timezone)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        raise ValueError("Invalid date, time or IANA timezone") from exc
    if first.tzinfo or last.tzinfo or first.second or last.second or first.microsecond or last.microsecond:
        raise ValueError("Use local times with minute precision")
    cursor, stop = dt.datetime.combine(date, first), dt.datetime.combine(date, last)
    if stop <= cursor:
        raise ValueError("End must follow start on the same date")
    current = current or dt.datetime.now(dt.timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Current time must include a timezone")
    step = dt.timedelta(minutes=minutes)
    slots = []
    while cursor + step <= stop:
        utc_start = unique_utc(cursor, zone)
        utc_end = unique_utc(cursor + step, zone)
        # Avoid slots spanning an offset change as well as ambiguous endpoints.
        if utc_start and utc_end and utc_start > current and utc_end - utc_start == step:
            slots.append({"start_utc": utc_start.isoformat(), "end_utc": utc_end.isoformat(),
                          "start_local": utc_start.astimezone(zone).isoformat()})
        cursor += step
    return slots
