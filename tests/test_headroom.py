from datetime import datetime
import pytest
from tariffkollen.analysis import overview_axis,peak_headroom,interval_rows,aggregate
from tariffkollen.gothenburg import month_bounds,monthly_cost
from tariffkollen.core import Hour,expected_hours

def test_full_month_axis():
    assert len(overview_axis("2026-12","day"))==31
    assert len(overview_axis("2026-12","hour"))==744
    assert overview_axis("2026-12","day")[-1]=="2026-12-31"

def test_peak_headroom():
    hour=datetime.fromisoformat("2026-12-07T10:00+01:00")
    report={"incomplete":False,"days":[{"day":"2026-12-01","peak_kw":6},{"day":"2026-12-02","peak_kw":5},{"day":"2026-12-03","peak_kw":4}]}
    r=peak_headroom(report,hour,3,30)
    assert r["threshold_kw"]==4
    assert r["remaining_kwh"]==1
    assert r["remaining_average_kw"]==2
    assert r["increase_forecast_sek"]==pytest.approx(90)
    assert r["increase_floor_sek"]==0
    assert peak_headroom(report,hour.replace(hour=21),3,30)["status"]=="low_price"
    assert peak_headroom(dict(report,incomplete=True),hour,3,30)["status"]=="incomplete"

def test_early_month_cost_chart_matches_summary():
    a,_=month_bounds("2026-12")
    b=datetime.fromisoformat("2026-12-02T13:00+01:00")
    rows=[Hour(h,5 if h.astimezone(a.tzinfo).day==1 else 4,"influx") for h in expected_hours(a,b)]
    chart=aggregate(interval_rows("2026-12",14,rows,None,b),"day",True)
    result=monthly_cost("2026-12",14,rows,cutoff=b)
    assert chart[-1]["effect_sek"]==pytest.approx(result["effect_sek"])
