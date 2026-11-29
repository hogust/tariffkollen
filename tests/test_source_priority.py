from datetime import datetime
from tariffkollen.core import Hour, expected_hours, resolve_hours
from tariffkollen.gothenburg import month_bounds, monthly_cost

def test_grid_resolves_lower_priority_deviation():
    h=datetime.fromisoformat("2025-01-02T08:00:00+01:00")
    selected,unresolved,resolved=resolve_hours([Hour(h,3,"influx"),Hour(h,4,"file:old.csv"),Hour(h,5,"grid:verified.csv")])
    assert next(iter(selected.values())).kwh==5
    assert not unresolved
    assert len(resolved)==1

def test_grid_disagreement_remains_unresolved():
    h=datetime.fromisoformat("2025-01-02T08:00:00+01:00")
    _,unresolved,resolved=resolve_hours([Hour(h,3,"grid:a.csv"),Hour(h,4,"grid:b.csv")])
    assert len(unresolved)==1
    assert not resolved

def test_grid_resolved_conflict_does_not_block_month_total():
    start,end=month_bounds("2025-01")
    hours=list(expected_hours(start,end))
    rows=[Hour(h,1,"influx") for h in hours]
    rows.append(Hour(hours[0],2,"grid:verified.csv"))
    result=monthly_cost("2025-01",6,rows)
    assert result["total_sek"] is not None
    assert result["conflicting_hours"]==0
    assert result["resolved_conflict_hours"]==1
    assert result["known_energy_kwh"]==len(hours)+1
