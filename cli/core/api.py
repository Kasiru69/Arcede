"""
All HTTP communication with the Arcede backend.
Every function raises typer.Exit on error so commands stay clean.
"""

from datetime import datetime, timezone

import httpx
import typer
from jose import JWTError, jwt
from rich import print as rprint

from core import config as cfg


def _headers() -> dict:
    token = cfg.get_access_token()
    if not token:
        rprint("[red]Not logged in. Run 'arcede login' first.[/red]")
        raise typer.Exit(1)
    return {"Authorization": f"Bearer {token}"}


def _handle_response(r: httpx.Response) -> dict:
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except Exception:
            detail = r.text
        rprint(f"[red]Error: {detail}[/red]")
        raise typer.Exit(1)
    return r.json() if r.content else {}


def _refresh_if_needed():
    """Silently refresh the access token if it's about to expire."""
    token = cfg.get_access_token()
    if not token:
        return
    try:
        payload = jwt.decode(token, options={"verify_signature": False})
        exp = payload.get("exp", 0)
        seconds_left = exp - datetime.now(timezone.utc).timestamp()
        if seconds_left < 120:  # refresh when < 2 minutes left
            _do_refresh()
    except JWTError:
        pass


def _do_refresh():
    refresh_token = cfg.get_refresh_token()
    if not refresh_token:
        return
    try:
        r = httpx.post(
            f"{cfg.BACKEND_URL}/auth/refresh",
            json={"refresh_token": refresh_token},
            timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            cfg.set_tokens(data["access_token"], refresh_token)
    except Exception:
        pass


def request(method: str, path: str, authenticated: bool = True, **kwargs) -> dict:
    _refresh_if_needed()
    headers = _headers() if authenticated else {}
    try:
        r = httpx.request(
            method,
            f"{cfg.BACKEND_URL}{path}",
            headers=headers,
            timeout=15,
            **kwargs,
        )
        return _handle_response(r)
    except httpx.RequestError as e:
        rprint(f"[red]Could not reach backend: {e}[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def signup(email: str, username: str, password: str) -> dict:
    return request("POST", "/auth/signup", authenticated=False,
                   json={"email": email, "username": username, "password": password})


def login(email: str, password: str) -> dict:
    return request("POST", "/auth/login", authenticated=False,
                   json={"email": email, "password": password})


def logout(refresh_token: str):
    try:
        httpx.post(f"{cfg.BACKEND_URL}/auth/logout",
                   json={"refresh_token": refresh_token}, timeout=5)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------------

def create_service(payload: dict) -> dict:
    return request("POST", "/services", json=payload)


def get_services() -> list:
    return request("GET", "/services")


def get_shared_services() -> list:
    return request("GET", "/services/shared")


def share_service(service_id: int, email: str) -> dict:
    return request("POST", f"/services/{service_id}/share", json={"email": email})


def stop_service(service_id: int) -> dict:
    return request("POST", f"/services/{service_id}/stop")


def delete_service(service_id: int):
    request("DELETE", f"/services/{service_id}")


def get_connect_token(service_id: int) -> str:
    data = request("POST", f"/services/{service_id}/connect-token")
    return data["connect_token"]


def get_connection_details(service_id: int, connect_token: str) -> dict:
    try:
        r = httpx.get(
            f"{cfg.BACKEND_URL}/services/{service_id}/connect",
            headers={"X-Connect-Token": connect_token},
            timeout=10,
        )
        return _handle_response(r)
    except httpx.RequestError as e:
        rprint(f"[red]Could not reach backend: {e}[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# Devices
# ---------------------------------------------------------------------------

def get_devices() -> list:
    return request("GET", "/devices")
