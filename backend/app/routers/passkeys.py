"""Discoverable WebAuthn passkeys on the main site."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from webauthn import (
    base64url_to_bytes,
    generate_authentication_options,
    generate_registration_options,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import bytes_to_base64url, options_to_json_dict, parse_client_data_json
from webauthn.helpers.cose import COSEAlgorithmIdentifier
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from ..database import get_db
from ..deps import get_current_user
from ..models import AccountMfa, AccountPasskey, MaintenanceRule, PasskeyChallenge, User
from ..schemas import Token
from ..services import mfa, sessions
from ..services.audit import record_audit
from ..services.login_security import check_failures, digest, lock_limits
from ..services.loginlog import record_login
from ..services.visitlog import parse_client
from .auth import complete_login
from .mfa import lock_current, reject_factor
from .session_security import confirm_password

router = APIRouter(tags=["passkeys"])
MANAGE = "/user/security/passkeys"
LOGIN = "/auth/passkeys"
RP_ID = "platformharness.ltd"
ORIGINS = {f"https://{RP_ID}", f"https://www.{RP_ID}"}
MAX_KEYS = 10
NO_STORE = {"Cache-Control": "no-store"}
ALGORITHMS = [COSEAlgorithmIdentifier.ECDSA_SHA_256, COSEAlgorithmIdentifier.RSASSA_PKCS1_v1_5_SHA_256]
ID = Annotated[str, Field(min_length=2, max_length=1364, pattern=r"^[A-Za-z0-9_-]+$")]
CLIENT_DATA = Annotated[str, Field(min_length=2, max_length=4096, pattern=r"^[A-Za-z0-9_-]+$")]
ASSERTION_DATA = Annotated[str, Field(min_length=2, max_length=2048, pattern=r"^[A-Za-z0-9_-]+$")]


class Reauthentication(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    code: str = Field(default="", max_length=32)


class Ceremony(BaseModel):
    challenge: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class RegistrationData(BaseModel):
    clientDataJSON: CLIENT_DATA
    attestationObject: str = Field(min_length=2, max_length=24000, pattern=r"^[A-Za-z0-9_-]+$")


class AssertionData(BaseModel):
    clientDataJSON: CLIENT_DATA
    authenticatorData: ASSERTION_DATA
    signature: ASSERTION_DATA
    userHandle: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class Credential(BaseModel):
    id: ID
    rawId: ID
    type: Literal["public-key"]


class RegistrationCredential(Credential):
    response: RegistrationData


class AssertionCredential(Credential):
    response: AssertionData


class Registration(Ceremony):
    label: str = Field(default="", max_length=60)
    credential: RegistrationCredential


class Assertion(Ceremony):
    credential: AssertionCredential


def browser_context(request):
    origin = request.headers.get("origin")
    if origin not in ORIGINS or origin != "https://" + request.headers.get("host", ""):
        raise HTTPException(403, "请在主站 HTTPS 页面使用通行密钥", headers=NO_STORE)
    ip, ua = parse_client(request)
    ua = (ua or "")[:512]
    binding = digest("passkey-client", f"{origin}|{ip or ''}|{ua}")
    return origin, ip, ua, binding


def user_handle(user):
    return hashlib.sha256(user.uid.encode()).digest()


def security_version(user, factor):
    secret = factor.secret if factor and factor.secret else b""
    return digest("passkey-enrollment", f"{mfa.password_version(user)}:{secret.hex()}")


def key_summary(key):
    return {"id": key.id, "label": key.label, "created_at": sessions.utc(key.created_at),
            "last_used_at": sessions.utc(key.last_used_at)}


async def authorize_change(db, user, payload, request):
    await confirm_password(db, user, payload.password, request)
    factor = await db.get(AccountMfa, user.uid)
    if factor and factor.secret and not mfa.consume_factor(factor, payload.code):
        await reject_factor(db, user, request, "验证器动态码或恢复码无效")
    return factor


def issue(db, options, source, binding, session_id=None, version=None):
    challenge = bytes_to_base64url(options.challenge)
    now = sessions.now()
    db.add(PasskeyChallenge(id=challenge, source=source, client=binding, session_id=session_id,
                            security_version=version, created_at=now, expires_at=now + timedelta(minutes=3)))
    return {"challenge": challenge, "public_key": options_to_json_dict(options)}


async def consume(db, challenge, binding, session_id=None):
    result = await db.execute(update(PasskeyChallenge).where(
        PasskeyChallenge.id == challenge, PasskeyChallenge.client == binding,
        PasskeyChallenge.session_id == session_id, PasskeyChallenge.expires_at > sessions.now(),
        PasskeyChallenge.consumed.is_(False),
    ).values(consumed=True).returning(PasskeyChallenge.id, PasskeyChallenge.security_version))
    claimed = result.one_or_none()
    if not claimed:
        raise HTTPException(400, "通行密钥请求已失效，请重试", headers=NO_STORE)
    return claimed.security_version


def same_origin_client_data(credential):
    client_data = parse_client_data_json(base64url_to_bytes(credential.response.clientDataJSON))
    if client_data.cross_origin:
        raise ValueError("Cross-origin WebAuthn is disabled")


@router.get(MANAGE)
async def list_passkeys(response: Response, db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    response.headers.update(NO_STORE)
    keys = (await db.scalars(select(AccountPasskey).where(AccountPasskey.uid == user.uid)
                             .order_by(AccountPasskey.created_at.desc()))).all()
    factor = await db.get(AccountMfa, user.uid)
    return {"items": [key_summary(key) for key in keys], "requires_code": bool(factor and factor.secret),
            "max_keys": MAX_KEYS}


@router.post(MANAGE + "/options")
async def registration_options(payload: Reauthentication, request: Request, response: Response,
                               db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    _, _, _, binding = browser_context(request)
    user = await lock_current(db, user, request)
    keys = (await db.scalars(select(AccountPasskey.credential_id).where(AccountPasskey.uid == user.uid))).all()
    if len(keys) >= MAX_KEYS:
        raise HTTPException(409, "通行密钥已达上限，请先移除一个")
    factor = await authorize_change(db, user, payload, request)
    session_id = request.state.session_id
    options = generate_registration_options(
        rp_id=RP_ID, rp_name="PlatformHarness", user_id=user_handle(user), user_name=user.username,
        user_display_name=user.nickname or user.username, challenge=secrets.token_bytes(32), timeout=120000,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED, require_resident_key=True,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[PublicKeyCredentialDescriptor(id=key) for key in keys],
        supported_pub_key_algs=ALGORITHMS,
    )
    await db.execute(update(PasskeyChallenge).where(PasskeyChallenge.session_id == session_id,
                                                   PasskeyChallenge.consumed.is_(False)).values(consumed=True))
    result = issue(db, options, digest("passkey-setup", user.uid), binding, session_id, security_version(user, factor))
    await db.commit()
    response.headers.update(NO_STORE)
    return result


@router.post(MANAGE + "/register", status_code=201)
async def register(payload: Registration, request: Request, response: Response,
                   db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    origin, ip, _, binding = browser_context(request)
    user = await lock_current(db, user, request)
    version = await consume(db, payload.challenge, binding, request.state.session_id)
    factor = await db.get(AccountMfa, user.uid)
    if version != security_version(user, factor):
        await db.commit()
        raise HTTPException(409, "账号验证设置已变更，请重新添加")
    deploying = await db.scalar(select(MaintenanceRule.enabled).where(MaintenanceRule.key == "deployment"))
    if deploying:
        raise HTTPException(503, "网站正在更新，请稍后再添加通行密钥")
    try:
        same_origin_client_data(payload.credential)
        verified = verify_registration_response(
            credential=payload.credential.model_dump(), expected_challenge=base64url_to_bytes(payload.challenge),
            expected_origin=origin, expected_rp_id=RP_ID, require_user_verification=True,
            supported_pub_key_algs=ALGORITHMS,
        )
    except (WebAuthnException, TypeError, ValueError):
        await db.commit()
        raise HTTPException(400, "通行密钥未能通过验证，请重新添加") from None
    key = AccountPasskey(uid=user.uid, credential_id=verified.credential_id,
                         public_key=verified.credential_public_key, sign_count=verified.sign_count,
                         label=payload.label.strip() or "通行密钥")
    count = await db.scalar(select(func.count()).select_from(AccountPasskey).where(AccountPasskey.uid == user.uid))
    if count >= MAX_KEYS:
        await db.commit()
        raise HTTPException(409, "通行密钥已达上限，请先移除一个")
    try:
        async with db.begin_nested():
            db.add(key)
            await db.flush()
    except IntegrityError:
        await db.commit()
        raise HTTPException(409, "此通行密钥已添加，请使用另一把") from None
    await record_audit(db, actor=user, action="security.passkey_added", resource="account_passkeys",
                       target_uid=user.uid, ip=ip)
    await db.commit()
    response.headers.update(NO_STORE)
    return key_summary(key)


@router.post(MANAGE + "/{key_id}/remove", status_code=204)
async def remove(key_id: UUID, payload: Reauthentication, request: Request, response: Response,
                 db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    _, ip, _, _ = browser_context(request)
    user = await lock_current(db, user, request)
    key = await db.get(AccountPasskey, str(key_id))
    if not key or key.uid != user.uid:
        raise HTTPException(404, "通行密钥不存在")
    await authorize_change(db, user, payload, request)
    await db.delete(key)
    await record_audit(db, actor=user, action="security.passkey_removed", resource="account_passkeys",
                       target_uid=user.uid, ip=ip)
    await db.commit()
    response.headers.update(NO_STORE)


@router.post(LOGIN + "/options")
async def authentication_options(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    _, ip, _, binding = browser_context(request)
    source = digest("passkey-source", ip or "unknown")
    await lock_limits(db, "passkey-options:" + source)
    cutoff = sessions.now() - timedelta(minutes=1)
    count = await db.scalar(select(func.count()).select_from(PasskeyChallenge).where(
        PasskeyChallenge.source == source, PasskeyChallenge.created_at > cutoff))
    if count >= 15:
        raise HTTPException(429, "通行密钥请求过多，请稍后重试", headers={**NO_STORE, "Retry-After": "60"})
    options = generate_authentication_options(rp_id=RP_ID, challenge=secrets.token_bytes(32), timeout=120000,
                                               user_verification=UserVerificationRequirement.REQUIRED)
    result = issue(db, options, source, binding)
    await db.commit()
    response.headers.update(NO_STORE)
    return result


@router.post(LOGIN + "/verify", response_model=Token)
async def authenticate(payload: Assertion, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    origin, ip, ua, binding = browser_context(request)
    await consume(db, payload.challenge, binding)
    # Burn the challenge before parsing a client assertion, including failures.
    await db.commit()
    try:
        credential_id = base64url_to_bytes(payload.credential.rawId)
    except ValueError:
        credential_id = b""
    found = await db.scalar(select(AccountPasskey).where(AccountPasskey.credential_id == credential_id))
    user = await db.get(User, found.uid) if found else None
    await check_failures(db, user.username.lower() if user else "", ip, user)
    if user:
        user = await sessions.lock_user(db, user.uid)
        found = await db.get(AccountPasskey, found.id, populate_existing=True)
    try:
        if not user or not user.is_active or not found:
            raise ValueError("Passkey is unavailable")
        if not hmac.compare_digest(base64url_to_bytes(payload.credential.response.userHandle), user_handle(user)):
            raise ValueError("Unexpected user handle")
        same_origin_client_data(payload.credential)
        verified = verify_authentication_response(
            credential=payload.credential.model_dump(), expected_challenge=base64url_to_bytes(payload.challenge),
            expected_origin=origin, expected_rp_id=RP_ID, credential_public_key=found.public_key,
            credential_current_sign_count=found.sign_count, require_user_verification=True,
        )
    except (WebAuthnException, TypeError, ValueError):
        await record_login(db, uid=user.uid if user else None, email=user.username if user else None,
                           ip=ip, user_agent=ua, success=False, reason="通行密钥验证失败")
        raise HTTPException(401, "通行密钥验证失败，请重试或使用密码登录", headers=NO_STORE) from None
    found.sign_count = verified.new_sign_count
    found.last_used_at = sessions.now()
    response.headers.update(NO_STORE)
    return await complete_login(db, user, user.username.lower(), ip, ua, request)
