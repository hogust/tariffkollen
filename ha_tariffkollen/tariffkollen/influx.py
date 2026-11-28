"""Read-only InfluxDB 1.x adapter."""
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from base64 import b64encode
from datetime import datetime, timezone

def identifier(value):
    return '"' + value.replace('\\','\\\\').replace('"','\\"') + '"'

def literal(value):
    return "'" + value.replace('\\','\\\\').replace("'","\\'") + "'"

class Influx:
    def __init__(self, base_url, database, username=None, password=None):
        self.base = base_url.rstrip("/")
        self.database = database
        self.auth = None if username is None else "Basic " + b64encode(f"{username}:{password or ''}".encode()).decode()

    def _query(self, query):
        req = Request(self.base + "/query?" + urlencode({"db":self.database,"q":query}))
        if self.auth:
            req.add_header("Authorization",self.auth)
        with urlopen(req, timeout=60) as response:
            payload = json.load(response)
        if payload.get("error"):
            raise RuntimeError(payload["error"])
        rows = []
        for result in payload.get("results",[]):
            if result.get("error"):
                raise RuntimeError(result["error"])
            for series in result.get("series",[]):
                rows.extend(dict(zip(series["columns"],v)) for v in series.get("values",[]))
        return rows

    def measurements(self):
        return self._query("SHOW MEASUREMENTS")

    def bounds(self, measurement, entity, field="value"):
        condition = f" FROM {identifier(measurement)} WHERE entity_id = {literal(entity)}"
        return {key:self._query(f"SELECT {fn}({identifier(field)})"+condition) for key,fn in [("first","FIRST"),("last","LAST")]}

    def samples(self, measurement, entity, start, end, field="value"):
        if start.utcoffset() is None or end.utcoffset() is None or end <= start:
            raise ValueError("Invalid interval")
        a,b = [literal(t.astimezone(timezone.utc).isoformat()) for t in (start,end)]
        query = f"SELECT {identifier(field)} FROM {identifier(measurement)} WHERE entity_id = {literal(entity)} AND time >= {a} AND time <= {b} ORDER BY time ASC"
        return [(datetime.fromisoformat(r["time"].replace("Z","+00:00")),float(r[field])) for r in self._query(query) if r.get(field) is not None]
