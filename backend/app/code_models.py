"""Independent code library; existing projects, accounts and orders are untouched."""
import uuid
from datetime import datetime
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from .models import Base

def uid(): return str(uuid.uuid4())

class CodeCategory(Base):
    __tablename__ = 'code_categories'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    path: Mapped[str] = mapped_column(String(180), unique=True)

class CodeEntry(Base):
    __tablename__ = 'code_entries'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    state: Mapped[str] = mapped_column(String(16), default='draft', index=True)
    category: Mapped[str] = mapped_column(String(180), default='')
    draft: Mapped[dict] = mapped_column(JSON)
    public_meta: Mapped[dict] = mapped_column(JSON, default=dict)
    latest: Mapped[int] = mapped_column(Integer, default=0)
    lock: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class CodeRevision(Base):
    __tablename__ = 'code_revisions'
    __table_args__ = (UniqueConstraint('entry_id', 'number', name='uq_code_revision'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    entry_id: Mapped[str] = mapped_column(ForeignKey('code_entries.id'), index=True)
    number: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class CodeShare(Base):
    __tablename__ = 'code_shares'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    entry_id: Mapped[str] = mapped_column(ForeignKey('code_entries.id'), index=True)
    label: Mapped[str] = mapped_column(String(100))
    revision: Mapped[int] = mapped_column(Integer, default=0)
    view: Mapped[str] = mapped_column(String(12), default='quick')
    destination: Mapped[str] = mapped_column(String(12), default='main')
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    short_url: Mapped[str] = mapped_column(String(300), default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class CodeMetric(Base):
    __tablename__ = 'code_metrics'
    __table_args__ = (UniqueConstraint('entry_id','revision','share_id','day','kind',name='uq_code_metric'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    entry_id: Mapped[str] = mapped_column(ForeignKey('code_entries.id'), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    share_id: Mapped[str] = mapped_column(String(36), default='')
    day: Mapped[str] = mapped_column(String(10), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    count: Mapped[int] = mapped_column(Integer, default=0)

class CodeEventReceipt(Base):
    __tablename__ = 'code_event_receipts'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

class CodeMirror(Base):
    __tablename__ = 'code_mirrors'
    __table_args__ = (UniqueConstraint('entry_id','revision','url',name='uq_code_mirror'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    entry_id: Mapped[str] = mapped_column(ForeignKey('code_entries.id'), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    url: Mapped[str] = mapped_column(String(1000))
    # Operator explicitly confirms what has actually been deployed.
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
