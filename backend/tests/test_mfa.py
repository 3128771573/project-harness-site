import base64
from datetime import timedelta

from tests.test_api import PASSWORD, client, database, headers, login, login_response  # noqa: F401

from app.config import settings
from app.models import AccountMfa
from app.services import mfa

PATH = "/api/v1/user/security/mfa"
VERIFY = "/api/v1/auth/login/second-factor"


def test_totp_vector(monkeypatch):
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert mfa.code_at(secret, 59 // 30) == "287082"


async def test_mfa_enrollment_login_recovery_and_disable(client, database, monkeypatch):
    monkeypatch.setattr(settings, "ORDER_DATA_KEY", base64.b64encode(b"q" * 32).decode())
    current = mfa.now()
    monkeypatch.setattr(mfa, "now", lambda: current)
    auth = await login(client, "member")
    other = await login(client, "member")
    mine = headers(auth)
    assert (await client.get(PATH, headers=mine)).json()["enabled"] is False
    setup = await client.post(PATH + "/setup", headers=mine, json={"password": PASSWORD})
    assert setup.status_code == 200
    assert setup.headers["Cache-Control"] == "no-store"
    secret = setup.json()["secret"]
    assert setup.json()["uri"].startswith("otpauth://totp/PlatformHarness:member?")
    initial = mfa.code_at(secret, int(current.timestamp()) // 30)
    assert (await client.post(PATH + "/confirm", headers=headers(other), json={"code": initial})).status_code == 409
    enabled = await client.post(PATH + "/confirm", headers=mine, json={"code": initial})
    assert enabled.status_code == 200, enabled.text
    codes = enabled.json()["recovery_codes"]
    assert len(set(codes)) == 10
    assert (await client.get(PATH, headers=headers(other))).status_code == 401
    visible = await client.get(PATH, headers=mine)
    assert visible.json() == {"enabled": True, "recovery_remaining": 10}
    async with database() as db:
        record = await db.get(AccountMfa, auth["user"]["uid"])
        assert secret.encode() not in record.secret
        assert not any(code in record.recovery for code in codes)

    async def ticket():
        result = await login_response(client, {"account": "member", "password": PASSWORD})
        assert result.status_code == 409 and "access_token" not in result.json()
        return result.json()["detail"]["challenge"]

    challenge = await ticket()
    assert (await client.post(VERIFY, json={"challenge": challenge, "code": initial})).status_code == 401
    current += timedelta(seconds=30)
    code = mfa.code_at(secret, int(current.timestamp()) // 30)
    assert (await client.post(VERIFY, headers={"user-agent": "Different browser"},
                              json={"challenge": challenge, "code": code})).status_code == 400
    assert (await client.post(VERIFY, json={"challenge": challenge, "code": code})).status_code == 200
    assert (await client.post(VERIFY, json={"challenge": challenge, "code": code})).status_code == 400

    recovery_ticket = await ticket()
    assert (await client.post(VERIFY, json={"challenge": recovery_ticket, "code": codes[0]})).status_code == 200
    assert (await client.post(VERIFY, json={"challenge": await ticket(), "code": codes[0]})).status_code == 401
    assert (await client.get(PATH, headers=mine)).json()["recovery_remaining"] == 9
    disabled = await client.post(PATH + "/disable", headers=mine, json={"password": PASSWORD, "code": codes[1]})
    assert disabled.json() == {"enabled": False, "recovery_remaining": 0}
    await login(client, "member")
