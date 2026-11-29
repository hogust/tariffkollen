from datetime import datetime
from tariffkollen import web
from tariffkollen.core import Hour
from tariffkollen.store import Store

def test_month_coverage_without_job(tmp_path, monkeypatch):
    path=tmp_path/"history.sqlite"
    monkeypatch.setenv("TARIFFKOLLEN_DB",str(path))
    monkeypatch.setattr(web.jobs,"status",lambda:{})
    db=Store(path)
    db.put([Hour(datetime.fromisoformat("2025-01-01T00:00:00+01:00"),2,"file:test")])
    db.close()
    result=web.monthly_coverage()
    assert len(result)==1
    assert result[0]["month"]=="2025-01"
    assert result[0]["available"]==1
    assert result[0]["expected"]==744
    assert result[0]["known_kwh"]==2
