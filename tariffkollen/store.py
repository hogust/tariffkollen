"""Persist alternative hourly observations without overwriting other sources."""
import sqlite3
from .core import Hour, hour_key
from datetime import datetime

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS hours (
            start TEXT NOT NULL, source TEXT NOT NULL, kwh REAL NOT NULL,
            PRIMARY KEY(start, source))""")
    def put(self, rows):
        with self.db:
            self.db.executemany("INSERT INTO hours VALUES (?,?,?) ON CONFLICT(start,source) DO UPDATE SET kwh=excluded.kwh",
                [(r.start.isoformat(),r.source,r.kwh) for r in rows])
    def fill_missing(self, rows):
        with self.db:
            result = self.db.executemany(
                "INSERT INTO hours SELECT ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM hours WHERE start = ?)",
                [(row.start.isoformat(), row.source, row.kwh, row.start.isoformat()) for row in rows],
            )
        return result.rowcount
    def read(self, start, end):
        return [Hour(datetime.fromisoformat(t),k,s) for t,s,k in self.db.execute(
            "SELECT start,source,kwh FROM hours WHERE start>=? AND start<? ORDER BY start,source",
            (hour_key(start).isoformat(),hour_key(end).isoformat()))]
    def remove_observations(self, hours, source):
        with self.db:
            self.db.executemany("DELETE FROM hours WHERE start = ? AND source = ?",
                                [(hour_key(hour).isoformat(), source) for hour in hours])
    def close(self):
        self.db.close()
