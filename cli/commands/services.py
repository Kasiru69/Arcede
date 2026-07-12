import subprocess

import typer
from rich import print as rprint
from rich.table import Table

from core import api, docker_manager as docker

router = typer.Typer()


def _find_service(name: str, svcs: list) -> dict:
    service = next((s for s in svcs if s["name"] == name), None)
    if not service:
        rprint(f"[red]Service '{name}' not found.[/red]")
        raise typer.Exit(1)
    return service


def _service_table(title: str, svcs: list):
    table = Table(title=title)
    table.add_column("ID", style="dim")
    table.add_column("Name")
    table.add_column("Type")
    table.add_column("Port")
    table.add_column("Status")
    for s in svcs:
        color = "green" if s["status"] == "RUNNING" else "red"
        table.add_row(
            str(s["id"]), s["name"], s["type"],
            str(s["port"]), f"[{color}]{s['status']}[/{color}]",
        )
    rprint(table)


@router.command()
def create(
    name: str = typer.Argument(..., help="Service name, e.g. mysql-dev"),
    port: int = typer.Option(3306, help="Host port"),
    password: str = typer.Option(..., prompt=True, hide_input=True),
    db_name: str = typer.Option("arcede_db", help="Database name"),
):
    """Spin up a MySQL container and register it."""
    rprint(f"[cyan]Starting MySQL container '{name}'...[/cyan]")
    container_id = docker.start_mysql(name, password, db_name, port)

    rprint("[cyan]Registering with backend...[/cyan]")
    service = api.create_service({
        "name": name,
        "type": "mysql",
        "port": port,
        "docker_container_id": container_id,
        "db_username": "root",
        "db_password": password,
        "db_name": db_name,
    })
    rprint(f"[green]MySQL '{name}' is running. Service ID={service['id']}[/green]")


@router.command()
def list_services():
    """List your services."""
    svcs = api.get_services()
    if not svcs:
        rprint("[yellow]No services found.[/yellow]")
        return
    _service_table("Your services", svcs)


@router.command()
def list_shared():
    """List services shared with you."""
    svcs = api.get_shared_services()
    if not svcs:
        rprint("[yellow]No services shared with you.[/yellow]")
        return
    _service_table("Shared with you", svcs)


@router.command()
def share(
    service_name: str = typer.Argument(...),
    email: str = typer.Argument(..., help="Email to share with"),
):
    """Share a service with another user."""
    service = _find_service(service_name, api.get_services())
    api.share_service(service["id"], email)
    rprint(f"[green]'{service_name}' shared with {email}.[/green]")


@router.command()
def connect(service_name: str = typer.Argument(...)):
    """Connect to a MySQL service."""
    all_svcs = api.get_services() + api.get_shared_services()
    service = _find_service(service_name, all_svcs)

    rprint("[cyan]Requesting connection token...[/cyan]")
    connect_token = api.get_connect_token(service["id"])
    details = api.get_connection_details(service["id"], connect_token)

    rprint(f"[green]Connecting to {details['host']}:{details['port']}...[/green]")
    subprocess.run([
        "mysql",
        f"--host={details['host']}",
        f"--port={details['port']}",
        f"--user={details['username']}",
        f"--password={details['password']}",
        details["db_name"],
    ])


@router.command()
def stop(service_name: str = typer.Argument(...)):
    """Stop a running service."""
    service = _find_service(service_name, api.get_services())
    docker.stop_container(service_name)
    api.stop_service(service["id"])
    rprint(f"[yellow]'{service_name}' stopped.[/yellow]")


@router.command()
def delete(service_name: str = typer.Argument(...)):
    """Delete a service and remove its container."""
    service = _find_service(service_name, api.get_services())
    typer.confirm(f"Delete '{service_name}'? This cannot be undone.", abort=True)
    docker.remove_container(service_name)
    api.delete_service(service["id"])
    rprint(f"[green]'{service_name}' deleted.[/green]")
