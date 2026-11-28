"""Portable hourly history; no settings, credentials or job state."""
import json
from datetime import datetime
from .core import Hour

MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 250000

def export_history(store):
    rows = store.db.execute("SELECT start,source,kwh FROM hours ORDER BY start,source").fetchall()
    if len(rows) > MAX_ROWS:
        raise ValueError("För många observationer för en export.")
    return json.dumps({"format":"tariffkollen-hours-v1","rows":[list(row) for row in rows]},
                      ensure_ascii=False, allow_nan=False, separators=(",",":")).encode("utf-8")

def import_history(store, data):
    if len(data) > MAX_BYTES:
        raise ValueError("Historikfilen är för stor.")
    payload = json.loads(data)
    if not isinstance(payload,dict) or payload.get("format") != "tariffkollen-hours-v1" or set(payload) != {"format","rows"}:
        raise ValueError("Okänt historikformat.")
    raw = payload["rows"]
    if not isinstance(raw,list) or len(raw)>MAX_ROWS:
        raise ValueError("Ogiltigt antal observationer.")
    rows = {}
    for entry in raw:
        if not isinstance(entry,list) or len(entry)!=3:
            raise ValueError("Ogiltig observation.")
        t,source,kwh = entry
        if not isinstance(t,str) or not isinstance(source,str) or not source or len(source)>1024 or type(kwh) not in (int,float):
            raise ValueError("Ogiltig observation.")
        hour=Hour(datetime.fromisoformat(t),kwh,source)
        key=(hour.start.isoformat(),source)
        if key in rows and rows[key]!=hour.kwh:
            raise ValueError("Historikfilen innehåller motstridiga dubbletter.")
        rows[key]=hour.kwh
    inserted=identical=conflicts=0
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        for (t,source),kwh in rows.items():
            existing=store.db.execute("SELECT kwh FROM hours WHERE start=? AND source=?",(t,source)).fetchone()
            if existing is None:
                store.db.execute("INSERT INTO hours(start,source,kwh) VALUES (?,?,?)",(t,source,kwh))
                inserted+=1
            elif abs(existing[0]-kwh)<=1e-6:
                identical+=1
            else:
                conflicts+=1
        # Different sources for the same hour remain separate, as in ordinary imports.
        hours={t for t,_ in rows}
        source_conflicts=sum(1 for t in hours if store.db.execute("SELECT MAX(kwh)-MIN(kwh) FROM hours WHERE start=?",(t,)).fetchone()[0]>1e-6)
    return {"imported_observations":inserted,"identical_observations":identical,
            "skipped_conflicts":conflicts,"cross_source_conflict_hours":source_conflicts,
            "unique_hours":len(hours),"first_hour":min(hours,default=None),"last_hour":max(hours,default=None)}
