"""
Local Docker container management for Arcede-managed services.
Only the CLI needs this — the backend never touches Docker directly.
"""

import docker
import docker.errors
from rich import print as rprint


def _client():
    try:
        return docker.from_env()
    except docker.errors.DockerException:
        rprint("[red]Docker is not running. Please start Docker and try again.[/red]")
        raise SystemExit(1)


def start_mysql(name: str, password: str, db_name: str, port: int = 3306) -> str:
    """
    Pull (if needed) and run a MySQL 8 container.
    Returns the container ID.
    """
    client = _client()
    container_name = f"arcede_{name}"

    # Remove a stopped container with the same name
    try:
        existing = client.containers.get(container_name)
        if existing.status == "running":
            rprint(f"[yellow]Container '{container_name}' is already running.[/yellow]")
            return existing.id
        existing.remove()
    except docker.errors.NotFound:
        pass

    rprint("[cyan]Pulling mysql:8.0 image (first run may take a moment)...[/cyan]")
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
    return container.id


def stop_container(name: str):
    client = _client()
    try:
        container = client.containers.get(f"arcede_{name}")
        container.stop()
        rprint(f"[cyan]Container 'arcede_{name}' stopped.[/cyan]")
    except docker.errors.NotFound:
        pass


def remove_container(name: str):
    client = _client()
    try:
        container = client.containers.get(f"arcede_{name}")
        container.stop()
        container.remove()
        rprint(f"[cyan]Container 'arcede_{name}' removed.[/cyan]")
    except docker.errors.NotFound:
        pass
