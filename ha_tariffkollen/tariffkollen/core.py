"""Hourly import energy and tariff calculation primitives; amounts in SEK."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite
from zoneinfo import ZoneInfo

UTC = timezone.utc
LOCAL = ZoneInfo("Europe/Stockholm")

def hour_key(t: datetime) -> datetime:
    if t.utcoffset() is None:
        raise ValueError("Timezone-aware timestamp required")
    t = t.astimezone(UTC)
    if t.minute or t.second or t.microsecond:
        raise ValueError("Expected hour boundary")
    return t

@dataclass(frozen=True)
class Hour:
    start: datetime
    kwh: float
    source: str
    def __post_init__(self):
        object.__setattr__(self, "start", hour_key(self.start))
        if not isfinite(self.kwh) or self.kwh < 0:
            raise ValueError("Invalid import energy")
    @property
    def kw(self):
        return self.kwh  # exactly one elapsed hour

def expected_hours(start, end):
    start, end = hour_key(start), hour_key(end)
    if end < start:
        raise ValueError("Invalid interval")
    while start < end:
        yield start
        start += timedelta(hours=1)

def merge_hours(primary, supplement):
    """Primary wins; return merged data and conflicting timestamps."""
    result = {}
    conflicts = set()
    for row in [*primary, *supplement]:
        if row.start in result:
            if abs(result[row.start].kwh - row.kwh) > 1e-6:
                conflicts.add(row.start)
        else:
            result[row.start] = row
    return result, sorted(conflicts)

def missing_hours(rows, start, end):
    return [t for t in expected_hours(start, end) if t not in rows]

def dynamic_cost(rows, prices, start, end):
    """Return known subtotal and missing energy/price hours; not an invoice."""
    total = 0.0
    missing = []
    for t in expected_hours(start, end):
        if t not in rows or t not in prices or not isfinite(prices[t]):
            missing.append(t)
        else:
            total += rows[t].kw * prices[t]
    return total, missing

def daily_peak_average(rows, count=3):
    """For prefiltered hours in one billing month; caller validates coverage."""
    if count < 1:
        raise ValueError("Invalid peak count")
    peaks = {}
    months = set()
    for row in rows:
        day = row.start.astimezone(LOCAL).date()
        months.add((day.year, day.month))
        peaks[day] = max(peaks.get(day, 0), row.kw)
    if len(months) > 1 or len(peaks) < count:
        raise ValueError("Expected one month and sufficient distinct days")
    return sum(sorted(peaks.values(), reverse=True)[:count]) / count
