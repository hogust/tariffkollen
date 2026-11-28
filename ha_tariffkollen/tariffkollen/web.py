"""Initial local web UI; manual dynamic-price comparison only."""
import os, tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime
from html import escape
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse
from .store import Store
from .core import merge_hours, missing_hours, expected_hours
from .importer import read_hours

from . import jobs

@asynccontextmanager
async def lifespan(app):
    jobs.start_worker()
    try:
        yield
    finally:
        jobs.stop_worker()

app=FastAPI(title="Tariffkollen", lifespan=lifespan)
def store():
    path=Path(os.environ.get("TARIFFKOLLEN_DB","data/tariffkollen.sqlite"))
    path.parent.mkdir(parents=True,exist_ok=True)
    return Store(path)

@app.get("/",response_class=HTMLResponse)
def home():
    return Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")

@app.post("/import")
async def upload(file:UploadFile=File(...),timestamp_column:str=Form(...),value_column:str=Form(...),unit:str=Form("kWh"),delimiter:str=Form(";")):
    name=Path(file.filename or "").name
    suffix=Path(name).suffix.lower()
    if suffix not in (".csv",".xlsx"):
        raise HTTPException(400,"Expected CSV or XLSX")
    data=await file.read(20*1024*1024+1)
    if len(data)>20*1024*1024:
        raise HTTPException(413,"File too large")
    try:
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/name
            p.write_bytes(data)
            rows=read_hours(p,timestamp_column,value_column,unit,delimiter=delimiter)
        s=store()
        try: s.put(rows)
        finally: s.close()
    except (ValueError,KeyError,TypeError) as e:
        raise HTTPException(400,str(e))
    return {"imported":len(rows),"source":"file:"+name}

@app.get("/coverage")
def coverage(start:str,end:str):
    try:
        a,b=datetime.fromisoformat(start),datetime.fromisoformat(end)
        if b<=a or (b-a).days>3660:
            raise ValueError("Invalid interval")
        s=store()
        try: rows=s.read(a,b)
        finally: s.close()
        # Explicit provisional policy: file observations before other sources.
        merged,conflicts=merge_hours([r for r in rows if r.source.startswith("file:")],[r for r in rows if not r.source.startswith("file:")])
        missing=missing_hours(merged,a,b)
        total=sum(1 for _ in expected_hours(a,b))
        return {"expected_hours":total,"available_hours":len(merged),"coverage":len(merged)/total if total else None,"missing_hours":missing,"conflicts":conflicts,"known_kwh":sum(r.kwh for r in merged.values())}
    except (ValueError,TypeError) as e:
        raise HTTPException(400,str(e))


@app.post("/influx/test")
def influx_test(base_url:str=Form(...),database:str=Form(...),username:str=Form(""),password:str=Form("")):
    from .influx import Influx
    from urllib.parse import urlsplit
    allowed=os.environ.get("TARIFFKOLLEN_INFLUX_URL","http://a0d7b954-influxdb:8086").rstrip("/")
    if base_url.rstrip("/") != allowed:
        raise HTTPException(400,"Server must match TARIFFKOLLEN_INFLUX_URL")
    try:
        client=Influx(allowed,database,username or None,password)
        return {"connected":True,"measurements":client.measurements()}
    except Exception:
        raise HTTPException(502,"InfluxDB connection failed; check network and credentials")


def influx_client(base_url,database,username,password):
    from .influx import Influx
    allowed=os.environ.get("TARIFFKOLLEN_INFLUX_URL","http://a0d7b954-influxdb:8086").rstrip("/")
    if base_url.rstrip("/") != allowed:
        raise HTTPException(400,"Server must match TARIFFKOLLEN_INFLUX_URL")
    return Influx(allowed,database,username or None,password)

@app.post("/influx/discover")
def discover(base_url:str=Form(...),database:str=Form(...),username:str=Form(""),password:str=Form("")):
    client=influx_client(base_url,database,username,password)
    try:
        from .influx import identifier, literal
        found=[]
        for row in client.measurements():
            measurement=row["name"]
            for entity in ("total_import","sensor.total_import","aktuellt_natutbyte","sensor.aktuellt_natutbyte"):
                tags=client._query(f"SHOW TAG VALUES FROM {identifier(measurement)} WITH KEY = \"entity_id\" WHERE entity_id = {literal(entity)}")
                if tags:
                    found.append({"measurement":measurement,"entity":entity,"bounds":client.bounds(measurement,entity)})
        return {"sensors":found}
    except Exception:
        raise HTTPException(502,"Sensor discovery failed")

@app.post("/influx/sync")
def sync(start:str=Form(...),end:str=Form(...),measurement:str=Form(...),entity:str=Form(...),base_url:str=Form(...),database:str=Form(...),username:str=Form(""),password:str=Form("")):
    from datetime import timedelta, timezone
    from .meter import counter_hours
    from .core import hour_key
    client=influx_client(base_url,database,username,password)
    try:
        a,b=hour_key(datetime.fromisoformat(start)),hour_key(datetime.fromisoformat(end))
        if not a<b<=datetime.now(timezone.utc) or b-a>timedelta(days=7):
            raise ValueError("Select a completed interval of at most 7 days")
        if entity not in ("total_import","sensor.total_import"):
            raise ValueError("Only cumulative total_import in Wh is supported")
        samples=client.samples(measurement,entity,a-timedelta(minutes=10),b+timedelta(minutes=10))
        rows,gaps=counter_hours(samples,a,b,source=f"influx:{database}:{measurement}:{entity}")
        s=store()
        try: s.put(rows)
        finally: s.close()
        return {"samples":len(samples),"imported_hours":len(rows),"missing_hours":len(gaps),"known_kwh":sum(r.kwh for r in rows),"gaps":[{"hour":t.isoformat(),"reason":reason} for t,reason in gaps.items()]}
    except ValueError as e:
        raise HTTPException(400,str(e))
    except Exception:
        raise HTTPException(502,"Historical import failed")


@app.post("/jobs/configure")
def configure_job(base_url:str=Form(...),database:str=Form(...),username:str=Form(""),password:str=Form("")):
    client=influx_client(base_url,database,username,password)
    try: jobs.configure(client,base_url,database,username,password)
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception: raise HTTPException(502,"Could not configure historical import")
    return jobs.status()

@app.get("/jobs/status")
def job_status():
    return jobs.status()

@app.post("/jobs/control")
def job_control(enabled:bool=Form(...)):
    try: jobs.enable(enabled)
    except ValueError as e: raise HTTPException(400,str(e))
    return jobs.status()

@app.get("/coverage/months")
def monthly_coverage():
    from .core import LOCAL
    from datetime import timezone
    state=jobs.status()
    if not state: return []
    a=datetime.fromisoformat(state["start"]).astimezone(LOCAL).replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    end=datetime.fromisoformat(state["cursor"])
    result=[]
    while a.astimezone(timezone.utc)<end:
        b=a.replace(year=a.year+(a.month==12),month=a.month%12+1)
        row=coverage(a.isoformat(),min(b.astimezone(timezone.utc),end).isoformat())
        result.append({"month":a.strftime("%Y-%m"),"available":row["available_hours"],"expected":row["expected_hours"],"known_kwh":row["known_kwh"]})
        a=b
    return result
