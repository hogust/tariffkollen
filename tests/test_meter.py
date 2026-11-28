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
