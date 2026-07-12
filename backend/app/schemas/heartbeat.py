from pydantic import BaseModel


class ServiceHeartbeat(BaseModel):
    name: str
    status: str


class HeartbeatRequest(BaseModel):
    device_id: int
    services: list[ServiceHeartbeat]


class HeartbeatResponse(BaseModel):
    ok: bool
