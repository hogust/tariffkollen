"""Local deployment settings for InfluxDB."""
import json
import os
from pathlib import Path


def read_options(path=Path("/data/options.json")):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def configured_database():
    return (os.environ.get("TARIFFKOLLEN_INFLUX_DATABASE")
            or read_options().get("influx_database") or "").strip()


def change_only_counter():
    return read_options().get("influx_change_only") is True


def configured_credentials(server, read_saved_server, options_path=Path("/data/options.json"),
                           key_directory=Path("/ssl")):
    options = read_options(options_path)
    key_file = os.environ.get("TARIFFKOLLEN_INFLUX_KEY_FILE") or options.get("influx_key_file")
    if not key_file and not (options.get("influx_username") or options.get("influx_password")):
        return None
    allowed = os.environ.get("TARIFFKOLLEN_INFLUX_URL") or options.get("influx_url") or read_saved_server()
    if not allowed or server.rstrip("/") != allowed.strip().rstrip("/"):
        return None
    credentials = options
    if key_file:
        path = Path(key_file)
        if path.name != key_file or key_file in (".", ".."):
            raise ValueError("Invalid Influx credential file name")
        root = key_directory.resolve()
        path = (root / path).resolve()
        if path.parent != root:
            raise ValueError("Invalid Influx credential file location")
        credentials = json.loads(path.read_text(encoding="utf-8"))
        username, password = credentials["username"], credentials["password"]
    else:
        username, password = credentials.get("influx_username"), credentials.get("influx_password")
    if not isinstance(username, str) or not username or not isinstance(password, str) or not password:
        raise ValueError("Incomplete Influx credentials")
    return username, password
