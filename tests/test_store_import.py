from datetime import datetime, timedelta, timezone
from tariffkollen.store import Store
from tariffkollen.core import Hour
from tariffkollen.importer import read_hours

def test_store_sources(tmp_path):
    t = datetime(2025,1,1,tzinfo=timezone.utc)
    s = Store(tmp_path / "test.db")
    s.put([Hour(t,1,"influx"),Hour(t,2,"file")])
    assert len(s.read(t,t+timedelta(hours=1))) == 2
    s.close()

def test_import(tmp_path):
    p = tmp_path / "hours.csv"
    p.write_text("time;energy\n2025-01-01T00:00:00+01:00;1500\n")
    rows = read_hours(p,"time","energy","Wh")
    assert rows[0].kwh == 1.5
    assert rows[0].start.hour == 23
