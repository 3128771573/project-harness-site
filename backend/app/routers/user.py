import io
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import ProfileUpdate, UserOut

router = APIRouter(prefix="/user", tags=["user"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
# 浏览器上传的 content-type 不可信，这里再用图片库确认真实格式；
# 并且一律重新编码成 WebP，既能去掉 EXIF/GPS 等元数据，也能顺手把体积压小。
ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}
AVATAR_SIZE = 512
AVATAR_QUALITY = 82
AVATAR_SUFFIX = ".webp"
MAX_AVATAR_PIXELS = 16_000_000


def _to_out(user: User) -> UserOut:
    return UserOut.model_validate(user)


def _avatar_dir() -> Path:
    directory = Path(settings.UPLOAD_DIR) / "avatars"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _remove_avatar_file(avatar: str | None) -> None:
    """删掉旧头像。只接受 /uploads/avatars/ 下的单层文件名，防止路径穿越。"""
    if not avatar or not avatar.startswith("/uploads/avatars/"):
        return
    name = avatar.rsplit("/", 1)[-1]
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        return
    target = _avatar_dir() / name
    try:
        target.unlink(missing_ok=True)
    except OSError:
        pass


def _normalize_avatar(content: bytes) -> bytes:
    """校验真实图片并重新编码成方形以内的 WebP，失败抛 400。"""
    try:
        with Image.open(io.BytesIO(content)) as image:
            if image.format not in ALLOWED_PIL_FORMATS:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="图片格式不受支持，请上传 jpg/png/webp/gif")
            if image.width * image.height > MAX_AVATAR_PIXELS or max(image.size) > 8192:
                raise HTTPException(status_code=400, detail="图片尺寸过大，请缩小后上传")
            image.load()
            image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
            image.thumbnail((AVATAR_SIZE, AVATAR_SIZE), Image.LANCZOS)
            buffer = io.BytesIO()
            image.save(buffer, format="WEBP", quality=AVATAR_QUALITY, method=4)
            return buffer.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件不是有效图片")


@router.get("/profile", response_model=UserOut)
async def get_profile(current_user: User = Depends(get_current_user)):
    return _to_out(current_user)


@router.put("/profile", response_model=UserOut)
async def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # 白名单更新：只允许改昵称和简介，头像只能走 /user/avatar 上传，
    # 避免把 avatar 字段直接写成任意 URL。
    data = payload.model_dump(exclude_unset=True)
    if "nickname" in data:
        nickname = (data["nickname"] or "").strip()
        current_user.nickname = nickname or None
    if "bio" in data:
        bio = (data["bio"] or "").strip()
        current_user.bio = bio or None
    await db.commit()
    await db.refresh(current_user)
    return _to_out(current_user)


@router.post("/avatar", response_model=UserOut)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 jpg/png/webp/gif 图片")

    # 只读上限 +1 字节：不会把超大文件整个读进内存。
    content = await file.read(settings.MAX_AVATAR_SIZE + 1)
    if len(content) > settings.MAX_AVATAR_SIZE:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="头像不能超过 2MB")
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件为空")

    normalized = _normalize_avatar(content)
    filename = f"{current_user.uid}_{uuid.uuid4().hex[:8]}{AVATAR_SUFFIX}"
    (_avatar_dir() / filename).write_bytes(normalized)

    old_avatar = current_user.avatar
    # 通过 nginx 公开访问路径
    current_user.avatar = f"/uploads/avatars/{filename}"
    await db.commit()
    await db.refresh(current_user)
    _remove_avatar_file(old_avatar)
    return _to_out(current_user)
