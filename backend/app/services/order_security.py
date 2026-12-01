import asyncio
import base64
import hashlib
import hmac
import io
import json
import secrets
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError
from sqlalchemy import update
from ..config import settings
from ..order_models import OrderChallenge, OrderRateBucket
from .client import client_ip


def now():
    return datetime.now(timezone.utc)


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def data_key():
    try:
        key = base64.b64decode(settings.ORDER_DATA_KEY, validate=True)
        if len(key) != 32:
            raise ValueError()
        return key
    except (ValueError, TypeError):
        raise HTTPException(503, "记录安全设置暂不可用，请联系管理人员")


def digest(domain, value):
    return hmac.new(data_key(), (domain+"\0"+value).encode(), hashlib.sha256).hexdigest()


def encrypt(value: bytes, context: str):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = secrets.token_bytes(12)
    return b"\x01" + nonce + AESGCM(data_key()).encrypt(nonce, value, context.encode())


def decrypt(value: bytes, context: str):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
    try:
        if value[0] != 1:
            raise ValueError()
        return AESGCM(data_key()).decrypt(value[1:13], value[13:], context.encode())
    except (InvalidTag, ValueError, IndexError):
        raise HTTPException(503, "记录加密数据校验失败，请联系管理员核查密钥与备份")


def seal(value, context):
    return encrypt(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(), context)


def unseal(value, context):
    return json.loads(decrypt(value, context))


def fingerprint(value):
    return digest("mutation", json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str))


def client_hash(request):
    return digest("query-client", f"{client_ip(request)}|{request.headers.get('user-agent','')[:512]}")


async def rate(db, namespace, subject, limit, seconds=600):
    stamp = int(time.time()) // seconds
    key = f"{namespace}:{digest('rate',subject)}:{stamp}"
    dialect = db.bind.dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    statement = insert(OrderRateBucket).values(key=key, count=1, expires_at=now()+timedelta(seconds=seconds*2))
    result = await db.execute(statement.on_conflict_do_update(index_elements=[OrderRateBucket.key],
        set_={"count": OrderRateBucket.count+1}, where=OrderRateBucket.count < limit).returning(OrderRateBucket.count))
    allowed = result.scalar_one_or_none()
    await db.commit()  # Failed authentication must not roll back the rate counter.
    if allowed is None:
        raise HTTPException(429, "查询较频繁，请稍后重试", headers={"Retry-After": str(seconds)})


def captcha_image(answer):
    image = Image.new("RGB", (210, 70), "#edf3ef")
    draw = ImageDraw.Draw(image)
    for _ in range(12):
        draw.line([(secrets.randbelow(210),secrets.randbelow(70)),(secrets.randbelow(210),secrets.randbelow(70))], fill="#b6cec0", width=1)
    font = ImageFont.load_default(size=34)
    for index, char in enumerate(answer):
        draw.text((17+index*37, 13+secrets.randbelow(8)), char, font=font, fill="#254b3a")
    for _ in range(90):
        draw.point((secrets.randbelow(210), secrets.randbelow(70)),fill="#7b9d8a")
    output=io.BytesIO();image.save(output,format="PNG")
    return "data:image/png;base64,"+base64.b64encode(output.getvalue()).decode()


async def challenge(db, request):
    await rate(db,"captcha",client_ip(request) or "unknown",30)
    code="".join(secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(5))
    challenge_id=secrets.token_hex(16)
    expiry=now()+timedelta(minutes=2)
    db.add(OrderChallenge(id=challenge_id,answer_hash=digest("captcha",challenge_id+code),client_hash=client_hash(request),expires_at=expiry))
    await db.commit()
    return {"id":challenge_id,"image":captcha_image(code),"expires_at":expiry}


async def consume_challenge(db, request, challenge_id, answer):
    result = await db.execute(update(OrderChallenge).where(OrderChallenge.id==challenge_id,
        OrderChallenge.consumed.is_(False),OrderChallenge.expires_at>now(),OrderChallenge.client_hash==client_hash(request))
        .values(consumed=True).returning(OrderChallenge.answer_hash))
    expected=result.scalar_one_or_none()
    await db.commit()  # Consume even a wrong answer; replay cannot get another suffix attempt.
    return expected is not None and hmac.compare_digest(expected,digest("captcha",challenge_id+answer.upper().strip()))


class ChangeSignals:
    """Bounded notifications for the supported single-worker deployment; no DB connections while waiting."""
    def __init__(self):
        self.events=OrderedDict()
        self.waiters=0

    def event(self, order_id):
        if order_id not in self.events:
            if len(self.events)>=1024:
                _, old=self.events.popitem(last=False);old.set()
            self.events[order_id]=asyncio.Event()
        self.events.move_to_end(order_id)
        return self.events[order_id]

    def notify(self, order_id):
        old=self.events.pop(order_id,None)
        if old:old.set()

    async def wait(self, event, seconds):
        if self.waiters>=160:
            raise HTTPException(503,'当前查询较多，请稍后重试',headers={'Retry-After':'5'})
        self.waiters+=1
        try:
            try:await asyncio.wait_for(event.wait(),seconds)
            except asyncio.TimeoutError:pass
        finally:self.waiters-=1


signals=ChangeSignals()
