"""Persistent background import, one bounded interval at a time."""
import os, json, threading
from collections import Counter
from pathlib import Path
from datetime import datetime, timedelta, timezone
from .influx import Influx
from .influx_settings import change_only_counter, configured_credentials, configured_database
from .meter import COUNTER_CONTEXT, counter_hours
from .store import Store
from .core import LOCAL, expected_hours

lock=threading.RLock()
stop=threading.Event()
wake=threading.Event()
worker=None
def path():
    return Path(os.environ.get("TARIFFKOLLEN_DB","data/tariffkollen.sqlite")).with_name("influx-job.json")
def load():
    with lock:
        return json.loads(path().read_text()) if path().exists() else {}
def save(state):
    with lock:
        p=path()
        p.parent.mkdir(parents=True,exist_ok=True)
        tmp=p.with_suffix(".tmp")
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,"w") as f: json.dump(state,f)
        os.replace(tmp,p)
def status():
    s=load()
    return {k:v for k,v in s.items() if k!="password"}


def local_credentials(server):
    return configured_credentials(server, lambda: load().get("base_url"))


def job_client(state):
    database = configured_database()
    if database and database != state["database"]:
        raise ValueError("Influx database changed. Reconfigure the saved import.")
    username, password = local_credentials(state["base_url"]) or (state["username"], state["password"])
    return Influx(state["base_url"], state["database"], username or None, password)
def configure(client,base_url,database,username,password):
    with lock:
        old=load()
        if old.get("enabled"):
            raise ValueError("Pause existing import first")
        bounds=client.bounds("Wh","total_import")
        first=datetime.fromisoformat(bounds["first"][0]["time"].replace("Z","+00:00"))
        start=first.replace(minute=0,second=0,microsecond=0)
        if start<first: start+=timedelta(hours=1)
        same=all(old.get(k)==v for k,v in {"base_url":base_url,"database":database,"start":start.isoformat()}.items())
        s={"base_url":base_url,"database":database,"username":username,"password":password,"start":start.isoformat(),"cursor":old.get("cursor",start.isoformat()) if same else start.isoformat(),"imported":old.get("imported",0) if same else 0,"missing":old.get("missing",0) if same else 0,"enabled":True,"state":"queued"}
        save(s)
def enable(value):
    with lock:
        s=load()
        if not s: raise ValueError("Configure connection first")
        s.update(enabled=value,state="queued" if value else "paused")
        save(s)
    wake.set()


def queue_repair(month=None, replace=False):
    if month:
        start = datetime.strptime(month, "%Y-%m").replace(tzinfo=LOCAL)
        if start.strftime("%Y-%m") != month:
            raise ValueError("Välj en giltig månad.")
        end = start.replace(year=start.year + (start.month == 12), month=start.month % 12 + 1)
    with lock:
        state = load()
        if not state.get("enabled"):
            raise ValueError("Aktivera automatisk import först.")
        if state.get("repair", {}).get("state") in ("queued", "running"):
            raise ValueError("En omläsning pågår redan.")
        first = datetime.fromisoformat(state["start"])
        cursor = datetime.fromisoformat(state["cursor"])
        start = max(start.astimezone(timezone.utc), first) if month else first
        end = min(end.astimezone(timezone.utc), cursor) if month else cursor
        if end <= start:
            raise ValueError("Månaden innehåller inga tidigare behandlade timmar.")
        state["repair"] = {"month": month, "scope": "month" if month else "history",
                           "replace": replace, "cursor": start.isoformat(), "end": end.isoformat(),
                           "state": "queued", "recovered": 0, "recalculated": 0}
        save(state)
    wake.set()


def repair_chunk(snapshot):
    repair = snapshot["repair"]
    start = datetime.fromisoformat(repair["cursor"])
    end = min(start + timedelta(days=7), datetime.fromisoformat(repair["end"]))
    source = f'influx:{snapshot["database"]}:Wh:total_import'
    try:
        client = job_client(snapshot)
        samples = client.samples("Wh", "total_import", start-COUNTER_CONTEXT, end+COUNTER_CONTEXT)
        rows, gaps = counter_hours(samples, start, end, source=source, change_only=change_only_counter())
        with lock:
            current = load()
            if stop.is_set() or not current.get("enabled") or current.get("repair") != repair:
                return
            db = Store(os.environ.get("TARIFFKOLLEN_DB", "data/tariffkollen.sqlite"))
            try:
                recovered = db.fill_missing(rows)
                if repair.get("replace"):
                    db.put(rows)
                    db.remove_observations(
                        [hour for hour, reason in gaps.items() if reason == "hour_above_20_kw"], source
                    )
                covered = {row.start for row in db.read(start, end)}
            finally:
                db.close()
            reasons = Counter(repair.get("unresolved_reasons", {}))
            reasons.update(reason for hour, reason in gaps.items() if hour not in covered)
            current["repair"].update(cursor=end.isoformat(), recovered=repair["recovered"] + recovered,
                                     recalculated=repair.get("recalculated", 0) + len(rows),
                                     unresolved_reasons=dict(reasons),
                                     state="done" if end.isoformat() == repair["end"] else "running")
            save(current)
    except Exception:
        with lock:
            current = load()
            if current.get("repair") == repair:
                current["repair"]["state"] = "failed"
                save(current)


def retry_recent_gaps(snapshot,target):
    """Retry missing completed hours once later counter evidence is available.
    Never overwrite existing observations; bound the lookback and query size.
    """
    end=min(datetime.fromisoformat(snapshot["cursor"]),target)
    start=max(datetime.fromisoformat(snapshot["start"]),end-timedelta(days=3))
    if end<=start: return 0
    db=Store(os.environ.get("TARIFFKOLLEN_DB","data/tariffkollen.sqlite"))
    try:
        covered={row.start for row in db.read(start,end)}
    finally: db.close()
    missing=set(expected_hours(start,end))-covered
    if not missing: return 0
    a,b=min(missing),max(missing)+timedelta(hours=1)
    client=job_client(snapshot)
    samples=client.samples("Wh","total_import",a-COUNTER_CONTEXT,b+COUNTER_CONTEXT)
    rows,_=counter_hours(samples,a,b,source=f'influx:{snapshot["database"]}:Wh:total_import',change_only=change_only_counter())
    with lock:
        current=load()
        if stop.is_set() or not current.get("enabled") or any(current.get(k)!=snapshot.get(k) for k in ("cursor","database","base_url","password")):
            return 0
        db=Store(os.environ.get("TARIFFKOLLEN_DB","data/tariffkollen.sqlite"))
        try: count=db.fill_missing([row for row in rows if row.start in missing])
        finally: db.close()
        current["recent_recovered"]=current.get("recent_recovered",0)+count
        current["last_gap_retry"]=datetime.now(timezone.utc).isoformat()
        save(current)
    return count

def run():
    from time import monotonic
    next_gap_retry=0
    while not stop.is_set():
        wake.clear()
        try:
            s=load()
            if not s.get("enabled"):
                stop.wait(2)
                continue
            a=datetime.fromisoformat(s["cursor"])
            target=(datetime.now(timezone.utc)-timedelta(minutes=10)).replace(minute=0,second=0,microsecond=0)
            b=min(a+timedelta(days=7),target)
            if b<=a:
                if s.get("repair", {}).get("state") in ("queued", "running"):
                    repair_chunk(s)
                    continue
                if monotonic()>=next_gap_retry:
                    next_gap_retry=monotonic()+900
                    retry_recent_gaps(s,target)
                with lock:
                    current=load()
                    if current.get("enabled"):
                        current.update(state="waiting",target=target.isoformat())
                        save(current)
                wake.wait(60)
                continue
            client=job_client(s)
            samples=client.samples("Wh","total_import",a-COUNTER_CONTEXT,b+COUNTER_CONTEXT)
            rows,gaps=counter_hours(samples,a,b,source=f'influx:{s["database"]}:Wh:total_import',
                                   change_only=change_only_counter())
            with lock:
                current=load()
                if not current.get("enabled") or current.get("cursor")!=s["cursor"] or current.get("password")!=s["password"]: continue
                db=Store(os.environ.get("TARIFFKOLLEN_DB","data/tariffkollen.sqlite"))
                try: db.put(rows)
                finally: db.close()
                current.update(cursor=b.isoformat(),target=target.isoformat(),imported=s["imported"]+len(rows),missing=s["missing"]+len(gaps),state="importing")
                save(current)
        except Exception:
            with lock:
                current=load()
                if current.get("enabled"):
                    current["state"]="retry"
                    save(current)
            stop.wait(60)
def start_worker():
    global worker
    if worker is not None and worker.is_alive():
        return
    stop.clear()
    worker=threading.Thread(target=run,daemon=True)
    worker.start()
def stop_worker():
    global worker
    stop.set()
    wake.set()
    if worker is not None:
        worker.join(timeout=65)
        if not worker.is_alive():
            worker=None
