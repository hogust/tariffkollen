"""Initial local web UI; manual dynamic-price comparison only."""
import os, tempfile
from pathlib import Path
from datetime import datetime
from html import escape
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse
from .store import Store
from .core import merge_hours, missing_hours, expected_hours
from .importer import read_hours

app=FastAPI(title="Tariffkollen")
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
