from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, devices, services, heartbeat
from app.db.session import engine
from app.db import base  # noqa: F401 — ensures all models are registered

app = FastAPI(
    title="Arcede API",
    description="Backend for the Arcede developer infrastructure sharing platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router,      prefix="/auth",     tags=["auth"])
app.include_router(devices.router,   prefix="/devices",  tags=["devices"])
app.include_router(services.router,  prefix="/services", tags=["services"])
app.include_router(heartbeat.router, prefix="",          tags=["heartbeat"])


@app.get("/health")
def health():
    return {"status": "ok"}
