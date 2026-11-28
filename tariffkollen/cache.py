"""Persist raw API responses with source and retrieval timestamp."""
import sqlite3,json
from datetime import datetime,timezone

class ApiCache:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS api_cache (key TEXT PRIMARY KEY, fetched TEXT NOT NULL, payload TEXT NOT NULL)")
    def put(self,key,payload):
        with self.db:
            self.db.execute("INSERT INTO api_cache VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET fetched=excluded.fetched,payload=excluded.payload",(key,datetime.now(timezone.utc).isoformat(),json.dumps(payload)))
    def get(self,key):
        row=self.db.execute("SELECT fetched,payload FROM api_cache WHERE key=?",(key,)).fetchone()
        return None if row is None else (datetime.fromisoformat(row[0]),json.loads(row[1]))
    def close(self):
        self.db.close()
