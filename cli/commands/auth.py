import typer
from rich import print as rprint

from core import api, config as cfg

router = typer.Typer()


@router.command()
def signup(
    email: str = typer.Option(..., prompt=True),
    username: str = typer.Option(..., prompt=True),
    password: str = typer.Option(..., prompt=True, hide_input=True, confirmation_prompt=True),
):
    """Create a new Arcede account."""
    data = api.signup(email, username, password)
    cfg.set_tokens(data["access_token"], data["refresh_token"])
    rprint(f"[green]Account created! Welcome, {username}.[/green]")


@router.command()
def login(
    email: str = typer.Option(..., prompt=True),
    password: str = typer.Option(..., prompt=True, hide_input=True),
):
    """Log in to Arcede."""
    data = api.login(email, password)
    cfg.set_tokens(data["access_token"], data["refresh_token"])
    rprint("[green]Logged in successfully.[/green]")


@router.command()
def logout():
    """Log out and revoke your session."""
    refresh_token = cfg.get_refresh_token()
    if refresh_token:
        api.logout(refresh_token)
    cfg.clear_tokens()
    rprint("[green]Logged out.[/green]")
