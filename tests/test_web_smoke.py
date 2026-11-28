"""Smoke tests for the packaged web entry point and persistent import worker."""
from datetime import datetime, timedelta, timezone
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import threading
import time
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

from tariffkollen import jobs
from tariffkollen.web import allowed_influx_url, app
from tariffkollen.influx_settings import configured_credentials


def test_influx_credentials_from_options_or_key_file(tmp_path, monkeypatch):
    monkeypatch.delenv("TARIFFKOLLEN_INFLUX_URL", raising=False)
    monkeypatch.delenv("TARIFFKOLLEN_INFLUX_KEY_FILE", raising=False)
    options = tmp_path / "options.json"
    address = "https://influx.example.invalid:8086"
    values = {"influx_url": address, "influx_username": "reader", "influx_password": "example"}
    options.write_text(json.dumps(values))
    assert configured_credentials(address, lambda: None, options, tmp_path) == ("reader", "example")
    (tmp_path / "influx.json").write_text(json.dumps({"username": "file-reader", "password": "file-example"}))
    options.write_text(json.dumps({**values, "influx_key_file": "influx.json"}))
    assert configured_credentials(address, lambda: None, options, tmp_path) == ("file-reader", "file-example")
    assert configured_credentials("https://other.example.invalid", lambda: None, options, tmp_path) is None


def test_repair_fills_logged_zero_without_replacing_existing_hours(tmp_path, monkeypatch):
    from tariffkollen.core import Hour
    from tariffkollen.store import Store

    db_path = tmp_path / "tariffkollen.sqlite"
    monkeypatch.setenv("TARIFFKOLLEN_DB", str(db_path))
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    end = start + timedelta(hours=2)
    jobs.save({"start": start.isoformat(), "cursor": end.isoformat(), "enabled": True,
               "base_url": "http://example.invalid", "database": "homeassistant",
               "username": "", "password": "", "state": "waiting"})
    db = Store(db_path)
    db.put([Hour(start, 2, "file:grid.csv")])
    db.close()

    class FakeInflux:
        def __init__(self, *args):
            pass

        def samples(self, measurement, entity, lower, upper):
            readings = [(start + timedelta(minutes=m), 1000) for m in (-35, 35, 75, 155)]
            return [(hour, value) for hour, value in readings if lower <= hour <= upper]

    monkeypatch.setattr(jobs, "Influx", FakeInflux)
    jobs.queue_repair("2026-11")
    jobs.repair_chunk(jobs.load())
    status = jobs.status()
    assert status["repair"]["state"] == "done"
    assert status["repair"]["recovered"] == 1
    assert status["repair"]["unresolved_reasons"] == {}
    assert status["cursor"] == end.isoformat()
    db = Store(db_path)
    try:
        assert [row.kwh for row in db.read(start, end)] == [2, 0]
    finally:
        db.close()

    jobs.queue_repair(replace=True)
    assert jobs.status()["repair"]["scope"] == "history"
    jobs.repair_chunk(jobs.load())
    db = Store(db_path)
    try:
        observations = db.read(start, end)
        assert {(row.source, row.kwh) for row in observations} == {
            ("file:grid.csv", 2), ("influx:homeassistant:Wh:total_import", 0)
        }
        assert jobs.status()["repair"]["recovered"] == 0
        assert jobs.status()["repair"]["recalculated"] == 2
    finally:
        db.close()


def test_influx_server_precedence_and_existing_job(tmp_path, monkeypatch):
    monkeypatch.setenv("TARIFFKOLLEN_DB", str(tmp_path / "tariffkollen.sqlite"))
    monkeypatch.delenv("TARIFFKOLLEN_INFLUX_URL", raising=False)
    options = tmp_path / "options.json"
    assert allowed_influx_url(options) is None
    jobs.save({"base_url": "http://saved.example:8086", "password": "synthetic-secret"})
    assert allowed_influx_url(options) == "http://saved.example:8086"
    with TestClient(app) as client:
        page = client.get("/").text
        assert 'value="http://saved.example:8086"' in page
        assert "synthetic-secret" not in page
        assert client.post("/influx/test", data={"base_url": "http://other.example",
                                                "database": "homeassistant"}).status_code == 400
    options.write_text(json.dumps({"influx_url": "https://configured.example:8086/"}))
    assert allowed_influx_url(options) == "https://configured.example:8086"
    monkeypatch.setenv("TARIFFKOLLEN_INFLUX_URL", "http://override.example:8086")
    assert allowed_influx_url(options) == "http://override.example:8086"


def test_configured_database_is_prefilled_and_used(tmp_path, monkeypatch):
    from tariffkollen import web

    monkeypatch.setenv("TARIFFKOLLEN_DB", str(tmp_path / "tariffkollen.sqlite"))
    monkeypatch.setenv("TARIFFKOLLEN_INFLUX_URL", "http://server.example:8086")
    monkeypatch.setenv("TARIFFKOLLEN_INFLUX_DATABASE", "metrics")
    monkeypatch.setattr(jobs, "local_credentials", lambda url: ("reader", "test-password"))
    with TestClient(app) as client:
        page = client.get("/").text
        assert 'name="database" value="metrics"' in page
        assert 'name="base_url" value="http://server.example:8086"' in page
        assert "test-password" not in page
    influx = web.influx_client("", "", "", "")
    assert influx.database == "metrics"
    assert influx.auth is not None


def test_web_startup_and_http(tmp_path, monkeypatch):
    monkeypatch.setenv("TARIFFKOLLEN_DB", str(tmp_path / "tariffkollen.sqlite"))
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "Tariffkollen" in page.text
        assert client.get("/jobs/status").json() == {}
        tariff = client.get("/tariffs/month", params={"month": "2026-11", "level": 6})
        assert tariff.status_code == 200
        assert tariff.json()["total_sek"] is None
        assert client.get("/tariffs/month", params={"month": "2020-11", "level": 6}).status_code == 400
        days = client.get("/coverage/days", params={"month": "2025-10"}).json()
        changeover = next(day for day in days if day["date"] == "2025-10-26")
        assert len(changeover["hours"]) == 25
        assert [hour["hour"][-6:] for hour in changeover["hours"] if "T02:" in hour["hour"]] == ["+02:00", "+01:00"]
        assert client.get("/coverage", params={"start": "2026-11-01T00:00:00+01:00", "end": "2026-11-02T00:00:00+01:00"}).json()["expected_hours"] == 24
        assert client.post("/jobs/control", data={"enabled": "true"}).status_code == 400


def test_background_import_pause_resume_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("TARIFFKOLLEN_DB", str(tmp_path / "tariffkollen.sqlite"))
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    first = now - timedelta(hours=3) + timedelta(minutes=1)

    class FakeInflux:
        def __init__(self, *args):
            pass

        def bounds(self, measurement, entity):
            assert (measurement, entity) == ("Wh", "total_import")
            return {"first": [{"time": first.isoformat(), "value": 1000}]}

        def samples(self, measurement, entity, start, end):
            assert (measurement, entity) == ("Wh", "total_import")
            step = timedelta(minutes=5)
            t = start.replace(minute=0, second=0, microsecond=0)
            return [(t + i * step, 1000 + i * 100) for i in range(int((end - t) / step) + 1)]

    monkeypatch.setattr(jobs, "Influx", FakeInflux)
    jobs.configure(FakeInflux(), "http://example.invalid:8086", "homeassistant", "reader", "secret")
    assert "secret" not in str(jobs.status())
    if os.name != "nt":
        assert jobs.path().stat().st_mode & 0o777 == 0o600
    jobs.enable(False)
    jobs.start_worker()
    try:
        time.sleep(0.1)
        assert jobs.status()["state"] == "paused"
        jobs.enable(True)
        deadline = time.monotonic() + 5
        while jobs.status()["imported"] == 0 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert jobs.status()["imported"] > 0
        cursor = jobs.status()["cursor"]
    finally:
        jobs.stop_worker()
    jobs.start_worker()
    try:
        assert jobs.status()["cursor"] == cursor
        assert jobs.status()["imported"] > 0
    finally:
        jobs.stop_worker()


def test_packaged_source_matches_root():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    source = root / "tariffkollen"
    packaged = root / "ha_tariffkollen" / "tariffkollen"
    for path in source.iterdir():
        if path.is_file():
            assert (packaged / path.name).read_bytes() == path.read_bytes(), path.name
    assert (root / "requirements.txt").read_bytes() == (root / "ha_tariffkollen" / "requirements.txt").read_bytes()


def test_http_with_simulated_influx(tmp_path, monkeypatch):
    monkeypatch.setenv("TARIFFKOLLEN_DB", str(tmp_path / "tariffkollen.sqlite"))
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    first = now - timedelta(hours=3) + timedelta(minutes=1)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get("Authorization") != "Basic " + b64encode(b"reader:secret").decode():
                self.send_error(401)
                return
            q = parse_qs(urlsplit(self.path).query).get("q", [""])[0]
            if q == "SHOW MEASUREMENTS":
                columns, values = ["name"], [["Wh"]]
            elif "FIRST(" in q or "LAST(" in q:
                columns, values = ["time", "value"], [[first.isoformat(), 1000]]
            elif q.startswith("SELECT"):
                times = re.findall(r"time [<>=]+ '([^']+)'", q)
                assert len(times) == 2
                start, end = [datetime.fromisoformat(t) for t in times]
                base = start.replace(minute=0, second=0, microsecond=0)
                columns = ["time", "value"]
                values = [[(base + i * timedelta(minutes=5)).isoformat(), 1000 + i * 100]
                          for i in range(int((end - base) / timedelta(minutes=5)) + 1)]
            else:
                self.send_error(400)
                return
            body = json.dumps({"results": [{"series": [{"columns": columns, "values": values}]}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setenv("TARIFFKOLLEN_INFLUX_URL", url)
    try:
        with TestClient(app) as client:
            params = {"base_url": url, "database": "homeassistant", "username": "reader", "password": "secret"}
            assert client.post("/influx/test", data=params).json()["connected"] is True
            denied = client.post("/influx/test", data={**params, "password": "wrong"})
            assert denied.status_code == 502 and "secret" not in denied.text
            configured = client.post("/jobs/configure", data=params)
            assert configured.status_code == 200
            assert "secret" not in configured.text
            deadline = time.monotonic() + 5
            while client.get("/jobs/status").json()["imported"] == 0 and time.monotonic() < deadline:
                time.sleep(0.05)
            status = client.get("/jobs/status").json()
            assert status["imported"] > 0
            assert "secret" not in str(status)
            months = client.get("/coverage/months").json()
            assert sum(month["available"] for month in months) == status["imported"]
            assert sum(month["known_kwh"] for month in months) > 0
            assert client.post("/jobs/control", data={"enabled": "false"}).json()["state"] == "paused"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
