"""Superadmin-owned public appearance; only locally re-encoded images are accepted."""
import io
import uuid
import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from ...config import settings
from ...database import get_db
from ...deps import require_roles
from ...models import User
from ...security import ROLE_SUPER_ADMIN
from ...services import settings as service
from ...services.audit import record_audit
from ...services.client import client_ip

router = APIRouter()
require_owner = require_roles(ROLE_SUPER_ADMIN)
MAX_BYTES = 6 * 1024 * 1024
MAX_PIXELS = 12_000_000
LIBRARY_QUOTA = 96 * 1024 * 1024
background_slot = asyncio.Lock()


class AppearanceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    accent_color: str = Field(default="", max_length=7, pattern=r"^(?:|#[0-9a-fA-F]{6})$")
    home_background: str = Field(default="", max_length=100, pattern=r"^(?:|/uploads/site-backgrounds/[a-f0-9]{32}\.webp)$")


async def current(db):
    values = await service.public_settings(db)
    return {key: values[key] for key in ("accent_color", "home_background")}


@router.get('/appearance', response_model=AppearanceUpdate)
async def get_appearance(db: AsyncSession = Depends(get_db), actor: User = Depends(require_owner)):
    return await current(db)


@router.put('/appearance', response_model=AppearanceUpdate)
async def update_appearance(payload: AppearanceUpdate, request: Request,
                            db: AsyncSession = Depends(get_db), actor: User = Depends(require_owner)):
    values = payload.model_dump(exclude_unset=True)
    previous = await current(db)
    path = values.get("home_background")
    if path and not (Path(settings.UPLOAD_DIR) / 'site-backgrounds' / path.rsplit('/', 1)[-1]).is_file():
        raise HTTPException(400, '背景图片不存在，请重新上传')
    for key, value in values.items():
        await service.set_setting(db, 'site.' + key, value.lower() if key == 'accent_color' else value)
    await record_audit(db, actor=actor, action='settings.appearance.update', resource='settings',
                       detail=json.dumps({'before': {key: previous[key] for key in values}, 'after': values}, ensure_ascii=False), ip=client_ip(request))
    await db.commit()
    return await current(db)


def normalize_background(content: bytes) -> tuple[bytes, int, int]:
    try:
        with Image.open(io.BytesIO(content)) as source:
            if source.format not in {'JPEG', 'PNG', 'WEBP'} or getattr(source, 'n_frames', 1) != 1:
                raise HTTPException(400, '请上传静态 JPG、PNG 或 WebP 图片')
            if source.width * source.height > MAX_PIXELS or max(source.size) > 10000:
                raise HTTPException(400, '图片尺寸过大，请缩小后上传')
            if source.width < 320 or source.height < 180:
                raise HTTPException(400, '图片至少需要 320 × 180 像素')
            image = ImageOps.exif_transpose(source).convert('RGB')
            image.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            # A fresh pixel image strips EXIF, GPS, ICC and text metadata completely.
            clean = Image.frombytes('RGB', image.size, image.tobytes())
            output = io.BytesIO()
            clean.save(output, format='WEBP', quality=85, method=4)
            return output.getvalue(), clean.width, clean.height
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, '文件不是有效图片')


async def _store_background(request, file, db, actor):
    try:
        if file.content_type not in {'image/jpeg', 'image/png', 'image/webp'}:
            raise HTTPException(400, '请上传 JPG、PNG 或 WebP 图片')
        content = await file.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise HTTPException(413, '图片不能超过 6 MB')
        data, width, height = await run_in_threadpool(normalize_background, content)
    finally:
        await file.close()
    directory = Path(settings.UPLOAD_DIR) / 'site-backgrounds'
    directory.mkdir(parents=True, exist_ok=True)
    if sum(p.stat().st_size for p in directory.glob('*.webp') if p.is_file()) + len(data) > LIBRARY_QUOTA:
        raise HTTPException(507, '背景图库空间已满，请联系维护人员清理未使用图片')
    filename = uuid.uuid4().hex + '.webp'
    target = directory / filename
    path = '/uploads/site-backgrounds/' + filename
    try:
        await run_in_threadpool(target.write_bytes, data)
        await record_audit(db, actor=actor, action='settings.background.upload', resource=path,
                           detail=f'背景图片 {width}x{height}，{len(data)} bytes', ip=client_ip(request))
        await db.commit()
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {'path': path, 'width': width, 'height': height, 'bytes': len(data)}


@router.post('/appearance/background', status_code=201)
async def upload_background(request: Request, file: UploadFile = File(...),
                            db: AsyncSession = Depends(get_db), actor: User = Depends(require_owner)):
    # Single worker: serialize image processing and quota checks on the small host.
    async with background_slot:
        return await _store_background(request, file, db, actor)
