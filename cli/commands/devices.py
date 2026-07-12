import typer
from rich import print as rprint
from rich.table import Table

from core import api, config as cfg

router = typer.Typer()


@router.command()
def list_devices():
    """List your registered devices."""
    devs = api.get_devices()
    if not devs:
        rprint("[yellow]No devices registered.[/yellow]")
        return

    table = Table(title="Your devices")
    table.add_column("ID", style="dim")
    table.add_column("Name")
    table.add_column("VPN IP")
    table.add_column("Status")
    table.add_column("Last seen")

    for d in devs:
        color = "green" if d["status"] == "ONLINE" else "red"
        table.add_row(
            str(d["id"]),
            d["device_name"],
            d.get("vpn_ip") or "—",
            f"[{color}]{d['status']}[/{color}]",
            d.get("last_seen") or "—",
        )
    rprint(table)


@router.command()
def status():
    """Show login status."""
    if cfg.get_access_token():
        rprint("[green]Logged in[/green]")
    else:
        rprint("[red]Not logged in[/red]")
