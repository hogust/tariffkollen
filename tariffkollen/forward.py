"""Forward prices are separate from billing prices."""
from datetime import datetime, timedelta
from math import isfinite
from .core import hour_key, expected_hours
from .gothenburg import high_price

def forward_prices(payload,start,end):
    if payload["currency"]!="SEK" or payload["unit"]!="kW":
        raise ValueError("Unexpected price unit")
    prices={}
    for basis in ("preview","actual"):
        seen=set()
        for entry in payload.get(basis,[]):
            hour=hour_key(datetime.fromisoformat(entry["start"]))
            stop=hour_key(datetime.fromisoformat(entry["end"]))
            value=entry["priceIncVat"]
            if not start<=hour<end or stop-hour!=timedelta(hours=1) or hour in seen:
                raise ValueError("Invalid price interval")
            if type(value) not in (int,float) or not isfinite(value):
                raise ValueError("Invalid price")
            seen.add(hour)
            prices[hour]=(value,basis)
    return [{"hour":h.isoformat(),"price":prices.get(h,(None,None))[0],
             "basis":prices.get(h,(None,None))[1],"high_price":high_price(h)}
            for h in expected_hours(start,end)]
