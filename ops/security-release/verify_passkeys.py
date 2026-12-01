"""Disposable QA probe using actual P-256 WebAuthn registration and assertions."""
import asyncio
import hashlib
import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import update
from webauthn.helpers import bytes_to_base64url as encode

from app.config import settings
from app.database import SessionLocal, engine
from app.models import LoginChallenge
from app.services import mfa
from app.services.login_security import digest

ORIGIN = "https://platformharness.ltd"
RP_HASH = hashlib.sha256(b"platformharness.ltd").digest()
LOGIN = "/auth/passkeys"
MANAGE = "/user/security/passkeys"
MFA = "/user/security/mfa"


def client_data(operation, challenge, origin=ORIGIN, cross_origin=False):
    return json.dumps({"type": "webauthn." + operation, "challenge": challenge, "origin": origin,
                       "crossOrigin": cross_origin}, separators=(",", ":")).encode()


class Authenticator:
    def __init__(self, user_handle):
        self.private = ec.generate_private_key(ec.SECP256R1())
        self.credential_id = secrets.token_bytes(32)
        self.user_handle = user_handle

    def credential(self, **response):
        identifier = encode(self.credential_id)
        return {"id": identifier, "rawId": identifier, "type": "public-key", "response": response}

    def registration(self, challenge):
        public = self.private.public_key().public_numbers()
        public_cose = cbor2.dumps({1: 2, 3: -7, -1: 1,
                                  -2: public.x.to_bytes(32, "big"), -3: public.y.to_bytes(32, "big")})
        auth_data = RP_HASH + b"\x45" + bytes(4) + bytes(16) + len(self.credential_id).to_bytes(2, "big")
        attestation = {"fmt": "none", "attStmt": {}, "authData": auth_data + self.credential_id + public_cose}
        return self.credential(clientDataJSON=encode(client_data("create", challenge)),
                               attestationObject=encode(cbor2.dumps(attestation)))

    def assertion(self, challenge, *, origin=ORIGIN, cross_origin=False, verified=True, count=0):
        payload = client_data("get", challenge, origin, cross_origin)
        auth_data = RP_HASH + bytes([5 if verified else 1]) + count.to_bytes(4, "big")
        signature = self.private.sign(auth_data + hashlib.sha256(payload).digest(), ec.ECDSA(hashes.SHA256()))
        return self.credential(clientDataJSON=encode(payload), authenticatorData=encode(auth_data),
                               signature=encode(signature), userHandle=self.user_handle)


async def set_captcha(challenge):
    async with SessionLocal() as db:
        await db.execute(update(LoginChallenge).where(LoginChallenge.id == challenge)
                         .values(answer_hash=digest("login-answer", challenge + "A2B3C")))
        await db.commit()
    await engine.dispose()


def main():
    assert settings.SUPERADMIN_USERNAME == "security_qa_owner"
    postgres = "@pg:" in settings.DATABASE_URL
    base = "http://web:8081" if postgres else "http://127.0.0.1:8911"
    assert postgres or settings.DATABASE_URL == "sqlite+aiosqlite:///./passkey-qa.sqlite3"
    password = settings.SUPERADMIN_PASSWORD

    def call(path, body=None, token=None, expected=200, origin=ORIGIN, host="platformharness.ltd"):
        headers = {"Host": host, "Origin": origin, "User-Agent": "Harness passkey acceptance"}
        if token:
            headers["Authorization"] = "Bearer " + token
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = Request(base + "/api/v1" + path, data=data, headers=headers)
        try:
            result = build_opener(ProxyHandler({})).open(request, timeout=10)
        except HTTPError as error:
            result = error
        with result:
            assert result.status == expected, (path, result.status, expected)
            raw = result.read()
            return json.loads(raw) if raw else None

    def password_login(expected):
        challenge = call("/auth/challenge", {})["id"]
        asyncio.run(set_captcha(challenge))
        return call("/auth/login", {"account": settings.SUPERADMIN_USERNAME, "password": password,
                                    "challenge_id": challenge, "captcha": "A2B3C"}, expected=expected)

    auth = password_login(200)["access_token"]
    call(MANAGE, expected=401)
    assert call(MANAGE, token=auth)["items"] == []
    setup = call(MFA + "/setup", {"password": password}, token=auth)
    step = int(mfa.now().timestamp()) // 30
    recovery = call(MFA + "/confirm", {"code": mfa.code_at(setup["secret"], step - 1)}, token=auth)["recovery_codes"]
    password_login(409)
    call(MANAGE + "/options", {"password": password}, token=auth, expected=400)
    options = call(MANAGE + "/options", {"password": password, "code": recovery[0]}, token=auth)
    public_key = options["public_key"]
    assert public_key["rp"]["id"] == "platformharness.ltd" and public_key["authenticatorSelection"]["residentKey"] == "required"
    authenticator = Authenticator(public_key["user"]["id"])
    challenge = options["challenge"]
    registration = {"challenge": challenge, "credential": authenticator.registration(challenge), "label": "QA"}
    result = call(MANAGE + "/register", registration, token=auth, expected=201)
    call(MANAGE + "/register", registration, token=auth, expected=400)
    call(LOGIN + "/options", {}, expected=403, origin="https://test.platformharness.ltd", host="test.platformharness.ltd")

    def assertion(*, www=False, **kwargs):
        host = "www.platformharness.ltd" if www else "platformharness.ltd"
        origin = "https://" + host
        options = call(LOGIN + "/options", {}, origin=origin, host=host)
        assert not options["public_key"].get("allowCredentials")
        challenge = options["challenge"]
        proof = authenticator.assertion(challenge, origin=kwargs.pop("origin", origin), **kwargs)
        return {"challenge": challenge, "credential": proof}

    call(LOGIN + "/verify", assertion(verified=False), expected=401)
    call(LOGIN + "/verify", assertion(origin="https://test.platformharness.ltd"), expected=401)
    call(LOGIN + "/verify", assertion(cross_origin=True), expected=401)
    proof = assertion()
    if postgres:
        def concurrent_verify(_):
            try:
                call(LOGIN + "/verify", proof)
                return 200
            except AssertionError as error:
                return error.args[0][1]

        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(concurrent_verify, range(2))) == [200, 400]
    else:
        call(LOGIN + "/verify", proof)
        call(LOGIN + "/verify", proof, expected=400)
    www = "https://www.platformharness.ltd"
    assert call(LOGIN + "/verify", assertion(www=True), origin=www, host="www.platformharness.ltd")["access_token"]
    assert call(MANAGE, token=auth)["items"][0]["last_used_at"]
    call(MANAGE + f"/{result['id']}/remove", {"password": password, "code": recovery[1]}, token=auth, expected=204)
    call(LOGIN + "/verify", assertion(), expected=401)
    assert call(MANAGE, token=auth)["items"] == []
    assert not call(MFA + "/disable", {"password": password, "code": recovery[2]}, token=auth)["enabled"]
    print("Passkey enrollment, passwordless sign-in, origin and user verification, replay, removal and TOTP fallback passed", flush=True)


if __name__ == "__main__":
    main()
