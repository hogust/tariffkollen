"""Conservative conversion of cumulative Wh readings to hourly energy."""
from bisect import bisect_left
from datetime import timedelta, timezone
from math import isfinite
from .core import Hour, expected_hours

def counter_hours(samples, start, end, max_gap=timedelta(minutes=10), source="influx"):
    """Bound changing counters conservatively and retain logged flat intervals."""
    if max_gap <= timedelta(0):
        raise ValueError("max_gap must be positive")
    data = {}
    for t,v in samples:
        if t.utcoffset() is None or not isfinite(v) or v < 0:
            raise ValueError("Invalid counter sample")
        t = t.astimezone(timezone.utc)
        if t in data and data[t] != v:
            raise ValueError("Conflicting counter samples")
        data[t] = v
    ts = sorted(data)
    def boundary(t):
        i = bisect_left(ts,t)
        if i < len(ts) and ts[i] == t:
            return data[t]
        if i == 0 or i == len(ts):
            return None
        a,b = ts[i-1],ts[i]
        if data[a] == data[b]:
            return data[a]
        if b-a > max_gap or data[b] < data[a]:
            return None
        return data[a]+(data[b]-data[a])*(t-a)/(b-a)
    rows, gaps = [], {}
    for a in expected_hours(start,end):
        b = a+timedelta(hours=1)
        first, last = bisect_left(ts, a), bisect_left(ts, b)
        x,y = boundary(a),boundary(b)
        if x is None or y is None:
            gaps[a]="missing_boundary"
            continue
        interior = [(t,data[t]) for t in ts[first:last] if t>a]
        points = [(a,x),*interior,(b,y)]
        if x == y and first == last:
            # Matching readings on either side alone do not prove logging in this hour.
            gaps[a] = "missing_samples"
            continue
        if any(v2 < v1 or (v2 > v1 and t2-t1 > max_gap)
               for (t1,v1),(t2,v2) in zip(points,points[1:])):
            gaps[a]="reset_or_gap"
            continue
        rows.append(Hour(a,(y-x)/1000,source))
    return rows,gaps
