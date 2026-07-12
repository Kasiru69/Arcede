"""
Thin wrapper around the Headscale HTTP API.
For MVP we only need to create pre-auth keys so agents can join the mesh.
"""

import httpx

from app.core.config import settings


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.HEADSCALE_API_KEY}"}


def create_preauth_key(user_tag: str, ephemeral: bool = False) -> str:
    """
    Create a Headscale pre-auth key for a given user namespace.
    Returns the raw auth key string that the agent passes to `tailscale up`.

    If Headscale is unreachable (e.g. local dev without Headscale running),
    returns a placeholder so the rest of the flow doesn't break during development.
    """
    try:
        # Ensure the user/namespace exists in Headscale
        r = httpx.post(
            f"{settings.HEADSCALE_URL}/api/v1/user",
            json={"name": user_tag},
            headers=_headers(),
            timeout=5,
        )
        # 200 = created, 409 = already exists — both are fine
        if r.status_code not in (200, 409):
            raise RuntimeError(f"Headscale user creation failed: {r.text}")

        # Create a pre-auth key
        r = httpx.post(
            f"{settings.HEADSCALE_URL}/api/v1/preauthkey",
            json={"user": user_tag, "reusable": False, "ephemeral": ephemeral},
            headers=_headers(),
            timeout=5,
        )
        r.raise_for_status()
        return r.json()["preAuthKey"]["key"]

    except (httpx.RequestError, httpx.HTTPStatusError, RuntimeError) as exc:
        # During local development without Headscale, return a placeholder
        print(f"[headscale] WARNING: could not create pre-auth key: {exc}")
        return "tskey-dev-placeholder"
