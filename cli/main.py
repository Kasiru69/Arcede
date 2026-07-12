import typer

from commands import auth, services, devices

app = typer.Typer(help="Arcede — share local dev services instantly")

# Top-level shortcuts so users type `arcede login` not `arcede auth login`
app.command("signup")(auth.signup)
app.command("login")(auth.login)
app.command("logout")(auth.logout)

app.command("create")(services.create)
app.command("services")(services.list_services)
app.command("shared")(services.list_shared)
app.command("share")(services.share)
app.command("connect")(services.connect)
app.command("stop")(services.stop)
app.command("delete")(services.delete)

app.command("devices")(devices.list_devices)
app.command("status")(devices.status)

if __name__ == "__main__":
    app()
