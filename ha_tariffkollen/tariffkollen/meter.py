"""Conservative conversion of cumulative Wh readings to hourly energy."""
from bisect import bisect_left
from datetime import timedelta, timezone
from math import isfinite
from .core import Hour, expected_hours

# Flat counters may need observations outside the chunk to establish its edges.
# This fetch window does not extend the interpolation limit for changing values.
COUNTER_CONTEXT = timedelta(days=1)
MAX_EVENT_HOUR_KWH = 20

def counter_hours(samples, start, end, max_gap=timedelta(minutes=10), source="influx",
                  change_only=False):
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
        if change_only:
            # A change at the hour boundary belongs to the new hour.
            if first == 0 or last == len(ts):
                gaps[a] = "missing_boundary"
                continue
            adjacent = range(first, last + 1)
            if any(ts[i] - ts[i - 1] > COUNTER_CONTEXT for i in adjacent):
                gaps[a] = "event_logging_gap"
                continue
            if any(data[ts[i]] < data[ts[i - 1]] for i in adjacent):
                gaps[a] = "counter_decreased"
                continue
            energy = (data[ts[last - 1]] - data[ts[first - 1]]) / 1000
            if energy > MAX_EVENT_HOUR_KWH:
                gaps[a] = "hour_above_20_kw"
                continue
            rows.append(Hour(a, energy, source))
            continue
        if first == last:
            # Equal counter observations bracketing the entire hour establish
            # zero import even without a sample inside it. Bound the evidence
            # window; a changing or unbounded counter is not proof of zero.
            if first > 0 and last < len(ts) and ts[last]-ts[first-1] <= COUNTER_CONTEXT and data[ts[first-1]] == data[ts[last]]:
                rows.append(Hour(a, 0, source))
                continue
            gaps[a] = "missing_samples"
            continue
        x,y = boundary(a),boundary(b)
        if x is None or y is None:
            gaps[a]="missing_boundary"
            continue
        interior = [(t,data[t]) for t in ts[first:last] if t>a]
        points = [(a,x),*interior,(b,y)]
        if any(v2 < v1 for (_,v1),(_,v2) in zip(points,points[1:])):
            gaps[a]="counter_decreased"
            continue
        if any(v2 > v1 and t2-t1 > max_gap for (t1,v1),(t2,v2) in zip(points,points[1:])):
            gaps[a]="changing_counter_gap"
            continue
        rows.append(Hour(a,(y-x)/1000,source))
    return rows,gaps


def partial_hour(samples, start, now, change_only=False, max_gap=timedelta(minutes=10)):
    """Read-only estimate to the latest observation, not an extrapolation.
    Change-only mode uses the last observation strictly before the boundary.
    A stale observation or counter reset must not be interpreted as zero load.
    """
    data={}
    for stamp,value in samples:
        if stamp.utcoffset() is None or not isfinite(value) or value<0:
            return {"status":"invalid"}
        stamp=stamp.astimezone(timezone.utc)
        if stamp>now: continue
        if stamp in data and data[stamp]!=value:
            return {"status":"conflict"}
        data[stamp]=value
    ts=sorted(data)
    if not ts or ts[-1]<=start:
        return {"status":"no_recent_sample"}
    last=ts[-1]
    if now-last>max_gap:
        return {"status":"stale","sample_time":last.isoformat()}
    i=bisect_left(ts,start)
    if change_only:
        if i==0 or start-ts[i-1]>COUNTER_CONTEXT:
            return {"status":"missing_boundary"}
        baseline=data[ts[i-1]]
        points=[(ts[i-1],baseline)]+[(t,data[t]) for t in ts[i:]]
    else:
        if i<len(ts) and ts[i]==start:
            baseline=data[start]
        elif i==0 or i==len(ts):
            return {"status":"missing_boundary"}
        else:
            a,b=ts[i-1],ts[i]
            if data[b]<data[a] or (data[a]!=data[b] and b-a>max_gap):
                return {"status":"missing_boundary"}
            baseline=data[a]+(data[b]-data[a])*(start-a)/(b-a)
        points=[(start,baseline)]+[(t,data[t]) for t in ts[i:] if t>start]
    for (a,x),(b,y) in zip(points,points[1:]):
        if y<x: return {"status":"counter_decreased"}
        if (change_only and b-a>COUNTER_CONTEXT) or (not change_only and y>x and b-a>max_gap):
            return {"status":"counter_gap"}
    elapsed=(last-start).total_seconds()/3600
    energy=(data[last]-baseline)/1000
    if energy>MAX_EVENT_HOUR_KWH:
        return {"status":"invalid_energy"}
    return {"status":"ok","hour_start":start.isoformat(),"sample_time":last.isoformat(),
            "energy_kwh":energy,"elapsed_minutes":elapsed*60,
            "elapsed_average_kw":energy/elapsed,"hour_average_floor_kw":energy,
            "age_seconds":round((now-last).total_seconds())}
