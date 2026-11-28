import json
import pytest
from datetime import datetime
from tariffkollen.core import Hour
from tariffkollen.store import Store
from tariffkollen.history_transfer import export_history, import_history

def test_transfer_roundtrip_and_conflicts(tmp_path):
    a=Store(tmp_path/"a.sqlite")
    b=Store(tmp_path/"b.sqlite")
    t=datetime.fromisoformat("2026-10-25T02:00:00+02:00")
    u=datetime.fromisoformat("2026-10-25T02:00:00+01:00")
    a.put([Hour(t,1,"influx"),Hour(t,2,"file:grid.csv"),Hour(u,3,"influx")])
    data=export_history(a)
    assert set(json.loads(data))=={"format","rows"}
    result=import_history(b,data)
    assert result["imported_observations"]==3
    assert result["unique_hours"]==2
    assert result["cross_source_conflict_hours"]==1
    assert export_history(b)==data
    assert import_history(b,data)["identical_observations"]==3
    b.put([Hour(t,9,"influx")])
    assert import_history(b,data)["skipped_conflicts"]==1
    assert b.db.execute("SELECT kwh FROM hours WHERE source='influx' ORDER BY start").fetchone()[0]==9
    a.close();b.close()

def test_invalid_input_is_atomic(tmp_path):
    db=Store(tmp_path/"a.sqlite")
    payload={"format":"tariffkollen-hours-v1","rows":[["2026-01-01T00:00:00+00:00","influx",1],["2026-01-01T01:00:00","influx",2]]}
    with pytest.raises(ValueError): import_history(db,json.dumps(payload).encode())
    assert json.loads(export_history(db))["rows"]==[]
    db.close()
