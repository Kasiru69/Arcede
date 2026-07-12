from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)  # "mysql"
    port: Mapped[int] = mapped_column(Integer, nullable=False)
    docker_container_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Credentials stored here — in production these should be encrypted at rest
    db_username: Mapped[str | None] = mapped_column(String(100), nullable=True)
    db_password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    db_name: Mapped[str | None] = mapped_column(String(100), nullable=True)

    status: Mapped[str] = mapped_column(String(20), default="STOPPED")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    device: Mapped["Device"] = relationship(back_populates="services")  # noqa: F821
    permissions: Mapped[list["Permission"]] = relationship(back_populates="service")  # noqa: F821
    connect_tokens: Mapped[list["ConnectToken"]] = relationship(back_populates="service")  # noqa: F821
