"""Cost increments by elapsed hour, retaining monthly tariff context."""
from datetime import timedelta
from .core import LOCAL, expected_hours
from .gothenburg import monthly_cost
from .gothenburg import NORMAL_TIME, FIXED_SEK, high_price, monthly_rows, month_bounds

def interval_rows(month, level, observations, pilot, cutoff, allocation='accrual'):
    start,end=month_bounds(month)
    rows,conflicts=monthly_rows(observations)
    conflicts=set(conflicts)
    hours=list(expected_hours(start,max(start,min(end,cutoff))))
    if allocation not in ('accrual','allocated','variable','overview'):
        raise ValueError('Invalid allocation')
    month_hours=len(list(expected_hours(start,end)))
    month_result=monthly_cost(month,level,observations,cutoff=cutoff) if allocation in ('allocated','overview') else None
    peaks={}
    prior=0.0
    peak_unknown=False
    for i,h in enumerate(hours):
        row=rows.get(h)
        kwh=row.kwh if row is not None and h not in conflicts else None
        if high_price(h):
            if kwh is None:
                peak_unknown=True
            else:
                day=h.astimezone(NORMAL_TIME).date()
                peaks[day]=max(peaks.get(day,0),kwh)
        # Current charge uses the available distinct-day maxima, up to three.
        top=sorted(peaks.values(),reverse=True)[:3]
        accrued=sum(top)*135/len(top) if top else 0
        increment=None if peak_unknown else accrued-prior
        prior=accrued
        p=None
        if pilot and "hourly_prices" in pilot:
            price=pilot["hourly_prices"].get(h)
            p={"fixed_sek":pilot["fixed_unrounded"] if i==0 else 0,
               "known_transfer_sek":None if kwh is None else kwh*pilot["transfer_rate"],
               "known_effect_sek":None if price is None or kwh is None else price*kwh,
               "price_basis":pilot["price_basis"]}
        fixed=FIXED_SEK[level] if i==0 else 0
        if allocation in ("allocated","overview"):
            divisor=len(hours) if allocation=="overview" else month_hours
            fixed=FIXED_SEK[level]/divisor
            increment=None if month_result["effect_sek"] is None or not hours else month_result["effect_sek"]/len(hours)
            if p is not None: p["fixed_sek"]=pilot["fixed_unrounded"]/divisor
        elif allocation=="variable":
            fixed=0
            increment=0
            if p is not None: p["fixed_sek"]=0
        yield h,{"fixed_sek":fixed,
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
            item['partial_'+field]=sum(r[field] for r in selected if r[field] is not None) if any(r[field] is not None for r in selected) else None
        item["total_sek"]=total([item[k] for k in ("fixed_sek","known_transfer_sek","effect_sek")])
        item["known_subtotal_sek"]=sum(r[k] for r in selected for k in ("fixed_sek","known_transfer_sek","effect_sek") if r[k] is not None)
        item["partial"]=item["total_sek"] is None
        p=[r["pilot"] for r in selected]
        item["pilot"]=None
        if all(r is not None for r in p):
            model={field:total([r[field] for r in p]) for field in ("fixed_sek","known_transfer_sek","known_effect_sek")}
            for field in ('fixed_sek','known_transfer_sek','known_effect_sek'):
                model['partial_'+field]=sum(r[field] for r in p if r[field] is not None) if any(r[field] is not None for r in p) else None
            basis={r["price_basis"] for r in p}
            model["price_basis"]=next(iter(basis)) if len(basis)==1 else "mixed"
            model["simulation"]=any(b!="pilot" for b in basis)
            model["total_sek"]=total([model[k] for k in ("fixed_sek","known_transfer_sek","known_effect_sek")])
            model["known_subtotal_sek"]=sum(r[k] for r in p for k in ("fixed_sek","known_transfer_sek","known_effect_sek") if r[k] is not None)
            model["partial"]=model["total_sek"] is None
            item["pilot"]=model
        result.append(item)
    return result


def peak_days(month, observations, cutoff):
    start,end=month_bounds(month)
    rows,conflicts=monthly_rows(observations)
    conflicts=set(conflicts)
    days={}
    for h in expected_hours(start,max(start,min(end,cutoff))):
        day=h.astimezone(NORMAL_TIME).date().isoformat()
        d=days.setdefault(day,{"day":day,"month":month,"peak_kw":None,"peak_hour":None,"missing_high_hours":0,"high_hours":0})
        if not high_price(h): continue
        d["high_hours"]+=1
        if h not in rows or h in conflicts:
            d["missing_high_hours"]+=1
            continue
        if d["peak_kw"] is None or rows[h].kw>d["peak_kw"]:
            d["peak_kw"]=rows[h].kw
            d["peak_hour"]=h.astimezone(LOCAL).isoformat()
    top=sorted((d for d in days.values() if d["peak_kw"] is not None),key=lambda d:(-d["peak_kw"],d["day"]))[:3]
    incomplete=any(d["missing_high_hours"] for d in days.values())
    top_days={d["day"] for d in top}
    average=sum(d["peak_kw"] for d in top)/3 if len(top)==3 and not incomplete else (0 if not any(d["high_hours"] for d in days.values()) else None)
    provisional = cutoff < end and not incomplete and 0 < len(top) < 3
    if provisional: average = sum(d["peak_kw"] for d in top)/len(top)
    for d in days.values():
        d["top_three"]=d["day"] in top_days
        d["verified_top"]=d["top_three"] and not incomplete
    return {"month":month,"days":list(days.values()),"average_kw":average,
            "effect_sek":None if average is None else average*135,"incomplete":incomplete,
            "peak_days_count":len(top),"effect_provisional":provisional,
            "effect_estimate_sek":sum(d["peak_kw"] for d in top)/len(top)*135 if provisional else None}


def overview_axis(month,resolution):
    """Category labels for the entire billing month, without future observations."""
    start,end=month_bounds(month)
    keys=[]
    for h in expected_hours(start,end):
        local=h.astimezone(LOCAL)
        key=(local.isoformat(timespec="minutes") if resolution=="hour" else
             local.date().isoformat() if resolution=="day" else
             (local.date()-timedelta(days=local.weekday())).isoformat())
        if not keys or keys[-1]!=key: keys.append(key)
    return keys


def peak_headroom(report,hour,energy_kwh,elapsed_minutes):
    """Estimate increase relative to completed high-price daily peaks.
    No increase is charged during low-price hours; no claim when data is missing.
    """
    if not high_price(hour):
        return {"status":"low_price"}
    if report["incomplete"]:
        return {"status":"incomplete"}
    day=hour.astimezone(NORMAL_TIME).date().isoformat()
    daily={d["day"]:d["peak_kw"] for d in report["days"] if d["peak_kw"] is not None}
    others=sorted((v for k,v in daily.items() if k!=day),reverse=True)
    threshold=max(daily.get(day,0),others[2] if len(others)>=3 else 0)
    # With fewer than three days, an additional day's peak can change the
    # divisor itself; avoid claiming a guaranteed no-increase threshold.
    if len(others)<3 and day not in daily:
        return {"status":"insufficient_days"}
    def charge(values):
        top=sorted(values,reverse=True)[:3]
        return sum(top)*135/len(top) if top else 0
    base=charge(daily.values())
    def increase(kw):
        updated={**daily,day:max(daily.get(day,0),kw)}
        return max(0,charge(updated.values())-base)
    remaining=max(0,1-elapsed_minutes/60)
    available=max(0,threshold-energy_kwh)
    forecast=energy_kwh/(elapsed_minutes/60) if elapsed_minutes>=5 else None
    return {"status":"ok","threshold_kw":threshold,"remaining_kwh":available,
            "remaining_average_kw":available/remaining if remaining>0 else None,
            "increase_floor_sek":increase(energy_kwh),
            "increase_forecast_sek":increase(forecast) if forecast is not None else None,
            "forecast_kw":forecast}
