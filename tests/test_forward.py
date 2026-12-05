from datetime import datetime, timedelta, timezone
import pytest
from tariffkollen.forward import forward_prices

def test_forward_actual_overrides_preview():
    start=datetime(2026,12,5,9,tzinfo=timezone.utc)
    def entry(h,value):
        a=start+timedelta(hours=h)
        return {"start":a.isoformat(),"end":(a+timedelta(hours=1)).isoformat(),"priceIncVat":value}
    payload={"currency":"SEK","unit":"kW","actual":[entry(0,0)],"preview":[entry(0,2),entry(1,3)]}
    rows=forward_prices(payload,start,start+timedelta(hours=3))
    assert [(r["price"],r["basis"]) for r in rows]==[(0,"actual"),(3,"preview"),(None,None)]
    with pytest.raises(ValueError):
        forward_prices(dict(payload,unit="kWh"),start,start+timedelta(hours=3))
    with pytest.raises(ValueError):
        forward_prices(dict(payload,actual=[entry(0,1),entry(0,2)]),start,start+timedelta(hours=3))
