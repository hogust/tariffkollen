"""Cost increments by elapsed hour, retaining monthly tariff context."""
from datetime import timedelta
from .core import LOCAL, expected_hours
from .gothenburg import NORMAL_TIME, FIXED_SEK, high_price, monthly_rows, month_bounds

def interval_rows(month, level, observations, pilot, cutoff):
    start,end=month_bounds(month)
    rows,conflicts=monthly_rows(observations)
    conflicts=set(conflicts)
    peaks={}
    prior=0.0
    peak_unknown=False
    for i,h in enumerate(expected_hours(start,max(start,min(end,cutoff)))):
        row=rows.get(h)
        kwh=row.kwh if row is not None and h not in conflicts else None
        if high_price(h):
            if kwh is None:
                peak_unknown=True
            else:
                day=h.astimezone(NORMAL_TIME).date()
                peaks[day]=max(peaks.get(day,0),kwh)
        # Lower-bound accrual until three days are observed. Unknown after missing peak input.
        accrued=sum(sorted(peaks.values(),reverse=True)[:3])*45
        increment=None if peak_unknown else accrued-prior
        prior=accrued
        p=None
        if pilot and "hourly_prices" in pilot:
            price=pilot["hourly_prices"].get(h)
            p={"fixed_sek":pilot["fixed_unrounded"] if i==0 else 0,
               "known_transfer_sek":None if kwh is None else kwh*pilot["transfer_rate"],
               "known_effect_sek":None if price is None or kwh is None else price*kwh,
               "price_basis":pilot["price_basis"]}
        yield h,{"fixed_sek":FIXED_SEK[level] if i==0 else 0,
                 "known_transfer_sek":None if kwh is None else kwh*.065,
                 "effect_sek":increment,"pilot":p,"energy_kwh":kwh}

def aggregate(records, resolution, cumulative=False):
    if resolution not in ("hour","day","week","month"):
        raise ValueError("Invalid resolution")
    buckets={}
    for h,row in records:
        local=h.astimezone(LOCAL)
        key=(local.isoformat(timespec="minutes") if resolution=="hour" else
             local.date().isoformat() if resolution=="day" else
             (local.date()-timedelta(days=local.weekday())).isoformat() if resolution=="week" else
             local.strftime("%Y-%m"))
        buckets.setdefault(key,[]).append(row)
    result=[]
    previous=[]
    def total(values):
        return None if any(v is None for v in values) else sum(values)
    for key,group in buckets.items():
        previous.extend(group)
        selected=previous if cumulative else group
        item={"month":key,"expected_hours":len(group),"energy_kwh":total([r["energy_kwh"] for r in selected])}
        for field in ("fixed_sek","known_transfer_sek","effect_sek"):
            item[field]=total([r[field] for r in selected])
        item["total_sek"]=total([item[k] for k in ("fixed_sek","known_transfer_sek","effect_sek")])
        p=[r["pilot"] for r in selected]
        item["pilot"]=None
        if all(r is not None for r in p):
            model={field:total([r[field] for r in p]) for field in ("fixed_sek","known_transfer_sek","known_effect_sek")}
            basis={r["price_basis"] for r in p}
            model["price_basis"]=next(iter(basis)) if len(basis)==1 else "mixed"
            model["simulation"]=any(b!="pilot" for b in basis)
            model["total_sek"]=total([model[k] for k in ("fixed_sek","known_transfer_sek","known_effect_sek")])
            item["pilot"]=model
        result.append(item)
    return result
