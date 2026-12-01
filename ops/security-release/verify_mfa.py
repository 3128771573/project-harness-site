"""Verify real PostgreSQL enrollment, login and one-use codes in the disposable candidate."""
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from urllib.request import Request, urlopen

from sqlalchemy import update

from app.config import settings
from app.database import SessionLocal, engine
from app.models import LoginChallenge
from app.services import mfa
from app.services.login_security import digest

assert settings.SUPERADMIN_USERNAME == "security_qa_owner" and "@pg:" in settings.DATABASE_URL
spec = spec_from_file_location("verify", "/tmp/verify-security.py")
verify = module_from_spec(spec)
spec.loader.exec_module(verify)
base = "http://web:8081"
auth = "/api/v1/auth"
account = "/api/v1/user/security/mfa"
answer = "A2B3C"


async def set_fixture_answer(key):
    async with SessionLocal() as db:
        await db.execute(update(LoginChallenge).where(LoginChallenge.id == key)
                         .values(answer_hash=digest("login-answer", key + answer)))
        await db.commit()
    await engine.dispose()


def password_login(expected):
    status, _, data = verify.request(base, path=auth + "/challenge", body={})
    assert status == 200, status
    key = json.loads(data)["id"]
    asyncio.run(set_fixture_answer(key))
    status, _, data = verify.request(base, path=auth + "/login", body={
        "account": settings.SUPERADMIN_USERNAME, "password": settings.SUPERADMIN_PASSWORD,
        "challenge_id": key, "captcha": answer,
    })
    assert status == expected, status
    return json.loads(data)


def authenticated(path, payload=None):
    headers = {"Authorization": "Bearer " + bearer}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    data = None if payload is None else json.dumps(payload).encode()
    request = Request(base + account + path, data=data, headers=headers)
    with urlopen(request, timeout=10) as result:
        assert result.headers["Cache-Control"] == "no-store"
        return json.load(result)


def complete(challenge, code):
    return verify.request(base, path=auth + "/login/second-factor", body={"challenge": challenge, "code": code})[0]


bearer = password_login(200)["access_token"]
assert authenticated("") == {"enabled": False, "recovery_remaining": 0}
setup = authenticated("/setup", {"password": settings.SUPERADMIN_PASSWORD})
assert setup["uri"].startswith("otpauth://totp/PlatformHarness:")
step = int(mfa.now().timestamp()) // 30
enabled = authenticated("/confirm", {"code": mfa.code_at(setup["secret"], step - 1)})
assert enabled["enabled"] and len(set(enabled["recovery_codes"])) == 10
login = password_login(409)
assert "access_token" not in login and login["detail"]["code"] == "mfa_required"
ticket = login["detail"]["challenge"]
token = mfa.code_at(setup["secret"], int(mfa.now().timestamp()) // 30)
with ThreadPoolExecutor(max_workers=2) as pool:
    assert sorted(pool.map(lambda _: complete(ticket, token), range(2))) == [200, 400]
recovery = enabled["recovery_codes"]
assert complete(password_login(409)["detail"]["challenge"], recovery[0]) == 200
assert complete(password_login(409)["detail"]["challenge"], recovery[0]) == 401
assert authenticated("")["recovery_remaining"] == 9
assert not authenticated("/disable", {"password": settings.SUPERADMIN_PASSWORD, "code": recovery[1]})["enabled"]
password_login(200)
print("PostgreSQL authenticator enrollment, concurrent one-use verification, recovery and disable passed", flush=True)
