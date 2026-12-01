"""Authenticator interoperability, encrypted secrets, and one-use recovery codes."""
import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode

from ..models import AccountMfaLogin
from .login_security import digest as login_digest
from .order_security import digest, seal, unseal


def now():
    return datetime.now(timezone.utc)


def utc(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii")


def setup_uri(username, secret):
    issuer = "PlatformHarness"
    query = urlencode({"secret": secret, "issuer": issuer, "algorithm": "SHA1", "digits": 6, "period": 30})
    return f"otpauth://totp/{issuer}:{quote(username, safe='')}?{query}"


def store_secret(uid, secret):
    return seal(secret, f"account-mfa:{uid}")


def code_at(secret, step):
    mac = hmac.digest(base64.b32decode(secret), step.to_bytes(8, "big"), "sha1")
    offset = mac[-1] & 15
    number = int.from_bytes(mac[offset:offset + 4], "big") & 0x7fffffff
    return f"{number % 1_000_000:06d}"


def valid_step(secret, code, after=-1):
    if not re.fullmatch(r"[0-9]{6}", code):
        return None
    current = int(now().timestamp()) // 30
    for step in (current, current - 1, current + 1):
        if step > after and hmac.compare_digest(code, code_at(secret, step)):
            return step
    return None


def recovery_digest(uid, code):
    return digest("account-mfa-recovery", f"{uid}:{code}")


def new_recovery_codes(uid):
    plain = ["-".join([raw[:6], raw[6:12], raw[12:]]) for raw in (secrets.token_hex(9).upper() for _ in range(10))]
    return plain, [recovery_digest(uid, code.replace("-", "")) for code in plain]


def consume_factor(setting, code):
    answer = code.strip()
    if re.fullmatch(r"[0-9]{6}", answer):
        step = valid_step(unseal(setting.secret, f"account-mfa:{setting.uid}"), answer, setting.last_step)
        if step is None:
            return False
        setting.last_step = step
        return True
    recovery = answer.replace("-", "").upper()
    if not re.fullmatch(r"[0-9A-F]{18}", recovery):
        return False
    candidate = recovery_digest(setting.uid, recovery)
    previous = setting.recovery or []
    remaining = [value for value in previous if not hmac.compare_digest(value, candidate)]
    if len(remaining) == len(previous):
        return False
    setting.recovery = remaining
    return True


def token_id(token):
    return hashlib.sha256(token.encode()).hexdigest()


def client_binding(ip, ua):
    return login_digest("account-mfa-client", f"{ip or ''}|{(ua or '')[:512]}")


def password_version(user):
    return login_digest("account-mfa-password", user.password_hash)


async def create_login(db, user, ip, ua):
    token = secrets.token_urlsafe(32)
    db.add(AccountMfaLogin(id=token_id(token), uid=user.uid, password_version=password_version(user),
                           client=client_binding(ip, ua), expires_at=now() + timedelta(minutes=5)))
    await db.commit()
    return token


def valid_login(challenge, ip, ua):
    return bool(challenge and utc(challenge.expires_at) > now() and
                hmac.compare_digest(challenge.client, client_binding(ip, ua)))
