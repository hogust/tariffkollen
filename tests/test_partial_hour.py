from datetime import datetime, timedelta, timezone
from tariffkollen.meter import partial_hour

def test_measured_partial_hour():
    start=datetime(2026,12,2,12,tzinfo=timezone.utc)
    samples=[(start+timedelta(minutes=i),10000+i*50) for i in range(31)]
    r=partial_hour(samples,start,start+timedelta(minutes=30))
    assert r["status"]=="ok"
    assert r["energy_kwh"]==1.5
    assert r["elapsed_average_kw"]==3
    assert r["hour_average_floor_kw"]==1.5

def test_interpolated_boundary():
    start=datetime(2026,12,2,12,tzinfo=timezone.utc)
    samples=[(start+timedelta(minutes=i),10000+i*50) for i in (-1,1,5,10)]
    r=partial_hour(samples,start,start+timedelta(minutes=10))
    assert r["status"]=="ok"
    assert r["energy_kwh"]==.5

def test_reset_and_stale():
    start=datetime(2026,12,2,12,tzinfo=timezone.utc)
    samples=[(start,10000),(start+timedelta(minutes=5),100)]
    assert partial_hour(samples,start,start+timedelta(minutes=5))["status"]=="counter_decreased"
    assert partial_hour(samples,start,start+timedelta(minutes=20))["status"]=="stale"

def test_change_only_boundary():
    start=datetime(2026,12,2,12,tzinfo=timezone.utc)
    samples=[(start-timedelta(minutes=1),10000),(start,10100),(start+timedelta(minutes=5),10500)]
    r=partial_hour(samples,start,start+timedelta(minutes=5),change_only=True)
    assert r["status"]=="ok"
    assert r["energy_kwh"]==.5
