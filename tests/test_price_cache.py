from datetime import datetime, timedelta, timezone
from tariffkollen.api import GridAPI
from tariffkollen.price_cache import cached_prices

def test_actual_cache(tmp_path,monkeypatch):
    monkeypatch.setenv("TARIFFKOLLEN_DB",str(tmp_path/"data.sqlite"))
    start=datetime(2026,12,5,9,tzinfo=timezone.utc)
    end=start+timedelta(hours=1)
    row={"start":start.isoformat(),"end":end.isoformat(),"priceIncVat":0}
    payload={"currency":"SEK","unit":"kW","actual":[row],"preview":[dict(row,priceIncVat=5)],"created":start.isoformat()}
    api=GridAPI()
    monkeypatch.setattr(api,"get",lambda *a,**k:payload)
    assert api.prices("GN6KWST",start,end,forward=True)["created"]==start.isoformat()
    def fail(*a,**k): raise AssertionError("Cache should avoid HTTP request")
    api2=GridAPI()
    monkeypatch.setattr(api2,"get",fail)
    assert api2.prices("GN6KWST",start,end)["actual"]==[row]
    assert cached_prices("GN14KWST",start,end)==[]
    assert cached_prices("GN6KWST",end,end+timedelta(hours=1))==[]
