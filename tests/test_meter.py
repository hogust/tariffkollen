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


def test_flat_counter_accepts_bounded_empty_zero_hour():
    t = datetime(2025, 1, 1, tzinfo=timezone.utc)
    samples = [(t + timedelta(minutes=minute), 5000) for minute in (-15, 20, 43, 135, 185)]
    rows, gaps = counter_hours(samples, t, t + timedelta(hours=3))
    assert [(row.start, row.kwh) for row in rows] == [(t, 0), (t + timedelta(hours=1), 0), (t + timedelta(hours=2), 0)]
    assert not gaps


def test_logged_changing_counter_cannot_allocate_energy_across_a_long_gap():
    t = datetime(2025, 1, 1, tzinfo=timezone.utc)
    samples = [(t, 5000), (t + timedelta(minutes=30), 5200), (t + timedelta(hours=1), 5200)]
    rows, gaps = counter_hours(samples, t, t + timedelta(hours=1))
    assert not rows
    assert gaps == {t: "changing_counter_gap"}


def test_change_only_counter_accepts_sparse_hours_and_rejects_unbounded_gaps():
    t = datetime(2026, 11, 3, 10, tzinfo=timezone.utc)
    end = t + timedelta(hours=1)
    before = t - timedelta(minutes=15)
    after = end + timedelta(minutes=20)
    rows, gaps = counter_hours([(before, 5000), (after, 5000)], t, end, change_only=True)
    assert [row.kwh for row in rows] == [0]
    assert not gaps
    rows, gaps = counter_hours([(before, 5000), (after, 5001)], t, end, change_only=True)
    assert [row.kwh for row in rows] == [0]
    assert not gaps
    assert counter_hours([(before, 5000)], t, end, change_only=True)[1] == {t: "missing_boundary"}
    samples = [(before - timedelta(days=1), 5000), (after, 5000)]
    assert counter_hours(samples, t, end, change_only=True)[1] == {t: "event_logging_gap"}


def test_event_delta_belongs_to_recorded_hour_and_outlier_is_flagged():
    t = datetime(2026, 11, 3, 10, tzinfo=timezone.utc)
    end = t + timedelta(hours=3)
    samples = [(t - timedelta(minutes=15), 5000), (t + timedelta(hours=1), 25000),
               (t + timedelta(hours=2, minutes=20), 45001), (end, 45001)]
    rows, gaps = counter_hours(samples, t, end, change_only=True)
    assert [(row.start, row.kwh) for row in rows] == [(t, 0), (t + timedelta(hours=1), 20)]
    assert gaps == {t + timedelta(hours=2): "hour_above_20_kw"}


def test_empty_hour_with_changing_or_unbounded_counter_is_not_zero():
    t=datetime(2026,12,3,11,tzinfo=timezone.utc)
    end=t+timedelta(hours=1)
    for samples in ([(t-timedelta(minutes=1),5000),(end+timedelta(minutes=1),5001)],
                    [(t-timedelta(days=2),5000),(end,5000)],
                    [(t-timedelta(minutes=1),5000)]):
        rows,gaps=counter_hours(samples,t,end)
        assert not rows
        assert t in gaps

def test_solar_export_change_only_after_import_resumes():
    t=datetime(2026,12,3,10,tzinfo=timezone.utc)
    end=t+timedelta(hours=3)
    samples=[(t-timedelta(minutes=1),5000),(end+timedelta(minutes=1),5001)]
    rows,gaps=counter_hours(samples,t,end,change_only=True)
    assert [r.kwh for r in rows]==[0,0,0]
    assert not gaps
