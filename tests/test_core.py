from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from tariffkollen.core import Hour, expected_hours, merge_hours, dynamic_cost, daily_peak_average

def test_dst():
    z = ZoneInfo("Europe/Stockholm")
    assert len(list(expected_hours(datetime(2025,3,30,tzinfo=z), datetime(2025,3,31,tzinfo=z)))) == 23
    assert len(list(expected_hours(datetime(2025,10,26,tzinfo=z), datetime(2025,10,27,tzinfo=z)))) == 25

def test_merge_and_missing_prices():
    t = datetime(2025,1,1,tzinfo=timezone.utc)
    rows, conflicts = merge_hours([Hour(t,2,"file")],[Hour(t,3,"influx")])
    assert conflicts == [t]
    assert dynamic_cost(rows,{t:4},t,t+timedelta(hours=2)) == (8,[t+timedelta(hours=1)])

def test_distinct_days():
    t = datetime(2025,1,1,tzinfo=timezone.utc)
    rows = [Hour(t,10,"file"), Hour(t+timedelta(hours=1),9,"file"), Hour(t+timedelta(days=1),5,"file"), Hour(t+timedelta(days=2),3,"file")]
    assert daily_peak_average(rows) == 6
