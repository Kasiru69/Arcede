"""
Arcede Agent — background daemon.

Responsibilities:
  - Register this device with the backend on startup
  - Join the Tailscale mesh using the pre-auth key
  - Manage MySQL Docker containers
  - Send heartbeats every 30 seconds
  - Expose a simple local HTTP API for the CLI to call
"""

import json
import os
import subprocess
import time
from pathlib import Path

import docker
import httpx
from dotenv import load_dotenv

load_dotenv()

BACKEND_URL = os.getenv("ARCEDE_BACKEND_URL", "https://arcede.onrender.com")
STATE_FILE = Path.home() / ".arcede" / "agent_state.json"
HEARTBEAT_INTERVAL = 30  # seconds


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------

def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {}


def save_state(state: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


# ---------------------------------------------------------------------------
# Docker helpers
# ---------------------------------------------------------------------------

def get_docker_client():
    return docker.from_env()


def start_mysql_container(name: str, password: str, db_name: str, port: int = 3306):
    """
    Spin up a MySQL 8 container and return the container object.
    The container name is prefixed with 'arcede_' to avoid collisions.
    """
    client = get_docker_client()
    container_name = f"arcede_{name}"

    # Remove existing container with same name if stopped
    try:
        existing = client.containers.get(container_name)
        if existing.status != "running":
            existing.remove()
    except docker.errors.NotFound:
        pass

    container = client.containers.run(
        "mysql:8.0",
        name=container_name,
        detach=True,
        environment={
            "MYSQL_ROOT_PASSWORD": password,
            "MYSQL_DATABASE": db_name,
        },
        ports={"3306/tcp": port},
        labels={"arcede": "true", "arcede.service": name},
    )

    # Wait for MySQL to be ready (simple poll)
    print(f"[agent] Waiting for MySQL container '{container_name}' to be ready...")
    for _ in range(30):
        container.reload()
        if container.status == "running":
            time.sleep(3)  # Give MySQL a few seconds to initialise
            break
        time.sleep(1)

    return container


def stop_container(name: str):
    client = get_docker_client()
    try:
        container = client.containers.get(f"arcede_{name}")
        container.stop()
    except docker.errors.NotFound:
        pass


def get_running_services() -> list[dict]:
    """Return all running arcede-managed containers as service status dicts."""
    client = get_docker_client()
    containers = client.containers.list(filters={"label": "arcede=true"})
    return [
        {
            "name": c.labels.get("arcede.service", c.name),
            "status": "RUNNING" if c.status == "running" else "STOPPED",
        }
        for c in containers
    ]


# ---------------------------------------------------------------------------
# Backend communication
# ---------------------------------------------------------------------------

def register_device(access_token: str, device_name: str) -> dict:
    """Register this machine with the backend. Returns device info + Tailscale auth key."""
    r = httpx.post(
        f"{BACKEND_URL}/devices/register",
        json={"device_name": device_name},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    r.raise_for_status()
    return r.json()


def register_service(access_token: str, payload: dict) -> dict:
    r = httpx.post(
        f"{BACKEND_URL}/services",
        json=payload,
        headers={"Authorization": f"Bearer {access_token}"},
    )
    r.raise_for_status()
    return r.json()


def send_heartbeat(access_token: str, device_id: int, services: list[dict]):
    try:
        r = httpx.post(
            f"{BACKEND_URL}/heartbeat",
            json={"device_id": device_id, "services": services},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        r.raise_for_status()
    except Exception as e:
        print(f"[agent] Heartbeat failed: {e}")


def get_connection_details(access_token: str, service_id: int) -> dict:
    """
    Full two-step credential handoff:
    1. POST /services/{id}/connect-token  → connect_token
    2. GET  /services/{id}/connect        → connection details
    """
    # Step 1: issue a connect token
    r = httpx.post(
        f"{BACKEND_URL}/services/{service_id}/connect-token",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    r.raise_for_status()
    connect_token = r.json()["connect_token"]

    # Step 2: exchange it for credentials
    r = httpx.get(
        f"{BACKEND_URL}/services/{service_id}/connect",
        headers={"X-Connect-Token": connect_token},
    )
    r.raise_for_status()
    return r.json()


# ---------------------------------------------------------------------------
# Tailscale helpers
# ---------------------------------------------------------------------------

def join_tailscale(auth_key: str):
    if auth_key == "tskey-dev-placeholder":
        print("[agent] Skipping Tailscale join (dev placeholder key)")
        return
    result = subprocess.run(
        ["tailscale", "up", f"--auth-key={auth_key}", "--accept-routes"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"[agent] tailscale up failed: {result.stderr}")
    else:
        print("[agent] Joined Tailscale mesh")


def get_tailscale_ip() -> str | None:
    try:
        result = subprocess.run(
            ["tailscale", "ip", "-4"],
            capture_output=True,
            text=True,
        )
        ip = result.stdout.strip()
        return ip if ip else None
    except FileNotFoundError:
        return None


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def run(access_token: str):
    state = load_state()
    device_id = state.get("device_id")

    if not device_id:
        import socket
        device_name = socket.gethostname()
        print(f"[agent] Registering device '{device_name}'...")
        info = register_device(access_token, device_name)
        device_id = info["device_id"]
        auth_key = info["tailscale_auth_key"]

        join_tailscale(auth_key)

        state["device_id"] = device_id
        save_state(state)
        print(f"[agent] Device registered. ID={device_id}")

    print(f"[agent] Starting heartbeat loop (device_id={device_id})")
    while True:
        services = get_running_services()
        vpn_ip = get_tailscale_ip()
        print(f"[agent] Heartbeat — VPN IP: {vpn_ip}, services: {services}")
        send_heartbeat(access_token, device_id, services)
        time.sleep(HEARTBEAT_INTERVAL)


if __name__ == "__main__":
    token = os.getenv("ARCEDE_ACCESS_TOKEN")
    if not token:
        print("ERROR: ARCEDE_ACCESS_TOKEN environment variable not set")
        raise SystemExit(1)
    run(token)
