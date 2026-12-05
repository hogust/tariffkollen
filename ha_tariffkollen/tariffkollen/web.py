"""Initial local web UI; manual dynamic-price comparison only."""
import os, tempfile
from urllib.parse import urlsplit
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timedelta, timezone
from html import escape
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse
from .store import Store
from .core import LOCAL, merge_hours, missing_hours, expected_hours, resolve_hours
from .importer import read_hours

from . import jobs
from .api import GridAPI
from .influx_settings import change_only_counter, configured_database, read_options
from .gothenburg import FIXED_SEK, month_bounds, monthly_cost, pilot_cost, pilot_price_environment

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
    from hashlib import sha256
    page = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    chart_version = sha256(Path(__file__).with_name("charts.js").read_bytes()).hexdigest()[:16]
    page = page.replace("assets/charts.js", "assets/charts.js?v=" + chart_version)
    database = configured_database() or jobs.load().get("database") or "homeassistant"
    return HTMLResponse(page.replace("__INFLUX_SERVER__", escape(allowed_influx_url() or "", quote=True))
            .replace("__INFLUX_DATABASE__", escape(database, quote=True)), headers={"Cache-Control":"no-store"})

@app.post("/import")
async def upload(file:UploadFile=File(...),timestamp_column:str=Form(...),value_column:str=Form(...),unit:str=Form("kWh"),delimiter:str=Form(";"),source_type:str=Form("file")):
    if source_type not in ("file","grid"):
        raise HTTPException(400,"Ogiltig källtyp.")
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
            rows=read_hours(p,timestamp_column,value_column,unit,source=source_type+':'+name,delimiter=delimiter)
        s=store()
        try: s.put(rows)
        finally: s.close()
    except (ValueError,KeyError,TypeError) as e:
        raise HTTPException(400,str(e))
    return {"imported":len(rows),"source":source_type+":"+name}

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
        merged,conflicts,resolved=resolve_hours(rows)
        missing=missing_hours(merged,a,b)
        total=sum(1 for _ in expected_hours(a,b))
        return {"expected_hours":total,"available_hours":len(merged),"coverage":len(merged)/total if total else None,"missing_hours":missing,"conflicts":conflicts,"resolved_conflicts":resolved,"known_kwh":sum(r.kwh for r in merged.values())}
    except (ValueError,TypeError) as e:
        raise HTTPException(400,str(e))


@app.post("/influx/test")
def influx_test(base_url:str=Form(...),database:str=Form(...),username:str=Form(""),password:str=Form("")):
    client = influx_client(base_url, database, username, password)
    try:
        return {"connected":True,"measurements":client.measurements()}
    except Exception:
        raise HTTPException(502,"InfluxDB connection failed; check network and credentials")


def allowed_influx_url(options_path=Path("/data/options.json")):
    """Resolve the trusted server from deployment config or an existing job."""
    try:
        options = read_options(options_path)
        configured = os.environ.get("TARIFFKOLLEN_INFLUX_URL") or options.get("influx_url")
        if not configured:
            configured = jobs.load().get("base_url")
        url = (configured or "").strip().rstrip("/")
        parts = urlsplit(url)
        if (parts.scheme in ("http", "https") and parts.hostname and parts.port != 0
                and parts.username is None and parts.password is None
                and not (parts.path or parts.query or parts.fragment)
                and not any(char.isspace() for char in url)):
            return url
    except (OSError, ValueError, AttributeError):
        pass
    return None


def influx_connection(base_url, database):
    allowed = allowed_influx_url()
    base_url = (base_url or allowed or "").rstrip("/")
    database = configured_database() or database or jobs.load().get("database") or "homeassistant"
    return base_url, database


def influx_client(base_url,database,username,password):
    from .influx import Influx
    allowed = allowed_influx_url()
    base_url, database = influx_connection(base_url, database)
    if not allowed:
        raise HTTPException(400, "Ange InfluxDB-server i appens HA-konfiguration eller TARIFFKOLLEN_INFLUX_URL.")
    if base_url.rstrip("/") != allowed:
        raise HTTPException(400, "Servern måste matcha appens konfiguration.")
    try:
        local = jobs.local_credentials(allowed)
        if not local and not username and not password:
            saved = jobs.load()
            if saved.get("base_url", "").rstrip("/") == allowed and saved.get("database") == database:
                username, password = saved["username"], saved["password"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(400, "Kontrollera Influx-inloggningen i HA-konfigurationen och eventuell nyckelfil.") from None
    if local:
        username, password = local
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
    from bisect import bisect_left
    from datetime import timedelta, timezone
    from .meter import COUNTER_CONTEXT, counter_hours
    from .core import hour_key
    base_url, database = influx_connection(base_url, database)
    client=influx_client(base_url,database,username,password)
    try:
        a,b=hour_key(datetime.fromisoformat(start)),hour_key(datetime.fromisoformat(end))
        if not a<b<=datetime.now(timezone.utc) or b-a>timedelta(days=7):
            raise ValueError("Select a completed interval of at most 7 days")
        if entity not in ("total_import","sensor.total_import"):
            raise ValueError("Only cumulative total_import in Wh is supported")
        samples=client.samples(measurement,entity,a-COUNTER_CONTEXT,b+COUNTER_CONTEXT)
        rows,gaps=counter_hours(samples,a,b,source=f"influx:{database}:{measurement}:{entity}",
                                change_only=change_only_counter())
        s=store()
        try: s.put(rows)
        finally: s.close()
        ordered = sorted(samples)
        timestamps = [time for time, _ in ordered]

        def reading(index):
            if 0 <= index < len(ordered):
                time, value = ordered[index]
                return {"time": time.isoformat(), "wh": value}
            return None

        details = []
        for hour, reason in gaps.items():
            first = bisect_left(timestamps, hour)
            last = bisect_left(timestamps, hour + timedelta(hours=1))
            details.append({"hour": hour.isoformat(), "reason": reason, "samples": last - first,
                            "before": reading(first - 1), "after": reading(last)})
        return {"samples":len(samples),"imported_hours":len(rows),"missing_hours":len(gaps),
                "known_kwh":sum(r.kwh for r in rows),"gaps":details}
    except ValueError as e:
        raise HTTPException(400,str(e))
    except Exception:
        raise HTTPException(502,"Historical import failed")


@app.post("/jobs/configure")
def configure_job(base_url:str=Form(...),database:str=Form(...),username:str=Form(""),password:str=Form("")):
    base_url, database = influx_connection(base_url, database)
    client=influx_client(base_url,database,username,password)
    try:
        saved = jobs.load()
        base_url = base_url.rstrip("/")
        if jobs.local_credentials(base_url):
            username = password = ""
        elif not username and not password and saved.get("base_url", "").rstrip("/") == base_url and saved.get("database") == database:
            username, password = saved["username"], saved["password"]
        jobs.configure(client,base_url,database,username,password)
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


@app.post("/jobs/repair")
def job_repair(month: str = Form(""), scope: str = Form("month"), replace: bool = Form(False)):
    try:
        if scope not in ("month", "history") or (scope == "month" and not month):
            raise ValueError("Välj en månad eller hela historiken.")
        jobs.queue_repair(month if scope == "month" else None, replace)
    except ValueError as error:
        raise HTTPException(400, str(error))
    return jobs.status()

@app.get("/coverage/months")
def monthly_coverage():
    # SQLite observations are authoritative even without an Influx import job.
    db=store()
    try:
        first,last=db.db.execute("SELECT MIN(start), MAX(start) FROM hours").fetchone()
    finally:
        db.close()
    state=jobs.status()
    starts=[datetime.fromisoformat(first)] if first else []
    ends=[datetime.fromisoformat(last)+timedelta(hours=1)] if last else []
    if state.get("start") and state.get("cursor"):
        starts.append(datetime.fromisoformat(state["start"]))
        ends.append(datetime.fromisoformat(state["cursor"]))
    if not starts or max(ends)<=min(starts):
        return []
    a=min(starts).astimezone(LOCAL).replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    # Include missing trailing hours of historical months and completed current hours.
    end=(datetime.now(timezone.utc)-timedelta(minutes=10)).replace(minute=0,second=0,microsecond=0)
    last_month=max(ends)-timedelta(microseconds=1)
    local_last=last_month.astimezone(LOCAL)
    next_month=local_last.replace(day=1,hour=0,minute=0,second=0,microsecond=0,
                                 year=local_last.year+(local_last.month==12),month=local_last.month%12+1)
    end=min(end,next_month.astimezone(timezone.utc))
    result=[]
    while a.astimezone(timezone.utc)<end:
        b=a.replace(year=a.year+(a.month==12),month=a.month%12+1)
        row=coverage(a.isoformat(),min(b.astimezone(timezone.utc),end).isoformat())
        result.append({"month":a.strftime("%Y-%m"),"available":row["available_hours"],"expected":row["expected_hours"],"known_kwh":row["known_kwh"],"conflicting_hours":len(row["conflicts"])})
        a=b
    return result


@app.get("/coverage/days")
def coverage_days(month: str):
    try:
        start = datetime.strptime(month, "%Y-%m").replace(tzinfo=LOCAL)
        end = start.replace(year=start.year + (start.month == 12), month=start.month % 12 + 1)
    except ValueError:
        raise HTTPException(400, "Välj en giltig månad.")
    cutoff = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    end = min(end.astimezone(timezone.utc), cutoff)
    if end <= start.astimezone(timezone.utc):
        return []
    result = coverage(start.isoformat(), end.isoformat())
    missing = set(result["missing_hours"])
    conflicts = set(result["conflicts"])
    days = {}
    for hour in expected_hours(start, end):
        local = hour.astimezone(LOCAL)
        day = days.setdefault(local.date().isoformat(), [])
        status = "missing" if hour in missing else "conflict" if hour in conflicts else "available"
        day.append({"hour": local.isoformat(), "status": status})
    return [{"date": date, "hours": hours} for date, hours in days.items()]


@app.get("/tariffs/month")
def tariff_month(month: str, level: int, compare: bool = False):
    try:
        start, end = month_bounds(month)
    except ValueError:
        raise HTTPException(400, "Välj en månad från september 2021 till december 2026.")
    if level not in FIXED_SEK:
        raise HTTPException(400, "Välj en effektnivå i prislistan.")
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=10)).replace(minute=0, second=0, microsecond=0)
    database = store()
    try:
        observations = database.read(start, end)
    finally:
        database.close()
    result = monthly_cost(month, level, observations, cutoff=cutoff)
    if compare:
        try:
            pilot = pilot_cost(GridAPI(pilot_price_environment(month) or "production"), month, level,
                               observations, cutoff=cutoff)
        except (OSError, ValueError, KeyError, TypeError):
            pilot = {"message": "Timpriserna kunde inte hämtas eller verifieras."}
        result["pilot"] = pilot
        if result["period_total_sek"] is not None and pilot.get("period_total_sek") is not None:
            result["pilot_difference_sek"] = round(pilot["period_total_sek"] - result["period_total_sek"], 2)
    return result


@app.get("/assets/plotly.js")
def plotly_asset():
    from plotly.offline import get_plotlyjs
    from fastapi.responses import Response
    return Response(get_plotlyjs(), media_type="application/javascript", headers={"Cache-Control":"public, max-age=86400"})

@app.get("/assets/charts.js")
def chart_asset():
    from fastapi.responses import FileResponse
    return FileResponse(Path(__file__).with_name("charts.js"), media_type="application/javascript", headers={"Cache-Control":"no-cache, must-revalidate"})


@app.get("/history/export")
def history_export():
    from fastapi.responses import Response
    from .history_transfer import export_history
    db=store()
    try:
        data=export_history(db)
    except ValueError as e:
        raise HTTPException(400,str(e)) from None
    finally:
        db.close()
    return Response(data,media_type="application/json",headers={"Content-Disposition":"attachment; filename=tariffkollen-historik.json","Cache-Control":"no-store"})

@app.post("/history/import")
async def history_import(file:UploadFile=File(...)):
    from .history_transfer import import_history, MAX_BYTES
    from starlette.concurrency import run_in_threadpool
    data=await file.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise HTTPException(413,"Historikfilen är för stor.")
    def load():
        db=store()
        try: return import_history(db,data)
        finally: db.close()
    try:
        return await run_in_threadpool(load)
    except (ValueError,TypeError,OverflowError,RecursionError):
        raise HTTPException(400,"Ogiltig historikfil eller motstridiga dubbletter.") from None


@app.get("/tariffs/analysis")
def tariff_analysis(start: str, end: str, level: int, resolution: str="day", cumulative: bool=False, allocation: str="variable"):
    from .analysis import interval_rows, aggregate, peak_days
    from .gothenburg import NORMAL_TIME
    try:
        a=datetime.strptime(start,"%Y-%m-%d").replace(tzinfo=LOCAL).astimezone(timezone.utc)
        b=datetime.strptime(end,"%Y-%m-%d").replace(tzinfo=LOCAL).astimezone(timezone.utc)
        if not a<b or b-a>timedelta(days=367) or level not in (6,10,14) or resolution not in ("hour","day","week","month") or allocation not in ("variable","accrual","allocated"):
            raise ValueError()
        if resolution=="hour" and b-a>timedelta(days=32):
            raise ValueError()
        month=a.astimezone(NORMAL_TIME).strftime("%Y-%m")
        month_bounds(month)
        month_bounds((b-timedelta(hours=1)).astimezone(NORMAL_TIME).strftime("%Y-%m"))
    except ValueError:
        raise HTTPException(400,"Välj giltiga datum, högst ett år (32 dagar för timmar), och 6, 10 eller 14 kW.")
    cutoff=(datetime.now(timezone.utc)-timedelta(minutes=10)).replace(minute=0,second=0,microsecond=0)
    records=[]
    actual=[]
    peaks=[]
    warnings=[]
    db=store()
    try:
        while True:
            first,last=month_bounds(month)
            if first>=min(b,cutoff): break
            observations=db.read(first,last)
            try:
                pilot=pilot_cost(GridAPI(pilot_price_environment(month) or "production"),month,level,observations,cutoff=min(b,cutoff),include_hourly=True)
                if "hourly_prices" not in pilot: warnings.append(month)
            except (OSError,ValueError,KeyError,TypeError):
                pilot=None
                warnings.append(month)
            records.extend((h,row) for h,row in interval_rows(month,level,observations,pilot,min(b,cutoff),allocation=allocation) if a<=h<b)
            actual.extend((h,row) for h,row in interval_rows(month,level,observations,pilot,min(b,cutoff)) if a<=h<b)
            peaks.append(peak_days(month,observations,min(last,cutoff)))
            if last>=min(b,cutoff): break
            month=last.strftime("%Y-%m")
    finally:
        db.close()
    return {"rows":aggregate(records,resolution,False),"cumulative_rows":aggregate(actual,resolution,True),"peaks":peaks,"allocation":allocation,"price_unavailable_months":warnings,
            "cutoff":cutoff.isoformat()}


@app.get("/tariffs/overview")
def tariff_overview(level: int=14, resolution: str="day"):
    from .analysis import interval_rows, aggregate, peak_days, overview_axis
    from .gothenburg import NORMAL_TIME
    from .core import hour_key
    now=datetime.now(timezone.utc)
    month=now.astimezone(NORMAL_TIME).strftime("%Y-%m")
    if level not in (6,10,14) or resolution not in ("hour","day","week"):
        raise HTTPException(400,"Välj 6, 10 eller 14 kW och giltigt intervall.")
    try:
        start,end=month_bounds(month)
    except ValueError:
        raise HTTPException(400,"Prislistan omfattar inte aktuell månad.")
    cutoff=max(start,min(end,(now-timedelta(minutes=10)).replace(minute=0,second=0,microsecond=0)))
    db=store()
    try: observations=db.read(start,cutoff)
    finally: db.close()
    fixed=monthly_cost(month,level,observations,cutoff=cutoff)
    pilot=None
    current_price=None
    current_price_basis=None
    try:
        api=GridAPI(pilot_price_environment(month) or "production")
        pilot=pilot_cost(api,month,level,observations,cutoff=cutoff,include_hourly=True)
        hour=now.replace(minute=0,second=0,microsecond=0)
        payload=api.prices(f"GN{level}KWST",hour,hour+timedelta(hours=1))
        if payload["currency"]=="SEK" and payload["unit"]=="kW":
            from math import isfinite
            for entry in payload["actual"]:
                if hour_key(datetime.fromisoformat(entry["start"]))==hour and hour_key(datetime.fromisoformat(entry["end"]))==hour+timedelta(hours=1):
                    price=entry["priceIncVat"]
                    if type(price) in (float,int) and isfinite(price):
                        current_price=price
                        current_price_basis="published_prelaunch" if month<"2026-12" else "pilot"
    except (OSError,ValueError,KeyError,TypeError):
        pass
    fixed["pilot"]={k:v for k,v in pilot.items() if k not in ("hourly_prices","transfer_rate","fixed_unrounded")} if pilot else None
    records=list(interval_rows(month,level,observations,pilot,cutoff,allocation='overview'))
    peaks=peak_days(month,observations,cutoff)
    return {"month":month,"cutoff":cutoff.isoformat(),"updated":now.isoformat(),
            "summary":fixed,"rows":aggregate(records,resolution,False),
            "cumulative_rows":aggregate(records,resolution,True),"axis":overview_axis(month,resolution),
            "peaks":peaks,"current_price_sek_per_kw":current_price,"current_price_basis":current_price_basis,
            "current_price_hour":now.replace(minute=0,second=0,microsecond=0).isoformat(),
            "pilot_transfer_rate":pilot.get("transfer_rate") if pilot else None}


@app.get("/sources/compare")
def source_comparison(start: str, end: str):
    from .core import hour_key
    try:
        a=hour_key(datetime.fromisoformat(start))
        b=hour_key(datetime.fromisoformat(end))
        if not a<b or b-a>timedelta(days=32): raise ValueError()
    except (ValueError,TypeError):
        raise HTTPException(400,"Välj ett intervall på högst 32 dagar med tidszon.")
    db=store()
    try: observations=db.read(a,b)
    finally: db.close()
    selected, unresolved, resolved=resolve_hours(observations)
    unresolved=set(unresolved)
    resolved=set(resolved)
    groups={}
    for row in observations: groups.setdefault(row.start,[]).append(row)
    result=[]
    for h in expected_hours(a,b):
        values=groups.get(h,[])
        winner=selected.get(h)
        result.append({"hour":h.astimezone(LOCAL).isoformat(),
                       "status":"unresolved" if h in unresolved else "resolved" if h in resolved else "available" if winner else "missing",
                       "selected_source":winner.source if winner else None,
                       "selected_kwh":winner.kwh if winner else None,
                       "observations":[{"source":r.source,"kwh":r.kwh,"difference_kwh":r.kwh-winner.kwh} for r in values]})
    return {"rows":result,"resolved":len(resolved),"unresolved":len(unresolved)}


@app.get("/sync/status")
def sync_status():
    state=jobs.load()
    now=datetime.now(timezone.utc)
    target=(now-timedelta(minutes=10)).replace(minute=0,second=0,microsecond=0)
    db=store()
    try: latest=db.db.execute("SELECT MAX(start) FROM hours WHERE start < ?",(target.isoformat(),)).fetchone()[0]
    finally: db.close()
    end=datetime.fromisoformat(latest)+timedelta(hours=1) if latest else None
    return {"configured":bool(state),"enabled":bool(state.get("enabled")),
            "state":state.get("state","unconfigured"),"cursor":state.get("cursor"),
            "latest_hour":latest,"target":target.isoformat(),
            "lag_hours":max(0,(target-end).total_seconds()/3600) if end else None}

@app.get("/live/power")
def live_power():
    from math import isfinite
    state=jobs.load()
    if not state:
        return {"status":"unconfigured"}
    now=datetime.now(timezone.utc)
    try:
        client=jobs.job_client(state)
        samples=client.samples("W","aktuellt_natutbyte",now-timedelta(minutes=10),now)
        if not samples: return {"status":"no_recent_sample"}
        stamp,value=max(samples,key=lambda row:row[0])
        age=(now-stamp).total_seconds()
        if not isfinite(value) or age<0: return {"status":"invalid"}
        return {"status":"ok" if age<=60 else "stale","net_kw":value/1000,
                "sample_time":stamp.isoformat(),"age_seconds":round(age),
                "sign_verified":False}
    except Exception:
        return {"status":"connection_error"}


@app.get("/live/hour")
def live_hour():
    from .analysis import peak_days, peak_headroom
    from .gothenburg import NORMAL_TIME
    from .meter import partial_hour, COUNTER_CONTEXT
    from .gothenburg import high_price
    now=datetime.now(timezone.utc)
    start=now.replace(minute=0,second=0,microsecond=0)
    state=jobs.load()
    if not state: return {"status":"unconfigured"}
    try:
        change_only=change_only_counter()
        context=COUNTER_CONTEXT if change_only else timedelta(minutes=10)
        samples=jobs.job_client(state).samples("Wh","total_import",start-context,now)
        result=partial_hour(samples,start,now,change_only=change_only)
        result["high_price"]=high_price(start)
        if result["status"]=="ok":
            result["fixed_transfer_sek"]=result["energy_kwh"]*.065
            month=start.astimezone(NORMAL_TIME).strftime("%Y-%m")
            try:
                first,_=month_bounds(month)
                db=store()
                try: observations=db.read(first,start)
                finally: db.close()
                report=peak_days(month,observations,start)
                result["headroom"]=peak_headroom(report,start,result["energy_kwh"],result["elapsed_minutes"])
            except (ValueError, KeyError):
                result["headroom"]={"status":"unavailable"}
        return result
    except Exception:
        return {"status":"connection_error"}


@app.get("/tariffs/forward")
def tariff_forward(level: int=14):
    from .forward import forward_prices
    if level not in (6,10,14):
        raise HTTPException(400,"Ogiltig effektnivå.")
    start=datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0)
    from .gothenburg import NORMAL_TIME
    local=start.astimezone(NORMAL_TIME)
    end=(local.replace(hour=0)+timedelta(days=7)).astimezone(timezone.utc)
    try:
        payload=GridAPI("production").prices(f"GN{level}KWST",start,end,forward=True)
        rows=forward_prices(payload,start,end)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError):
        raise HTTPException(503,"Kommande priser kunde inte hämtas eller valideras.")
    return {"rows":rows,"level":level,"start":start.isoformat(),"end":end.isoformat(),
            "created":payload.get("created") if isinstance(payload.get("created"),str) else None,
            "fetched":datetime.now(timezone.utc).isoformat()}
