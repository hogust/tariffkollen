"""Persistent background import, one bounded interval at a time."""
import os, json, threading, time
from pathlib import Path
from datetime import datetime, timedelta, timezone
from .influx import Influx
from .meter import counter_hours
from .store import Store

lock=threading.RLock()
stop=threading.Event()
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
def run():
    while not stop.is_set():
        try:
            s=load()
            if not s.get("enabled"):
                stop.wait(2)
                continue
            a=datetime.fromisoformat(s["cursor"])
            target=(datetime.now(timezone.utc)-timedelta(minutes=10)).replace(minute=0,second=0,microsecond=0)
            b=min(a+timedelta(days=7),target)
            if b<=a:
                with lock:
                    current=load()
                    if current.get("enabled"):
                        current.update(state="waiting",target=target.isoformat())
                        save(current)
                stop.wait(60)
                continue
            client=Influx(s["base_url"],s["database"],s["username"] or None,s["password"])
            samples=client.samples("Wh","total_import",a-timedelta(minutes=10),b+timedelta(minutes=10))
            rows,gaps=counter_hours(samples,a,b,source=f'influx:{s["database"]}:Wh:total_import')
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
    if worker is not None:
        worker.join(timeout=65)
        if not worker.is_alive():
            worker=None
