"""Runs exclusively inside the disposable PostgreSQL candidate environment."""
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from importlib.util import spec_from_file_location, module_from_spec

from sqlalchemy import update

from app.config import settings
from app.database import SessionLocal
from app.models import LoginChallenge
from app.services.login_security import digest

spec = spec_from_file_location("verify", "/tmp/verify-security.py")
verify = module_from_spec(spec)
spec.loader.exec_module(verify)
base = "http://web:8081"
owner = {"account": settings.SUPERADMIN_USERNAME, "password": settings.SUPERADMIN_PASSWORD}
answer = "A2B3C"


async def prepare(ids):
    async with SessionLocal() as db:
        for key in ids:
            await db.execute(update(LoginChallenge).where(LoginChallenge.id == key).values(answer_hash=digest("login-answer", key + answer)))
        await db.commit()


def challenge():
    status, _, body = verify.request(base, path="/api/v1/auth/challenge", body={})
    assert status == 200, status
    return json.loads(body)["id"]


def login(payload):
    return verify.request(base, path="/api/v1/auth/login", body=payload)


first, valid, *concurrent = [challenge() for _ in range(13)]
asyncio.run(prepare([first, valid, *concurrent]))
assert login(owner)[0] == 422
assert login({**owner, "challenge_id": first, "captcha": "WRONG"})[0] == 400
assert login({**owner, "challenge_id": first, "captcha": answer})[0] == 400
status, _, raw = login({**owner, "challenge_id": valid, "captcha": answer})
assert status == 200, status
from urllib.request import Request, urlopen
with urlopen(Request(base + "/api/v1/admin/roles", headers={"Authorization": "Bearer " + json.loads(raw)["access_token"]}), timeout=8) as response:
    roles = {r["name"]: {p["code"] for p in r["permissions"]} for r in json.load(response)}
assert roles == {
    "user": {"account:self"},
    "admin": {"account:self", "admin:access"},
    "super_admin": {"account:self", "admin:access", "site:manage", "records:manage"},
}


def invalid_password(key):
    return login({**owner, "password": "incorrect", "challenge_id": key, "captcha": answer})[0]


with ThreadPoolExecutor(max_workers=5) as executor:
    statuses = sorted(executor.map(invalid_password, concurrent))
assert statuses == [401] * 10 + [429], statuses
print("PostgreSQL login challenge, one-use verification, permission catalog and concurrent failure limit passed", flush=True)
