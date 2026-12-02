from datetime import datetime, timezone, timedelta
from tariffkollen import web
from tariffkollen.core import Hour
from tariffkollen.store import Store

class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026,12,2,13,30,tzinfo=timezone.utc).astimezone(tz)

def test_sync_without_job(tmp_path,monkeypatch):
    monkeypatch.setattr(web,"datetime",Clock)
    monkeypatch.setattr(web.jobs,"load",lambda:{})
    monkeypatch.setenv("TARIFFKOLLEN_DB",str(tmp_path/"data.sqlite"))
    db=Store(tmp_path/"data.sqlite")
    db.put([Hour(Clock(2026,12,2,11,tzinfo=timezone.utc),1,"influx")])
    db.close()
    result=web.sync_status()
    assert not result["configured"]
    assert result["lag_hours"]==1

def test_live_power(tmp_path,monkeypatch):
    monkeypatch.setattr(web,"datetime",Clock)
    monkeypatch.setattr(web.jobs,"load",lambda:{"enabled":True})
    class Client:
        def samples(self,measurement,entity,start,end):
            assert (measurement,entity)==("W","aktuellt_natutbyte")
            return [(end-timedelta(seconds=5),-1234)]
    monkeypatch.setattr(web.jobs,"job_client",lambda state:Client())
    result=web.live_power()
    assert result["status"]=="ok"
    assert result["net_kw"]==-1.234
    assert result["age_seconds"]==5
    assert not result["sign_verified"]
