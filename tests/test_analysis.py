from datetime import datetime
from tariffkollen.analysis import aggregate, interval_rows
from tariffkollen.core import Hour, expected_hours
from tariffkollen.gothenburg import month_bounds, monthly_cost

def test_full_month_reconciles():
    a,b=month_bounds("2025-01")
    hours=list(expected_hours(a,b))
    rows=[Hour(h,1,"influx") for h in hours]
    pilot={"hourly_prices":dict.fromkeys(hours,0.5),"transfer_rate":.06,"fixed_unrounded":200,"price_basis":"simulated"}
    result=aggregate(interval_rows("2025-01",6,rows,pilot,b),"month")[0]
    assert abs(result["total_sek"]-monthly_cost("2025-01",6,rows)["total_sek"])<.01
    assert abs(result["pilot"]["known_effect_sek"]-372)<.01

def test_missing_peak_is_not_zero():
    a,b=month_bounds("2025-01")
    result=aggregate(interval_rows("2025-01",6,[],None,b),"month")[0]
    assert result["total_sek"] is None
    assert result["effect_sek"] is None
    assert result["pilot"] is None

def test_dst_hour_labels_distinct():
    from datetime import timezone
    row={"fixed_sek":0,"known_transfer_sek":1,"effect_sek":0,"pilot":None,"energy_kwh":1}
    records=[(datetime(2025,10,26,h,tzinfo=timezone.utc),row) for h in (0,1)]
    result=aggregate(records,"hour")
    assert len(result)==2
    assert result[0]["month"]!=result[1]["month"]


def test_allocation_and_peaks():
    from tariffkollen.analysis import peak_days
    a,b=month_bounds("2025-01")
    hours=list(expected_hours(a,b))
    rows=[Hour(h,1,"influx") for h in hours]
    pilot={"hourly_prices":dict.fromkeys(hours,.5),"transfer_rate":.06,"fixed_unrounded":200,"price_basis":"simulated"}
    actual=aggregate(interval_rows("2025-01",6,rows,pilot,b),"month")[0]
    allocated=aggregate(interval_rows("2025-01",6,rows,pilot,b,allocation="allocated"),"month")[0]
    variable=aggregate(interval_rows("2025-01",6,rows,pilot,b,allocation="variable"),"month")[0]
    assert abs(actual["total_sek"]-allocated["total_sek"])<.01
    assert abs(actual["pilot"]["total_sek"]-allocated["pilot"]["total_sek"])<.01
    assert variable["fixed_sek"]==variable["effect_sek"]==0
    report=peak_days("2025-01",rows,b)
    assert report["average_kw"]==1
    assert report["effect_sek"]==135
    assert sum(d["verified_top"] for d in report["days"])==3
    report=peak_days("2025-01",[],b)
    assert report["incomplete"] and report["effect_sek"] is None
