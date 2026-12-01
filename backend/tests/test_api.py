"""私有账号回归测试；隔离 SQLite 测试库，不连接或清空线上数据库。"""
import os
from datetime import datetime, timedelta, timezone

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["JWT_SECRET"] = "isolated-test-secret"

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.main import app
from app.database import get_db
from app.models import AppSetting, AuditLog, Base, LoginLog, Role, User
from app.security import hash_password
from app.config import settings
from app.bootstrap import ensure_superadmin
import app.middleware as middleware
from app.services import login_security
from app.services.permissions import seed_permissions

PASSWORD = "TestPass123!"
PASSWORD_HASH = hash_password(PASSWORD)
CAPTCHA = "A2B3C"


@pytest.fixture
async def database(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        db.add_all([Role(name=name) for name in ["user", "admin", "super_admin"]])
        await db.flush()
        await seed_permissions(db)
        await db.commit()
    monkeypatch.setattr(login_security, "new_answer", lambda: CAPTCHA)
    monkeypatch.setattr(middleware, "SessionLocal", factory)
    import app.maintenance_middleware as maintenance_middleware
    monkeypatch.setattr(maintenance_middleware, "SessionLocal", factory)
    yield factory
    await engine.dispose()


@pytest.fixture
async def client(database):
    async with database() as db:
        roles = {r.name: r.id for r in (await db.execute(select(Role))).scalars()}
        for username, role in [("owner", "super_admin"), ("manager", "admin"), ("member", "user")]:
            db.add(User(username=username, email=f"{username}@example.com", role_id=roles[role],
                        password_hash=PASSWORD_HASH, password_changed_at=datetime.now(timezone.utc)))
        await db.commit()

    async def override_db():
        async with database() as db:
            yield db
    app.dependency_overrides[get_db] = override_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as value:
        yield value
    app.dependency_overrides.clear()


async def login(client, account="owner", password=PASSWORD):
    response = await login_response(client, {"account": account, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


async def login_response(client, credentials, **kwargs):
    challenge = await client.post("/api/v1/auth/challenge", **kwargs)
    assert challenge.status_code == 200, challenge.text
    return await client.post("/api/v1/auth/login", json={
        **credentials, "challenge_id": challenge.json()["id"], "captcha": CAPTCHA,
    }, **kwargs)


async def test_login_requires_single_use_challenge(client):
    credentials = {"account": "member", "password": PASSWORD}
    assert (await client.post("/api/v1/auth/login", json=credentials)).status_code == 422
    challenge = await client.post("/api/v1/auth/challenge")
    assert challenge.headers["cache-control"] == "no-store"
    assert challenge.json()["image"].startswith("data:image/png;base64,")
    payload = {**credentials, "challenge_id": challenge.json()["id"], "captcha": CAPTCHA}
    assert (await client.post("/api/v1/auth/login", json={**payload, "captcha": "WRONG"})).status_code == 400
    assert (await client.post("/api/v1/auth/login", json=payload)).status_code == 400
    assert (await login_response(client, credentials)).status_code == 200

def headers(session):
    return {"Authorization": f"Bearer {session['access_token']}"}


async def test_health(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    from app.main import VERSION
    assert response.json()["version"] == VERSION


@pytest.mark.parametrize("method,path", [
    ("POST", "/auth/register"), ("POST", "/auth/send-code"), ("POST", "/auth/login-code"),
    ("POST", "/auth/forgot-password"), ("POST", "/auth/reset-password"),
    ("POST", "/ai/chat"), ("GET", "/ai/models"), ("GET", "/ai/history"),
    ("GET", "/admin/usage"), ("GET", "/admin/settings/ai"),
    ("PUT", "/admin/settings/ai"), ("POST", "/admin/settings/ai/test"), ("GET", "/iot/devices"),
])
async def test_removed_endpoints(client, method, path):
    response = await client.request(method, "/api/v1" + path, json={})
    assert response.status_code == 404, response.text


async def test_login_by_username_and_legacy_email(client):
    assert (await login(client, "MEMBER"))["user"]["username"] == "member"
    response = await login_response(client, {"email": "member@example.com", "password": PASSWORD})
    assert response.status_code == 200
    bad = await login_response(client, {"account": "member", "password": "wrong"})
    assert bad.status_code == 401 and bad.json()["detail"] == "账号或密码错误"


async def test_create_account_and_login_without_email(client, database):
    session = await login(client)
    response = await client.post("/api/v1/admin/users", headers=headers(session), json={
        "username": "New_User", "password": PASSWORD, "role": "user", "nickname": "新用户",
    })
    assert response.status_code == 201, response.text
    assert response.json()["email"] is None
    assert "password" not in response.text
    new_session = await login(client, "new_user")
    assert new_session["user"]["nickname"] == "新用户"
    assert (await client.get("/api/v1/admin/users", headers=headers(new_session))).status_code == 403
    async with database() as db:
        user = (await db.execute(select(User).where(User.username == "new_user"))).scalar_one()
        assert user.password_hash != PASSWORD
        audit = (await db.execute(select(AuditLog).where(AuditLog.action == "user.create"))).scalar_one()
        assert PASSWORD not in audit.detail


async def test_account_creation_permissions_and_conflicts(client):
    anonymous = await client.post("/api/v1/admin/users", json={"username": "test", "password": PASSWORD})
    assert anonymous.status_code == 401
    member = await login(client, "member")
    assert (await client.post("/api/v1/admin/users", headers=headers(member), json={"username": "test", "password": PASSWORD})).status_code == 403
    manager = await login(client, "manager")
    for role in ["admin", "super_admin"]:
        response = await client.post("/api/v1/admin/users", headers=headers(manager), json={"username": "test", "password": PASSWORD, "role": role})
        assert response.status_code == 403
    assert (await client.post("/api/v1/admin/users", headers=headers(manager), json={"username": "test", "password": PASSWORD})).status_code == 201
    owner = await login(client)
    assert (await client.post("/api/v1/admin/users", headers=headers(owner), json={"username": "MEMBER", "password": PASSWORD})).status_code == 409
    assert (await client.post("/api/v1/admin/users", headers=headers(owner), json={"username": "other", "email": "member@example.com", "password": PASSWORD})).status_code == 409
    assert (await client.post("/api/v1/admin/users", headers=headers(owner), json={"username": "badrole", "password": PASSWORD, "role": "root"})).status_code == 422
    assert (await client.post("/api/v1/admin/users", headers=headers(owner), json={"username": "weak", "password": "abcdefgh"})).status_code == 400
    assert (await client.post("/api/v1/admin/users", headers=headers(owner), json={"username": "long", "password": "Aa1" + "字" * 30})).status_code == 400
    assert (await client.post("/api/v1/admin/users", headers=headers(owner), json={"username": "new_admin", "password": PASSWORD, "role": "admin"})).status_code == 201


async def test_refresh_rotation_and_logout(client):
    session = await login(client)
    refreshed = await client.post("/api/v1/auth/refresh", json={"refresh_token": session["refresh_token"]})
    assert refreshed.status_code == 200
    assert (await client.post("/api/v1/auth/refresh", json={"refresh_token": session["refresh_token"]})).status_code == 401
    token = refreshed.json()["refresh_token"]
    assert (await client.post("/api/v1/auth/logout", json={"refresh_token": token})).status_code == 204
    assert (await client.post("/api/v1/auth/refresh", json={"refresh_token": token})).status_code == 401


async def test_admin_hierarchy_and_password_reset(client):
    owner = await login(client)
    manager = await login(client, "manager")
    member = await login(client, "member")
    uid = owner["user"]["uid"]
    for method, path, body in [
        ("PATCH", f"/users/{uid}/status", {"is_active": False}),
        ("PATCH", f"/users/{uid}/role", {"role": "user"}),
        ("POST", f"/users/{uid}/reset-password", {"new_password": "NewPass123!"}),
        ("DELETE", f"/tokens/user/{uid}", None),
    ]:
        assert (await client.request(method, "/api/v1/admin" + path, headers=headers(manager), json=body)).status_code == 403
    uid = member["user"]["uid"]
    assert (await client.patch(f"/api/v1/admin/users/{uid}/role", headers=headers(manager), json={"role": "admin"})).status_code == 403
    assert (await client.post(f"/api/v1/admin/users/{uid}/reset-password", headers=headers(manager), json={"new_password": "NewPass123!"})).status_code == 200
    assert (await client.get("/api/v1/user/profile", headers=headers(member))).status_code == 401
    assert (await client.post("/api/v1/auth/refresh", json={"refresh_token": member["refresh_token"]})).status_code == 401
    await login(client, "member", "NewPass123!")


async def test_change_password_invalidates_access_and_refresh(client):
    member = await login(client, "member")
    response = await client.put("/api/v1/user/password", headers=headers(member), json={"old_password": PASSWORD, "new_password": "Changed123!"})
    assert response.status_code == 200
    assert (await client.get("/api/v1/user/profile", headers=headers(member))).status_code == 401
    assert (await client.post("/api/v1/auth/refresh", json={"refresh_token": member["refresh_token"]})).status_code == 401
    await login(client, "member", "Changed123!")


async def test_site_information_permissions_and_persistence(client, database):
    response = await client.get("/api/v1/system/site")
    from app.services.settings import SITE_DEFAULTS
    assert set(response.json()) == set(SITE_DEFAULTS) | {"log_retention", "public_interactions_enabled"}
    assert response.json()["icp_number"] == ""
    manager = await login(client, "manager")
    data = {"site_name": "个人站点", "site_description": "个人自用", "icp_number": ""}
    assert (await client.put("/api/v1/admin/settings", headers=headers(manager), json=data)).status_code == 403
    owner = await login(client)
    assert (await client.put("/api/v1/admin/settings", headers=headers(owner), json=data)).status_code == 200
    assert (await client.get("/api/v1/system/site")).json() == {**SITE_DEFAULTS, **data, "log_retention":settings.log_retention, "public_interactions_enabled":False}
    async with database() as db:
        db.add(AppSetting(key="legacy.secret", value="never-public"))
        await db.commit()
    assert "never-public" not in (await client.get("/api/v1/system/site")).text


async def test_login_rate_limit(client, database):
    async with database() as db:
        db.add_all([LoginLog(email="member", success=False, created_time=datetime.now(timezone.utc)) for _ in range(10)])
        await db.commit()
    response = await login_response(client, {"account": "member@example.com", "password": PASSWORD})
    assert response.status_code == 429
    assert 1 <= int(response.headers["Retry-After"]) <= 900


async def test_disabled_account(client):
    member = await login(client, "member")
    owner = await login(client)
    uid = member["user"]["uid"]
    assert (await client.patch(f"/api/v1/admin/users/{uid}/status", headers=headers(owner), json={"is_active": False})).status_code == 200
    assert (await client.get("/api/v1/user/profile", headers=headers(member))).status_code == 403
    assert (await client.post("/api/v1/auth/refresh", json={"refresh_token": member["refresh_token"]})).status_code == 401


async def test_empty_database_bootstrap_only_once(database, monkeypatch):
    monkeypatch.setattr(settings, "SUPERADMIN_USERNAME", "first_admin")
    monkeypatch.setattr(settings, "SUPERADMIN_PASSWORD", PASSWORD)
    monkeypatch.setattr(settings, "SUPERADMIN_EMAIL", "")
    async with database() as db:
        await ensure_superadmin(db)
        await ensure_superadmin(db)
        users = (await db.execute(select(User))).scalars().all()
        assert len(users) == 1 and users[0].role.name == "super_admin"


async def test_bootstrap_has_no_default_account(database, monkeypatch):
    monkeypatch.setattr(settings, "SUPERADMIN_USERNAME", "")
    monkeypatch.setattr(settings, "SUPERADMIN_PASSWORD", "")
    async with database() as db:
        await ensure_superadmin(db)
        assert (await db.execute(select(func.count()).select_from(User))).scalar_one() == 0


async def test_retained_admin_and_personal_endpoints(client, monkeypatch):
    import app.routers.admin as admin_module
    monkeypatch.setattr(admin_module.monitor, "get_system_status", lambda: {
        "cpu": {"percent": 0}, "memory": {}, "disk": {}, "network": {},
        "system": {"uptime": "1天"}, "temps": [], "collected_at": datetime.now(timezone.utc),
    })
    owner = await login(client)
    for path in ["/stats", "/users", "/roles", "/system/status", "/audit-logs", "/login-logs", "/visits", "/settings", "/tokens"]:
        response = await client.get("/api/v1/admin" + path, headers=headers(owner))
        assert response.status_code == 200, (path, response.text)
    stats = (await client.get("/api/v1/admin/stats", headers=headers(owner))).json()
    assert set(stats) == {"total_users", "today_new_users", "active_users", "admin_users"}
    member = await login(client, "member")
    for path in ["/profile", "/sessions", "/login-logs"]:
        assert (await client.get("/api/v1/user" + path, headers=headers(member))).status_code == 200


async def test_session_ownership(client):
    owner = await login(client)
    member = await login(client, "member")
    owner_sessions = (await client.get("/api/v1/user/sessions", headers=headers(owner))).json()
    token_id = owner_sessions[0]["id"]
    assert (await client.delete(f"/api/v1/user/sessions/{token_id}", headers=headers(member))).status_code == 404
    manager = await login(client, "manager")
    assert (await client.delete(f"/api/v1/admin/tokens/{token_id}", headers=headers(manager))).status_code == 403
    assert (await client.delete("/api/v1/user/sessions", headers=headers(member))).status_code == 204
    assert (await client.post("/api/v1/auth/refresh", json={"refresh_token": member["refresh_token"]})).status_code == 401


async def test_log_cleanup_respects_retention(database):
    """400 天历史记录过期，近期记录保留。"""
    from app.models import VisitLog
    from app.services.cleanup import cleanup_once

    now = datetime.now(timezone.utc)
    old = now - timedelta(days=400)
    recent = now - timedelta(days=2)
    async with database() as db:
        db.add_all([
            VisitLog(ip="1.1.1.1", path="/old", method="GET", created_time=old),
            VisitLog(ip="2.2.2.2", path="/new", method="GET", created_time=recent),
            LoginLog(email="old@example.com", success=True, created_time=old),
            LoginLog(email="new@example.com", success=True, created_time=recent),
            AuditLog(actor_name="auditor", action="user.create", success=True, created_time=old),
            AuditLog(actor_name="auditor", action="user.update", success=True, created_time=recent),
        ])
        await db.commit()

        removed = await cleanup_once(db)
        await db.commit()

        assert removed["visit_logs"] == 1
        assert removed["login_logs"] == 1
        assert removed["audit_logs"] == 1
        assert (await db.execute(select(func.count()).select_from(VisitLog))).scalar_one() == 1
        assert (await db.execute(select(func.count()).select_from(LoginLog))).scalar_one() == 1


async def test_security_retention_survives_small_legacy_config(database, monkeypatch):
    from app.models import VisitLog
    from app.services.cleanup import cleanup_once
    for name in ["VISIT_LOG_RETENTION_DAYS", "LOGIN_LOG_RETENTION_DAYS", "AUDIT_LOG_RETENTION_DAYS", "SECURITY_LOG_MIN_DAYS"]:
        monkeypatch.setattr(settings, name, 7)
    now = datetime.now(timezone.utc)
    async with database() as db:
        for age in [100, 210]:
            created = now - timedelta(days=age)
            db.add_all([
                VisitLog(path=f"/page-{age}", method="PAGE", created_time=created),
                VisitLog(path=f"/api-{age}", method="GET", created_time=created),
                VisitLog(path=f"/legacy-{age}", method=None, created_time=created),
                LoginLog(email="sample", success=True, created_time=created),
                AuditLog(actor_name="sample", action="update", success=True, created_time=created),
            ])
        await db.commit()
        await cleanup_once(db)
        await db.commit()
        remaining = (await db.execute(select(VisitLog))).scalars().all()
        assert {row.path for row in remaining} == {"/api-100", "/legacy-100"}
        assert (await db.execute(select(func.count()).select_from(LoginLog))).scalar_one() == 1
        assert (await db.execute(select(func.count()).select_from(AuditLog))).scalar_one() == 1


async def test_disabling_page_analytics_keeps_security_records(client, database, monkeypatch):
    from app.models import VisitLog
    monkeypatch.setattr(settings, "VISIT_LOG_ENABLED", False)
    assert (await client.post("/api/v1/system/visit", json={"path":"/private-page"})).status_code == 204
    public = await client.get("/api/v1/system/site")
    assert public.json()["log_retention"]["page_enabled"] is False
    async with database() as db:
        rows = (await db.execute(select(VisitLog))).scalars().all()
        assert not any(row.method == "PAGE" for row in rows)
        assert any(row.path == "/api/v1/system/site" for row in rows)


async def test_police_and_contact_settings_validate_and_preserve_old_client(client):
    owner = await login(client)
    data = {"site_name":"测试手记", "site_description":"本人开发记录", "police_record_number":"苏公网安备32010000000000号", "police_record_icon":"/record-icons/police.png", "operator_name":"测试运营者", "contact_email":"owner@example.com", "github_url":"https://github.com/example-owner/"}
    response = await client.put("/api/v1/admin/settings", headers=headers(owner), json=data)
    assert response.status_code == 200, response.text
    # 旧客户端只提交旧字段，不能清空新设置。
    old = {"site_name":"测试手记二", "site_description":"本人开发记录", "icp_number":""}
    assert (await client.put("/api/v1/admin/settings", headers=headers(owner), json=old)).status_code == 200
    public = (await client.get("/api/v1/system/site")).json()
    assert public["police_record_number"] == data["police_record_number"]
    assert public["contact_email"] == data["contact_email"]
    assert public["github_url"] == "https://github.com/example-owner"
    for field, value in [("police_record_number", "javascript:alert(1)"), ("police_record_icon", "//outside.example/icon.png"), ("police_record_icon", "/record-icons/../secret.png"), ("contact_email", "broken\nmail"), ("github_url", "https://github.com.evil.example/user"), ("github_url", "javascript:alert(1)"), ("github_url", "https://github.com/user/repository"), ("github_url", "https://user@github.com/name"), ("github_url", "https://github.com/name?redirect=evil")]:
        response = await client.put("/api/v1/admin/settings", headers=headers(owner), json={**old, field:value})
        assert response.status_code == 422, response.text


def test_referer_and_client_ip_are_bounded_and_safe():
    from app.services.client import client_ip, sanitize_referer
    from starlette.requests import Request
    assert sanitize_referer("https://user:password@example.com/path?q=secret#token") == "https://example.com/path"
    assert sanitize_referer("http://[broken/path") is None
    assert sanitize_referer("https://[::1]/path?q=secret") == "https://[::1]/path"
    request = Request({"type":"http", "headers":[(b"x-forwarded-for", b"forged, 192.0.2.8"), (b"x-real-ip", b"192.0.2.9")], "client":("127.0.0.1", 1)})
    assert client_ip(request) == "192.0.2.9"


def test_avatar_rejects_pixel_bomb_before_decode():
    import io
    from PIL import Image
    from fastapi import HTTPException
    from app.routers.user import _normalize_avatar
    buffer = io.BytesIO()
    Image.new("1", (5000, 4000)).save(buffer, format="PNG")
    with pytest.raises(HTTPException) as caught:
        _normalize_avatar(buffer.getvalue())
    assert caught.value.status_code == 400


def test_security_policy_does_not_shorten_explicit_long_retention():
    from app.config import Settings
    configured = Settings(_env_file=None, VISIT_LOG_RETENTION_DAYS=600, LOGIN_LOG_RETENTION_DAYS=0, AUDIT_LOG_RETENTION_DAYS=700, SECURITY_LOG_MIN_DAYS=7)
    assert configured.log_retention["security_days"] == 600
    assert configured.log_retention["login_days"] == 0
    assert configured.log_retention["audit_days"] == 700


async def test_existing_accounts_are_never_replaced(client, database, monkeypatch):
    monkeypatch.setattr(settings, "SUPERADMIN_USERNAME", "unexpected_admin")
    monkeypatch.setattr(settings, "SUPERADMIN_PASSWORD", PASSWORD)
    async with database() as db:
        await ensure_superadmin(db)
        assert (await db.execute(select(func.count()).select_from(User))).scalar_one() == 3
        assert (await db.execute(select(User).where(User.username == "unexpected_admin"))).scalar_one_or_none() is None


PROJECT = {
    "slug": "demo-project",
    "title": "示例作品",
    "summary": "用于测试的作品摘要",
    "body": "第一段\n\n第二段",
    "tech_stack": ["Vue", "FastAPI"],
}


async def test_project_draft_publish_and_version_lock(client):
    owner = await login(client)
    created = await client.post("/api/v1/admin/projects", headers=headers(owner), json=PROJECT)
    assert created.status_code == 201, created.text
    data = created.json()
    assert data["status"] == "draft" and data["version"] == 1
    project_id, version = data["id"], data["version"]

    # 草稿对公开端不可见
    assert (await client.get("/api/v1/content/projects")).json()["total"] == 0
    assert (await client.get("/api/v1/content/projects/demo-project")).status_code == 404

    published = await client.post(f"/api/v1/admin/projects/{project_id}/publish?version={version}", headers=headers(owner))
    assert published.status_code == 200, published.text
    version = published.json()["version"]

    listing = (await client.get("/api/v1/content/projects")).json()
    assert listing["total"] == 1 and listing["items"][0]["slug"] == "demo-project"
    detail = await client.get("/api/v1/content/projects/demo-project")
    assert detail.status_code == 200 and "第二段" in detail.json()["body"]

    body = dict(PROJECT, version=version, title="改过的标题")
    updated = await client.put(f"/api/v1/admin/projects/{project_id}", headers=headers(owner), json=body)
    assert updated.status_code == 200, updated.text
    version = updated.json()["version"]

    stale = await client.put(f"/api/v1/admin/projects/{project_id}", headers=headers(owner), json=dict(body, version=version - 1))
    assert stale.status_code == 409

    member = await login(client, "member")
    assert (await client.get("/api/v1/admin/projects", headers=headers(member))).status_code == 403
    assert (await client.post("/api/v1/admin/projects", headers=headers(member), json=dict(PROJECT, slug="member-entry"))).status_code == 403

    back = await client.post(f"/api/v1/admin/projects/{project_id}/unpublish?version={version}", headers=headers(owner))
    assert back.status_code == 200
    assert (await client.get("/api/v1/content/projects/demo-project")).status_code == 404


async def test_project_input_validation(client):
    owner = await login(client)
    cases = [
        dict(PROJECT, slug="admin"),
        dict(PROJECT, slug="Bad Slug"),
        dict(PROJECT, slug="ok-slug", source_url="javascript:alert(1)"),
        dict(PROJECT, slug="ok-slug", source_url="http://127.0.0.1/secret"),
        dict(PROJECT, slug="ok-slug", tech_stack=["框架"] * 13),
        dict(PROJECT, slug="ok-slug", summary="   "),
    ]
    for payload in cases:
        response = await client.post("/api/v1/admin/projects", headers=headers(owner), json=payload)
        assert response.status_code == 422, (payload, response.text)


async def test_avatar_upload_and_profile_whitelist(client):
    member = await login(client, "member")
    wrong_type = await client.post(
        "/api/v1/user/avatar", headers=headers(member), files={"file": ("a.txt", b"hello", "text/plain")}
    )
    assert wrong_type.status_code == 400
    fake_image = await client.post(
        "/api/v1/user/avatar", headers=headers(member), files={"file": ("a.png", b"<svg/>", "image/png")}
    )
    assert fake_image.status_code == 400
    bad_avatar = await client.put(
        "/api/v1/user/profile", headers=headers(member), json={"avatar": "https://evil.example/x.png"}
    )
    assert bad_avatar.status_code == 422
    ok = await client.put("/api/v1/user/profile", headers=headers(member), json={"nickname": "  成员  ", "bio": ""})
    assert ok.status_code == 200 and ok.json()["nickname"] == "成员" and ok.json()["avatar"] is None


async def test_archived_project_restores_as_private_draft_and_keeps_link(client):
    owner = await login(client)
    auth = headers(owner)
    row = (await client.post("/api/v1/admin/projects", headers=auth, json=PROJECT)).json()
    base = f"/api/v1/admin/projects/{row['id']}"
    published = await client.post(f"{base}/publish?version={row['version']}", headers=auth)
    row = published.json()
    public = await client.get("/api/v1/content/projects/demo-project")
    assert public.headers["cache-control"] == "no-store"
    archived = await client.post(f"{base}/archive?version={row['version']}", headers=auth)
    row = archived.json()
    member = await login(client, "manager")
    assert (await client.post(f"{base}/restore?version={row['version']}", headers=headers(member))).status_code == 403
    restored = await client.post(f"{base}/restore?version={row['version']}", headers=auth)
    assert restored.status_code == 200, restored.text
    row = restored.json()
    assert row["status"] == "draft"
    assert (await client.get("/api/v1/content/projects/demo-project")).status_code == 404
    changed = dict(PROJECT, slug="new-public-link", version=row["version"])
    assert (await client.put(base, headers=auth, json=changed)).status_code == 409
    assert (await client.post(f"{base}/restore?version={row['version']}", headers=auth)).status_code == 409


async def test_project_edit_duplicate_slug_returns_conflict_and_rolls_back(client):
    owner = await login(client)
    auth = headers(owner)
    first = (await client.post("/api/v1/admin/projects", headers=auth, json=PROJECT)).json()
    second = (await client.post("/api/v1/admin/projects", headers=auth, json=dict(PROJECT, slug="another-project"))).json()
    response = await client.put(f"/api/v1/admin/projects/{second['id']}", headers=auth, json=dict(PROJECT, version=second['version']))
    assert response.status_code == 409
    current = await client.get(f"/api/v1/admin/projects/{second['id']}", headers=auth)
    assert current.json()["slug"] == "another-project"
    assert first["slug"] == PROJECT["slug"]
