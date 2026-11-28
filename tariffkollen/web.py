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
    return """<!doctype html><html lang="sv"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Tariffkollen</title>
<style>body{font:16px system-ui;max-width:850px;margin:2rem auto;padding:1rem}section{border:1px solid #aaa;border-radius:12px;padding:1rem;margin:1rem 0}label{display:block;margin:.7rem 0}input,select,button{font:inherit;padding:.4rem}small{color:#777}</style>
<h1>Tariffkollen</h1><p>Utvecklingsversion – datainsamling och datakvalitet.</p>
<section><h2>Importera timvärden</h2><form action="import" method="post" enctype="multipart/form-data">
<label>Fil <input type="file" name="file" accept=".csv,.xlsx" required></label>
<label>Tidskolumn <input name="timestamp_column" value="time" required></label>
<label>Värdekolumn <input name="value_column" value="energy" required></label>
<label>Enhet <select name="unit"><option>kWh</option><option>Wh</option><option>kW</option><option>W</option></select></label>
<label>CSV-avgränsare <input name="delimiter" value=";" maxlength="1"></label>
<p><small>Tidsstämplar måste innehålla tidszon. Effektvärden måste vara timmedelvärden.</small></p><button>Importera</button></form></section>
<section><h2>Datatäckning</h2><form action="coverage" method="get">
<label>Från (inklusive) <input name="start" placeholder="2025-01-01T00:00:00+01:00" required></label>
<label>Till (exklusive) <input name="end" placeholder="2025-02-01T00:00:00+01:00" required></label><button>Analysera</button></form></section></html>"""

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
