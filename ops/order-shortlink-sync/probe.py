"""Run via docker exec inside the existing backend. Only reads lifecycle columns.

stdin: short ID + number OR SHA-256 of a link token. No plaintext token or key.
stdout: short ID + valid/invalid. Never returns order data or credentials.
"""
import asyncio
import hashlib
import hmac
import json
import sys
from datetime import datetime, timedelta, timezone


def as_utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def available(row, link=None, kind="query", at=None):
    if row is None:
        return False
    if kind != "private":
        # A completed order still permits ordinary queries/receipt verification.
        return bool(row.query_enabled)
    at = at or datetime.now(timezone.utc)
    cutoff = as_utc(row.closed_at) + timedelta(hours=row.link_grace_hours) if row.closed_at else None
    return bool(link and row.link_enabled and not link.revoked
                and link.policy_version == row.link_version
                and (not cutoff or cutoff > at)
                and (not link.expires_at or as_utc(link.expires_at) > at))


async def probe(items, session_factory):
    from sqlalchemy import select, text
    from app.order_models import OrderRecord, OrderAccessLink

    at = datetime.now(timezone.utc)
    async with session_factory() as session:
        if session.bind.dialect.name == "postgresql":
            await session.execute(text("SET TRANSACTION READ ONLY"))
        # Deliberately avoid materializing private ciphertext, customer fields or grants.
        columns = [OrderRecord.id, OrderRecord.number, OrderRecord.access_version, OrderRecord.query_enabled,
                   OrderRecord.link_enabled, OrderRecord.link_version,
                   OrderRecord.closed_at, OrderRecord.link_grace_hours]
        numbers = {x["number"] for x in items if x["kind"] != "private"}
        hashes = {x["hash"] for x in items if x["kind"] == "private"}
        links = {}
        if hashes:
            result = await session.execute(select(OrderAccessLink.token_hash, OrderAccessLink.order_id,
                OrderAccessLink.revoked, OrderAccessLink.policy_version, OrderAccessLink.expires_at)
                .where(OrderAccessLink.token_hash.in_(hashes)))
            links = {r.token_hash: r for r in result}
        rows = (await session.execute(select(*columns).where(
            OrderRecord.number.in_(numbers) | OrderRecord.id.in_({r.order_id for r in links.values()})))).all()
        by_id, by_number = {r.id: r for r in rows}, {r.number: r for r in rows}
        states = []
        for item in items:
            link = links.get(item.get("hash"))
            row = by_id.get(link.order_id) if link else by_number.get(item.get("number"))
            active = available(row, link, item["kind"], at)
            if active and item["kind"] == "receipt" and item.get("qr_hash"):
                from app.services.order_receipt import qr_token
                active = hmac.compare_digest(item["qr_hash"], hashlib.sha256(qr_token(row).encode()).hexdigest())
            states.append({"id": item["id"], "active": active})
        await session.rollback()
    return states


async def main():
    from app.database import SessionLocal, engine
    items = json.load(sys.stdin)
    if not isinstance(items, list) or len(items) > 200:
        raise ValueError("invalid batch")
    try:
        print(json.dumps(await probe(items, SessionLocal)))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
