"""Host collector only. stdin is bounded JSON; no public ingestion API or secrets."""
import asyncio
import json
import sys
from .database import SessionLocal, engine
from .services.subdomain_visits import ingest


async def main():
    text=sys.stdin.read(4*1024*1024+1)
    if len(text)>4*1024*1024:raise ValueError('batch too large')
    data=json.loads(text)
    try:
        async with SessionLocal() as db:
            result=await ingest(db,data['events'],backlog=data.get('backlog_bytes',0))
        print(json.dumps(result))
    finally:await engine.dispose()


if __name__=='__main__':asyncio.run(main())
