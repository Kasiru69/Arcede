# Arcede

> Share local dev infrastructure (MySQL, Postgres, Kafka, Redis) with teammates in one command — no port forwarding, no VPN config, no manual credential sharing.

---

## Quickstart

### 1. Start the backend stack

```bash
docker compose up -d
```

This starts:
- **PostgreSQL** on port 5432 (backend database)
- **Headscale** on port 8080 (WireGuard VPN control plane)
- **Arcede Backend** on port 8000 (FastAPI)

### 2. Run database migrations

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
```

### 3. Install the CLI

```bash
cd cli
pip install -r requirements.txt
```

### 4. Alice's workflow — create and share a service

```bash
# Sign up
python main.py signup

# Log in
python main.py login

# Spin up a MySQL container and register it
python main.py create mysql mysql-dev --password secret123

# Share it with Bob
python main.py share mysql-dev bob@example.com
```

### 5. Bob's workflow — connect to the service

```bash
python main.py login

# See services shared with you
python main.py shared

# Connect (opens mysql client)
python main.py connect mysql-dev
```

---

## Project structure

```
arcede/
├── docker-compose.yml          # Full stack: postgres + headscale + backend
├── docker/
│   └── headscale/
│       └── config.yaml         # Headscale VPN config
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   └── env.py
│   └── app/
│       ├── main.py             # FastAPI app + router registration
│       ├── api/
│       │   ├── deps.py         # JWT auth dependency
│       │   └── routes/
│       │       ├── auth.py     # signup, login, refresh, logout
│       │       ├── devices.py  # device registration
│       │       ├── services.py # CRUD, share, connect
│       │       └── heartbeat.py
│       ├── core/
│       │   ├── config.py       # Settings (env vars)
│       │   └── security.py     # JWT, bcrypt, token hashing
│       ├── db/
│       │   ├── base.py         # Imports all models for Alembic
│       │   ├── base_class.py   # SQLAlchemy DeclarativeBase
│       │   └── session.py      # DB engine + get_db dependency
│       ├── models/
│       │   ├── user.py
│       │   ├── device.py
│       │   ├── service.py
│       │   ├── permission.py
│       │   ├── refresh_token.py
│       │   └── connect_token.py
│       ├── schemas/
│       │   ├── auth.py
│       │   ├── device.py
│       │   ├── service.py
│       │   └── heartbeat.py
│       └── services/
│           └── headscale.py    # Headscale API wrapper
│
├── agent/
│   ├── requirements.txt
│   └── agent.py                # Background daemon (heartbeat, Docker, Tailscale)
│
└── cli/
    ├── requirements.txt
    └── main.py                 # Typer CLI
```

---

## Authentication design

| Token | TTL | Stored as |
|---|---|---|
| `access_token` (JWT) | 15 min | CLI memory |
| `refresh_token` (opaque) | 30 days | SHA-256 hash in DB |
| `connect_token` (opaque) | 60 sec, single-use | SHA-256 hash in DB |

The connection credential flow is two-step: the access token issues a short-lived connect token, which is exchanged once for the actual MySQL credentials. Replaying an intercepted response is useless — the token is already burned.

---

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql://arcede:arcede_secret@localhost:5432/arcede` | Backend DB |
| `SECRET_KEY` | `change-me` | JWT signing key |
| `HEADSCALE_URL` | `http://localhost:8080` | Headscale API |
| `HEADSCALE_API_KEY` | `""` | Headscale API key |
| `ARCEDE_BACKEND_URL` | `http://localhost:8000` | Used by CLI + Agent |

---

## MVP scope

- [x] MySQL service only
- [x] JWT auth with refresh token rotation
- [x] Two-step connect token credential handoff
- [x] Docker container lifecycle
- [x] Headscale/Tailscale mesh registration
- [x] Heartbeat daemon
- [ ] Automatic token refresh in CLI
- [ ] Agent runs as a system daemon (launchd/systemd)
- [ ] PostgreSQL, Kafka, Redis services
- [ ] Team/group sharing
- [ ] Web dashboard
