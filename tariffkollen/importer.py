"""Explicit CSV/XLSX column mapping, with strict timestamp validation."""
import csv
from datetime import datetime
from pathlib import Path
from .core import Hour

def read_hours(path, timestamp_column, value_column, unit="kWh", source=None, delimiter=";"):
    if unit not in ("Wh","kWh","W","kW"):
        raise ValueError("Unsupported unit")
    factor = .001 if unit in ("Wh","W") else 1
    path = Path(path)
    source = source or "file:" + path.name
    def parse(records):
        seen = set()
        for record in records:
            t = record[timestamp_column]
            if not isinstance(t, datetime):
                t = datetime.fromisoformat(str(t))
            value = float(str(record[value_column]).replace(",", "."))
            h = Hour(t, value * factor, source)
            if h.start in seen:
                raise ValueError(f"Duplicate hour: {h.start}")
            seen.add(h.start)
            yield h
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(parse(csv.DictReader(f, delimiter=delimiter)))
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        w = load_workbook(path, read_only=True, data_only=True)
        try:
            rows = w.active.values
            header = next(rows)
            return list(parse(dict(zip(header,r)) for r in rows))
        finally:
            w.close()
    raise ValueError("Expected CSV or XLSX")
