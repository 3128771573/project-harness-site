"""Isolated fixtures only. Never reads production env, short DB or order data."""
import asyncio
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sync import target_key, run
from retire import select_updates, make_permanent
from probe import available, probe


@contextmanager
def fixture_db(path):
    connection = sqlite3.connect(path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


class LifecycleTests(unittest.TestCase):
    def test_original_lifecycle_boundaries(self):
        at = datetime.now(timezone.utc)
        row = NS(query_enabled=True, link_enabled=True, link_version=3, closed_at=None, link_grace_hours=24)
        link = NS(revoked=False, policy_version=3, expires_at=None)
        self.assertTrue(available(row, link, "private", at))
        for field, value in [("revoked", True), ("policy_version", 2), ("expires_at", at)]:
            changed = NS(**vars(link));setattr(changed, field, value)
            self.assertFalse(available(row, changed, "private", at))
        row.closed_at = at - timedelta(hours=24)
        self.assertFalse(available(row, link, "private", at))
        for kind in ("query", "receipt"):
            self.assertTrue(available(row, kind=kind, at=at))
        row.closed_at = None;row.query_enabled = False
        self.assertTrue(available(row, link, "private", at), "Private links follow their separate channel")
        self.assertFalse(available(row, kind="query", at=at))
        self.assertFalse(available(None, link, "private", at))
        row.link_enabled = False
        self.assertFalse(available(row, link, "private", at))

    def test_target_scope_and_plaintext_token_boundary(self):
        base = "https://www.platformharness.ltd"
        result = target_key("abc", base + "/lookup#access=ot_fixture%2Btoken")
        self.assertEqual(result["hash"], hashlib.sha256(b"ot_fixture+token").hexdigest())
        self.assertNotIn("ot_fixture", json.dumps(result))
        self.assertEqual(target_key("abc", base + "/lookup/confirm#ref=12345-67890")["number"], "1234567890")
        self.assertEqual(target_key("abc", base + "/orders#order=ABCDE-FGHIJ")["number"], "ABCDE-FGHIJ")
        for target in ["https://test.platformharness.ltd/fourier?c=fixture", "https://example.com/lookup#ref=1234567890",
                       base + "/lookup", base + "/projects#ref=1234567890", base + ":444/lookup#ref=1234567890"]:
            self.assertIsNone(target_key("abc", target))

    def test_retired_sync_never_reads_database_or_orders(self):
        def unexpected(*args):
            self.fail("retired scheduler must not probe orders")
        result = run(Path("missing.db"), HERE / "probe.py", check=unexpected)
        self.assertTrue(result["disabled"])
        self.assertEqual(result["expired"], 0)
        self.assertFalse(Path("missing.db").exists())

    def test_permanent_migration_scope_idempotency_and_retarget_race(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "links.db"
            with fixture_db(path) as conn:
                conn.execute("CREATE TABLE links(id TEXT PRIMARY KEY,target TEXT,expires_at TEXT)")
                for ident, target, expiry in [
                    ("query", "https://www.platformharness.ltd/lookup#ref=1234567890", "2020-01-01T00:00:00Z"),
                    ("private", "https://platformharness.ltd/lookup#access=ot_fixture", "2030-01-01T00:00:00Z"),
                    ("receipt", "https://www.platformharness.ltd/lookup/confirm#ref=1234567890&qr=fixture", "2020-01-01T00:00:00Z"),
                    ("fourier", "https://test.platformharness.ltd/fourier?c=fixture", "2020-01-01T00:00:00Z"),
                    ("foreign", "https://example.com/lookup#ref=1234567890", "2020-01-01T00:00:00Z")]:
                    conn.execute("INSERT INTO links VALUES(?,?,?)", (ident, target, expiry))
            with fixture_db(path) as conn:
                conn.row_factory = sqlite3.Row
                rows = select_updates(conn, target_key)
                self.assertEqual({r["id"] for r in rows}, {"query", "private", "receipt"})
                conn.execute("UPDATE links SET target='https://example.com/changed' WHERE id='query'")
                conn.commit()
                self.assertEqual(make_permanent(conn, rows), 2)
                self.assertEqual(make_permanent(conn, rows), 0)
                self.assertEqual(select_updates(conn, target_key), [])
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM links WHERE expires_at IS NOT NULL").fetchone()[0], 3)

    def test_warm_redirect_cache_cannot_outlive_external_expiry(self):
        from http.server import ThreadingHTTPServer
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            keys = {"SL_DATA_DIR": folder, "SL_DB": str(Path(folder)/"links.db"), "SL_TOKEN_FILE": str(Path(folder)/"admin.token")}
            previous = {k: os.environ.get(k) for k in keys};os.environ.update(keys);app=None
            try:
                spec = importlib.util.spec_from_file_location("short_fixture", HERE.parent / "subdomain-shortlink/app.py")
                app = importlib.util.module_from_spec(spec);spec.loader.exec_module(app);app.init_db()
                app.create_link({"url":"https://www.platformharness.ltd/lookup#ref=1234567890", "alias":"orderfixture"}, "127.0.0.1", "fixture")
                server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
                worker = threading.Thread(target=server.serve_forever, daemon=True);worker.start()
                def get(path):
                    connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
                    connection.request("GET", path);response=connection.getresponse();body=response.read();status=response.status;connection.close();return status,body
                try:
                    self.assertEqual(get("/orderfixture")[0], 302)
                    with fixture_db(Path(folder)/"links.db") as conn:
                        conn.execute("UPDATE links SET expires_at='2020-01-01T00:00:00Z' WHERE id='orderfixture'")
                    self.assertEqual(get("/orderfixture")[0], 410)
                    status, body = get("/api/item/orderfixture")
                    self.assertEqual(status, 200);self.assertEqual(json.loads(body)["status"], "expired")
                    with fixture_db(Path(folder)/"links.db") as conn:
                        conn.row_factory = sqlite3.Row
                        self.assertEqual(make_permanent(conn, select_updates(conn, target_key)), 1)
                    self.assertEqual(get("/orderfixture")[0], 302)
                    status, body = get("/api/item/orderfixture")
                    self.assertEqual(json.loads(body)["status"], "active")
                    self.assertIsNone(json.loads(body)["expires_at"])
                    app.cache_put("fourierfixture", "https://test.platformharness.ltd/fourier?c=fixture")
                    self.assertIsNotNone(app.cache_get("fourierfixture"))
                finally:
                    server.shutdown();server.server_close();worker.join()
            finally:
                if app and getattr(app.local, "conn", None):app.db().close()
                for k, value in previous.items():
                    if value is None:os.environ.pop(k, None)
                    else:os.environ[k]=value


async def database_fixture(database_url="sqlite+aiosqlite:///:memory:"):
    """May also run on a dedicated throwaway PostgreSQL container; never a live DB."""
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from app.models import Base
    from app.order_models import OrderRecord, OrderAccessLink
    assert database_url == "sqlite+aiosqlite:///:memory:" or "order-shortlink-qa" in database_url
    engine = create_async_engine(database_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:await conn.run_sync(Base.metadata.create_all)
    at = datetime.now(timezone.utc)
    async with factory() as session:
        session.add(OrderRecord(id="fixture-order", number="1234567890", creation_key="fixture-create", creation_fingerprint="f"*64,
            title="isolated fixture", kind="physical", total_cents=0, private_cipher=b"fixture", suffix_hash="s"*64,
            query_enabled=True, link_enabled=True, link_version=2, link_grace_hours=24, closed_at=at-timedelta(hours=25)))
        await session.flush()
        session.add(OrderAccessLink(id="fixture-link", order_id="fixture-order", token_hash="f"*64, policy_version=2, label="fixture"))
        await session.commit()
    items = [{"id":"private", "kind":"private", "hash":"f"*64}, {"id":"query", "kind":"query", "number":"1234567890"},
             {"id":"receipt", "kind":"receipt", "number":"1234567890"}, {"id":"unknown", "kind":"private", "hash":"a"*64}]
    assert await probe(items, factory) == [{"id":"private", "active":False}, {"id":"query", "active":True},
        {"id":"receipt", "active":True}, {"id":"unknown", "active":False}]
    async with factory() as session:
        row = await session.get(OrderRecord, "fixture-order");row.closed_at=None;row.query_enabled=False
        await session.commit()
    assert await probe(items[:2], factory) == [{"id":"private", "active":True}, {"id":"query", "active":False}]
    await engine.dispose()


if __name__ == "__main__":
    # Configuration module must never see a production .env during local fixtures.
    os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
    sys.path.insert(0, str(HERE.parents[1] / "backend"))
    asyncio.run(database_fixture())
    unittest.main()
