from datetime import datetime,timedelta,timezone
from tariffkollen.meter import counter_hours

def test_counter_and_gap():
    t=datetime(2025,1,1,tzinfo=timezone.utc)
    samples=[(t+timedelta(minutes=5*i),100*i) for i in range(13)]
    rows,gaps=counter_hours(samples,t,t+timedelta(hours=2))
    assert len(rows)==1 and rows[0].kwh==1.2
    assert len(gaps)==1

def test_reset():
    t=datetime(2025,1,1,tzinfo=timezone.utc)
    samples=[(t+timedelta(minutes=5*i),100*(i%7)) for i in range(13)]
    rows,gaps=counter_hours(samples,t,t+timedelta(hours=1))
    assert not rows and len(gaps)==1


def test_flat_counter_accepts_logged_zero_but_not_an_empty_hour():
    t = datetime(2025, 1, 1, tzinfo=timezone.utc)
    samples = [(t + timedelta(minutes=minute), 5000) for minute in (-15, 20, 43, 135, 185)]
    rows, gaps = counter_hours(samples, t, t + timedelta(hours=3))
    assert [(row.start, row.kwh) for row in rows] == [(t, 0), (t + timedelta(hours=2), 0)]
    assert gaps == {t + timedelta(hours=1): "missing_samples"}


def test_logged_changing_counter_cannot_allocate_energy_across_a_long_gap():
    t = datetime(2025, 1, 1, tzinfo=timezone.utc)
    samples = [(t, 5000), (t + timedelta(minutes=30), 5200), (t + timedelta(hours=1), 5200)]
    rows, gaps = counter_hours(samples, t, t + timedelta(hours=1))
    assert not rows
    assert gaps == {t: "changing_counter_gap"}
