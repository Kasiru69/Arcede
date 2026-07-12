from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.device import Device
from app.models.service import Service
from app.models.user import User
from app.schemas.heartbeat import HeartbeatRequest, HeartbeatResponse

router = APIRouter()


@router.post("/heartbeat", response_model=HeartbeatResponse)
def heartbeat(
    body: HeartbeatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = db.get(Device, body.device_id)
    if not device or device.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Device not found")

    device.status = "ONLINE"
    device.last_seen = datetime.now(timezone.utc)

    # Update service statuses reported in this heartbeat
    for svc_status in body.services:
        service = (
            db.query(Service)
            .filter(Service.device_id == device.id, Service.name == svc_status.name)
            .first()
        )
        if service:
            service.status = svc_status.status

    db.commit()
    return HeartbeatResponse(ok=True)
