from datetime import datetime

from pydantic import BaseModel


class ServiceCreateRequest(BaseModel):
    name: str
    type: str = "mysql"
    port: int = 3306
    docker_container_id: str | None = None
    db_username: str = "root"
    db_password: str
    db_name: str = "arcede_db"


class ServiceOut(BaseModel):
    id: int
    name: str
    type: str
    port: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ShareRequest(BaseModel):
    email: str


class ConnectTokenResponse(BaseModel):
    connect_token: str


class ConnectionDetailsResponse(BaseModel):
    host: str
    port: int
    username: str
    password: str
    db_name: str
