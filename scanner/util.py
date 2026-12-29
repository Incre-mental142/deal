"""Small shared helpers."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    return datetime.now(IST)


def today_ist():
    return now_ist().date()


def ist_pretty(dt: datetime) -> str:
    return dt.strftime("%d %b %Y, %H:%M IST")


def iso_dt(value: str) -> datetime:
    """Parse 'YYYY-MM-DDTHH:MM' or 'YYYY-MM-DDTHH:MM:SS' (naive local times)."""
    value = value.strip()
    if value.endswith("Z"):
        value = value[:-1]
    if "+" in value[10:]:
        value = value[:10] + value[10 : value.index("+", 10)]
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return datetime.fromisoformat(value[:16])


def iso_duration_hours(value: str | None) -> float:
    """Parse ISO-8601 duration like 'PT9H30M' into hours."""
    if not value:
        return 0.0
    v = value.strip()
    hours, minutes, seconds = 0, 0, 0
    num = ""
    for ch in v:
        if ch.isdigit():
            num += ch
        else:
            if num:
                if ch == "H":
                    hours = int(num)
                elif ch == "M":
                    minutes = int(num)
                elif ch == "S":
                    seconds = int(num)
            num = ""
    return hours + minutes / 60 + seconds / 3600


def median(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    n = len(s)
    if n % 2 == 1:
        return float(s[n // 2])
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def fmt_inr(x: float) -> str:
    return "₹" + f"{int(round(x)):,}"


def date_short(iso: str) -> str:
    """'2026-02-10' -> '10 Feb'"""
    return datetime.fromisoformat(iso).strftime("%d %b")


def date_pretty(iso: str) -> str:
    """'2026-02-10' -> 'Tue, 10 Feb'"""
    return datetime.fromisoformat(iso).strftime("%a, %d %b")


def nights_between(out_iso: str, ret_iso: str) -> int:
    out = datetime.fromisoformat(out_iso)
    ret = datetime.fromisoformat(ret_iso)
    return (ret - out).days


def add_days_iso(base_iso: str, days: int) -> str:
    return (datetime.fromisoformat(base_iso) + timedelta(days=days)).date().isoformat()


def month_key(iso: str) -> str:
    return iso[:7]  # YYYY-MM


def month_label(key: str) -> str:
    d = datetime.fromisoformat(key + "-01")
    return d.strftime("%b %Y")
