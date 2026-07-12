import json
import os
from pathlib import Path

BACKEND_URL = os.getenv("ARCEDE_BACKEND_URL", "https://arcede.onrender.com")
CONFIG_FILE = Path.home() / ".arcede" / "config.json"


def load() -> dict:
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text())
    return {}


def save(config: dict):
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(config, indent=2))


def get_access_token() -> str | None:
    return load().get("access_token")


def set_tokens(access_token: str, refresh_token: str):
    config = load()
    config["access_token"] = access_token
    config["refresh_token"] = refresh_token
    save(config)


def clear_tokens():
    config = load()
    config.pop("access_token", None)
    config.pop("refresh_token", None)
    save(config)


def get_refresh_token() -> str | None:
    return load().get("refresh_token")
