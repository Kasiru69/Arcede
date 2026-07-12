from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import generate_opaque_token, hash_token
from app.db.session import get_db
from app.models.connect_token import ConnectToken
from app.models.device import Device
from app.models.permission import Permission
from app.models.service import Service
from app.models.user import User
from app.schemas.service import (
    ConnectTokenResponse,
    ConnectionDetailsResponse,
    ServiceCreateRequest,
    ServiceOut,
    ShareRequest,
)

router = APIRouter()


def _get_owned_service(service_id: int, user: User, db: Session) -> Service:
    service = db.get(Service, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    device = db.get(Device, service.device_id)
    if not device or device.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not your service")
    return service


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

@router.post("", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(
    body: ServiceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Use the first online device for this user
    device = (
        db.query(Device)
        .filter(Device.user_id == current_user.id, Device.status == "ONLINE")
        .first()
    )
    if not device:
        raise HTTPException(
            status_code=400,
            detail="No online device found. Run 'arcede login' on your machine first.",
        )

    service = Service(
        device_id=device.id,
        name=body.name,
        type=body.type,
        port=body.port,
        docker_container_id=body.docker_container_id,
        db_username=body.db_username,
        db_password=body.db_password,
        db_name=body.db_name,
        status="RUNNING",
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


@router.get("", response_model=list[ServiceOut])
def list_services(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Service)
        .join(Device)
        .filter(Device.user_id == current_user.id)
        .all()
    )


@router.get("/shared", response_model=list[ServiceOut])
def list_shared_services(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    permissions = (
        db.query(Permission)
        .filter(Permission.allowed_user_id == current_user.id)
        .all()
    )
    service_ids = [p.service_id for p in permissions]
    return db.query(Service).filter(Service.id.in_(service_ids)).all()


@router.get("/{service_id}", response_model=ServiceOut)
def get_service(
    service_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _get_owned_service(service_id, current_user, db)


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = _get_owned_service(service_id, current_user, db)
    db.delete(service)
    db.commit()


@router.post("/{service_id}/start", response_model=ServiceOut)
def start_service(
    service_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = _get_owned_service(service_id, current_user, db)
    service.status = "RUNNING"
    db.commit()
    db.refresh(service)
    return service


@router.post("/{service_id}/stop", response_model=ServiceOut)
def stop_service(
    service_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = _get_owned_service(service_id, current_user, db)
    service.status = "STOPPED"
    db.commit()
    db.refresh(service)
    return service


# ---------------------------------------------------------------------------
# Sharing
# ---------------------------------------------------------------------------

@router.post("/{service_id}/share", status_code=status.HTTP_201_CREATED)
def share_service(
    service_id: int,
    body: ShareRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = _get_owned_service(service_id, current_user, db)

    target_user = db.query(User).filter(User.email == body.email).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    if target_user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot share with yourself")

    existing = (
        db.query(Permission)
        .filter(
            Permission.service_id == service.id,
            Permission.allowed_user_id == target_user.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Already shared with this user")

    perm = Permission(
        service_id=service.id,
        owner_id=current_user.id,
        allowed_user_id=target_user.id,
        permission="READ",
    )
    db.add(perm)
    db.commit()
    return {"detail": f"Service shared with {body.email}"}


# ---------------------------------------------------------------------------
# Connection — two-step credential handoff
# ---------------------------------------------------------------------------

@router.post("/{service_id}/connect-token", response_model=ConnectTokenResponse)
def issue_connect_token(
    service_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = db.get(Service, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Check permission — owner or explicitly shared
    device = db.get(Device, service.device_id)
    is_owner = device and device.user_id == current_user.id
    has_permission = (
        db.query(Permission)
        .filter(
            Permission.service_id == service_id,
            Permission.allowed_user_id == current_user.id,
        )
        .first()
    )
    if not is_owner and not has_permission:
        raise HTTPException(status_code=403, detail="No access to this service")

    if service.status != "RUNNING":
        raise HTTPException(status_code=400, detail="Service is not running")

    if not device or device.status != "ONLINE":
        raise HTTPException(status_code=400, detail="Host device is offline")

    raw_token = generate_opaque_token()
    token_hash = hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=settings.CONNECT_TOKEN_EXPIRE_SECONDS
    )

    ct = ConnectToken(
        service_id=service_id,
        issued_to_user_id=current_user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(ct)
    db.commit()

    return ConnectTokenResponse(connect_token=raw_token)


@router.get("/{service_id}/connect", response_model=ConnectionDetailsResponse)
def get_connection_details(
    service_id: int,
    x_connect_token: str = Header(..., alias="X-Connect-Token"),
    db: Session = Depends(get_db),
):
    token_hash = hash_token(x_connect_token)
    ct = (
        db.query(ConnectToken)
        .filter(
            ConnectToken.service_id == service_id,
            ConnectToken.token_hash == token_hash,
        )
        .first()
    )

    now = datetime.now(timezone.utc)
    if (
        not ct
        or ct.used
        or ct.expires_at.replace(tzinfo=timezone.utc) < now
    ):
        raise HTTPException(status_code=401, detail="Invalid, expired, or already used token")

    ct.used = True
    db.commit()

    service = db.get(Service, service_id)
    device = db.get(Device, service.device_id)

    return ConnectionDetailsResponse(
        host=device.vpn_ip or "unknown",
        port=service.port,
        username=service.db_username or "root",
        password=service.db_password or "",
        db_name=service.db_name or "",
    )
