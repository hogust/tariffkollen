"""Persistent cache for validated production billing prices only."""
import os, sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from math import isfinite
from .core import hour_key, expected_hours

def cached_prices(product,start,end,payload=None):
    path=Path(os.environ.get("TARIFFKOLLEN_DB","data/tariffkollen.sqlite")).with_name("prices.sqlite")
    path.parent.mkdir(parents=True,exist_ok=True)
    records=[]
    if payload is not None:
        if payload["currency"]!="SEK" or payload["unit"]!="kW": raise ValueError("Invalid price unit")
        seen=set()
        for row in payload["actual"]:
            h=hour_key(datetime.fromisoformat(row["start"]))
            stop=hour_key(datetime.fromisoformat(row["end"]))
            v=row["priceIncVat"]
            if not start<=h<end or stop-h!=timedelta(hours=1) or h in seen or type(v) not in (int,float) or not isfinite(v):
                raise ValueError("Invalid actual price")
            seen.add(h)
            records.append((product,h.isoformat(),v))
    db=sqlite3.connect(path)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS actual (product TEXT, hour TEXT, price REAL, PRIMARY KEY(product,hour))")
            db.executemany("INSERT INTO actual VALUES (?,?,?) ON CONFLICT(product,hour) DO UPDATE SET price=excluded.price",records)
        return [{"start":h,"end":(datetime.fromisoformat(h)+timedelta(hours=1)).isoformat(),"priceIncVat":v}
                for h,v in db.execute("SELECT hour,price FROM actual WHERE product=? AND hour>=? AND hour<? ORDER BY hour",(product,hour_key(start).isoformat(),hour_key(end).isoformat()))]
    finally: db.close()
