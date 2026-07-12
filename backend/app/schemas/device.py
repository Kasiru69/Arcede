from datetime import datetime

from pydantic import BaseModel


class DeviceRegisterRequest(BaseModel):
    device_name: str


class DeviceRegisterResponse(BaseModel):
    device_id: int
    device_name: str
    tailscale_auth_key: str


class DeviceOut(BaseModel):
    id: int
    device_name: str
    vpn_ip: str | None
    status: str
    last_seen: datetime | None

    model_config = {"from_attributes": True}
