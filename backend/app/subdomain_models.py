"""Separate edge HTTP logs; do not change existing page analytics or visit history."""
import uuid
from datetime import datetime
from sqlalchemy import DateTime, Index, String, Integer
from sqlalchemy.orm import Mapped, mapped_column
from .models import Base


class SubdomainVisit(Base):
    __tablename__ = 'subdomain_visits'
    __table_args__ = (Index('ix_subdomain_visits_host_time', 'host', 'created_time'), Index('ix_subdomain_visits_time', 'created_time'), Index('ix_subdomain_visits_ip', 'ip'))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    host: Mapped[str] = mapped_column(String(80), nullable=False)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str] = mapped_column(String(512), nullable=False)
    device: Mapped[str] = mapped_column(String(128), nullable=False)
    path: Mapped[str] = mapped_column(String(255), nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    created_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
