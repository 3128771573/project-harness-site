import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field, field_validator

class Timed(BaseModel):
    model_config = {'str_strip_whitespace':True}
    occurred_at: datetime | None = None

    @field_validator("occurred_at")
    @classmethod
    def valid_time(cls, value):
        if value is None:return None
        if value.tzinfo is None:raise ValueError("业务时间必须包含时区")
        value=value.astimezone(timezone.utc)
        if value>datetime.now(timezone.utc)+timedelta(minutes=5) or value.year<2000:
            raise ValueError("业务时间超出允许范围")
        return value

class OrderCreate(BaseModel):
    request_key: UUID
    title: str = Field(min_length=1,max_length=120)
    kind: Literal['physical','custom','service','other'] = 'custom'
    delivery_mode: Literal['auto','shipping','digital','pickup','service','other'] = 'auto'
    customer_label: str = Field(min_length=1,max_length=80)
    phone: str = Field(min_length=4,max_length=20)
    total: Decimal = Field(ge=0,le=20000000,max_digits=10,decimal_places=2)
    private_note: str = Field('',max_length=3000)
    customer_summary: str = Field('',max_length=1000)

    @field_validator('phone')
    @classmethod
    def phone_digits(cls,value):
        if not re.fullmatch(r'[0-9]{4,20}',value):raise ValueError('手机号请输入至少后四位数字')
        return value

    @field_validator('title','customer_label')
    @classmethod
    def required_text(cls,value):
        if not value.strip():raise ValueError('内容不能为空')
        return value.strip()

class OrderEdit(OrderCreate):
    version: int = Field(ge=1)
    query_enabled: bool = True

class Mutation(Timed):
    request_key: UUID
    version: int = Field(ge=1)

class EventAdd(Mutation):
    kind: Literal['progress','status','note','shipment','correction'] = 'progress'
    title: str = Field(min_length=1,max_length=100)
    text: str = Field(min_length=1,max_length=3000)
    customer_visible: bool = True
    stage: Literal['confirmed','in_progress','ready','shipped','received','delivered','completed','on_hold','cancelled'] | None = None
    attachment_ids: list[UUID] = Field(default_factory=list,max_length=6)
    corrects_id: UUID | None = None
    carrier: Literal['sf','ems','yto','zto','sto','yunda','jd','other'] | None = None
    tracking_number: str | None = Field(None,max_length=40)

class PaymentAdd(Mutation):
    direction: Literal['received','refund']
    amount: Decimal = Field(gt=0,le=20000000,max_digits=10,decimal_places=2)
    channel: Literal['wechat','alipay','bank','cash','other'] = 'other'
    reference: str = Field('',max_length=120)
    note: str = Field(min_length=1,max_length=2000)
    attachment_ids: list[UUID] = Field(default_factory=list,max_length=6)

class VoidPayment(Mutation):
    reason: str = Field(min_length=4,max_length=1000)

class QueryInput(BaseModel):
    number: str = Field(min_length=1,max_length=64)
    suffix: str = Field(pattern=r'^\d{4}$')
    challenge_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    captcha: str = Field(min_length=1,max_length=12)

class LinkPolicy(Mutation):
    enabled: bool
    grace_hours: int = Field(24,ge=0,le=168)

class LinkIssue(Mutation):
    label: str = Field('客户直达链接',min_length=1,max_length=80)
    expires_at: datetime | None = None

    @field_validator('expires_at')
    @classmethod
    def future_expiry(cls,value):
        if value is not None and (value.tzinfo is None or value<=datetime.now(timezone.utc) or value>datetime.now(timezone.utc)+timedelta(days=365)):
            raise ValueError('有效期限需带时区、晚于当前且不超过一年')
        return value

class LinkRedeem(BaseModel):
    token: str = Field(pattern=r'^ot_[A-Za-z0-9_-]{43}$')

class ArchiveChange(Mutation):
    archived: bool
    reason: str = Field('',max_length=300)

class ReceiptConfirmation(BaseModel):
    request_key: UUID
    acknowledged: Literal[True]

class ReceiptScan(BaseModel):
    token: str = Field(min_length=1,max_length=160)
    visit_id: UUID

class ReceiptVerify(QueryInput):
    visit_id: UUID | None = None
