"""Weekend windows in New York time, converted to UTC milliseconds (DST-safe)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import config

NY = ZoneInfo(config.TZ)
UTC = ZoneInfo("UTC")
HOUR = 3_600_000

# NYSE full-day closures that sit next to a weekend (a Friday or Monday holiday). On those weekends the
# external price pauses for longer than the documented window, so they are left out.
# 2026 list from NYSE's published calendar; Good Friday was 3 Apr 2026.
NYSE_HOLIDAYS = {
    date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 25),
    date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25),
    date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15),
}


def _ms(d: date, hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    dt = datetime.combine(d, time(h, m), tzinfo=NY)
    return int(dt.astimezone(UTC).timestamp() * 1000)


def weekend_bounds(friday: date, dex: str) -> tuple[int, int]:
    """(stop_ms, resume_ms) for the weekend that follows `friday`."""
    w = config.WINDOWS[dex]
    stop = _ms(friday + timedelta(days=w["stop"][0] - 4), w["stop"][1])
    resume = _ms(friday + timedelta(days=w["resume"][0] - 4 + (7 if w["resume"][0] < 4 else 0)), w["resume"][1])
    return stop, resume


def monday_open_ms(friday: date) -> int:
    """Monday 10:00 ET: 30 minutes after the US cash open, the first hour boundary after it.
    Hourly candles cannot show 09:30, so the reopen price is read at 10:00."""
    return _ms(friday + timedelta(days=3), "10:00")


def holiday_adjacent(friday: date) -> bool:
    """True when the Friday or the following Monday is an NYSE holiday."""
    return friday in NYSE_HOLIDAYS or (friday + timedelta(days=3)) in NYSE_HOLIDAYS


def fridays(first_ms: int, last_ms: int) -> list[date]:
    """Every Friday (New York date) whose weekend is fully inside [first_ms, last_ms]."""
    d = datetime.fromtimestamp(first_ms / 1000, NY).date()
    d += timedelta(days=(4 - d.weekday()) % 7)
    out = []
    while True:
        # the latest resume among dexes is Monday 09:30 ET; need one more hour after it for the post-resume candle
        end = _ms(d + timedelta(days=3), "11:00")
        if end > last_ms:
            break
        if _ms(d, "16:00") - 2 * HOUR >= first_ms:
            out.append(d)
        d += timedelta(days=7)
    return out
