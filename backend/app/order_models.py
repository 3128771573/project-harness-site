import uuid
from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, LargeBinary, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from .models import Base

def ident():
    return str(uuid.uuid4())


class OrderRecord(Base):
    __tablename__ = "order_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=ident)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    creation_key: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    creation_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    stage: Mapped[str] = mapped_column(String(24), nullable=False, default="confirmed", index=True)
    total_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    private_cipher: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    suffix_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    query_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    access_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    link_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    link_grace_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    link_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    head_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="0"*64)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OrderEvent(Base):
    __tablename__ = "order_events"
    __table_args__ = (UniqueConstraint("order_id", "seq"), UniqueConstraint("order_id", "request_key"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=ident)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("order_records.id"), index=True, nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    customer_visible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    payload_cipher: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    actor_uid: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    previous_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    digest: Mapped[str] = mapped_column(String(64), nullable=False)
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False)

class OrderArchive(Base):
    __tablename__='order_archives'
    order_id: Mapped[str] = mapped_column(String(36),ForeignKey('order_records.id'),primary_key=True)
    archived: Mapped[bool] = mapped_column(Boolean,nullable=False,default=False,index=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),nullable=True)
    reason: Mapped[str] = mapped_column(String(300),nullable=False,default='')


class OrderPayment(Base):
    __tablename__ = "order_payments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=ident)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("order_records.id"), index=True, nullable=False)
    event_id: Mapped[str] = mapped_column(String(36), ForeignKey("order_events.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(12), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    details_cipher: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OrderAttachment(Base):
    __tablename__ = "order_attachments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=ident)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("order_records.id"), index=True, nullable=False)
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    original_cipher: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    preview_cipher: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    original_type: Mapped[str] = mapped_column(String(32), nullable=False)
    original_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    original_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    stored_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OrderChallenge(Base):
    __tablename__ = "order_challenges"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    answer_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    client_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    consumed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class OrderGrant(Base):
    __tablename__ = "order_grants"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("order_records.id"), nullable=False, index=True)
    access_version: Mapped[int] = mapped_column(Integer, nullable=False)
    channel: Mapped[str] = mapped_column(String(12), nullable=False, default='form')
    link_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    link_id: Mapped[str | None] = mapped_column(String(36), ForeignKey('order_access_links.id'), nullable=True)
    client_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class OrderAccessLink(Base):
    __tablename__ = 'order_access_links'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=ident)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey('order_records.id'), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    policy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OrderQueryLog(Base):
    __tablename__ = "order_query_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=ident)
    order_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("order_records.id"), nullable=True, index=True)
    subject_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result: Mapped[str] = mapped_column(String(24), nullable=False)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    device: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)


class OrderRateBucket(Base):
    __tablename__ = "order_rate_buckets"
    key: Mapped[str] = mapped_column(String(150), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class OrderStorage(Base):
    __tablename__ = "order_storage"
    key: Mapped[str] = mapped_column(String(16), primary_key=True)
    used_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
