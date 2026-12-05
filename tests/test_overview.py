from datetime import datetime, timezone
from tariffkollen import web
from tariffkollen.core import Hour, expected_hours
from tariffkollen.store import Store
from tariffkollen.gothenburg import month_bounds

def test_overview_completed_hours(tmp_path, monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026,11,28,12,30,tzinfo=timezone.utc).astimezone(tz)
    monkeypatch.setattr(web,"datetime",Clock)
    monkeypatch.setenv("TARIFFKOLLEN_DB",str(tmp_path/"data.sqlite"))
    start,_=month_bounds("2026-11")
    cutoff=Clock(2026,11,28,12,tzinfo=timezone.utc)
    hours=list(expected_hours(start,cutoff))
    db=Store(tmp_path/"data.sqlite")
    db.put([Hour(h,1,"influx") for h in hours])
    db.close()
    class API:
        def __init__(self,*args): pass
        def prices(self,*args): raise OSError()
    monkeypatch.setattr(web,"GridAPI",API)
    monkeypatch.setattr(web,"pilot_cost",lambda *args,**kwargs: {"hourly_prices":dict.fromkeys(hours,.5),"transfer_rate":.06,"fixed_unrounded":200,"price_basis":"published_prelaunch","simulation":True,"period_total_sek":round(200+.56*len(hours),2),"known_effect_sek":.5*len(hours)})
    result=web.tariff_overview(6,"day")
    assert result["month"]=="2026-11"
    assert result["summary"]["missing_hours"]==0
    assert result["summary"]["effect_sek"]==135
    assert abs(result["cumulative_rows"][-1]["total_sek"]-result["summary"]["period_total_sek"])<.01
    assert abs(result["cumulative_rows"][-1]["pilot"]["total_sek"]-result["summary"]["pilot"]["period_total_sek"])<.01
    assert "hourly_prices" not in result["summary"]["pilot"]
    assert result["current_price_sek_per_kw"] is None

    running_fixed=running_pilot=0
    for daily, cumulative in zip(result["rows"],result["cumulative_rows"],strict=True):
        running_fixed+=daily["total_sek"]
        running_pilot+=daily["pilot"]["total_sek"]
        assert daily["month"]==cumulative["month"]
        assert abs(running_fixed-cumulative["total_sek"])<1e-8
        assert abs(running_pilot-cumulative["pilot"]["total_sek"])<1e-8
    assert result["rows"][-1]["total_sek"]<result["cumulative_rows"][-1]["total_sek"]
    assert result["axis"][-1]=="2026-11-30"
    assert result["cumulative_rows"][-1]["month"]=="2026-11-28"

    # The full fees are distributed over elapsed hours, not charged on day one.
    for daily in result["rows"]:
        assert abs(daily["fixed_sek"]-200*daily["expected_hours"]/len(hours))<1e-8
        assert abs(daily["effect_sek"]-135*daily["expected_hours"]/len(hours))<1e-8
        assert abs(daily["pilot"]["fixed_sek"]-200*daily["expected_hours"]/len(hours))<1e-8
    assert abs(sum(d["fixed_sek"] for d in result["rows"])-200)<1e-8
    assert abs(sum(d["effect_sek"] for d in result["rows"])-135)<1e-8
