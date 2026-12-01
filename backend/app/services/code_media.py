"""Small, metadata-free demo images stored inside private/versioned content JSON."""
import base64, io, uuid, warnings
from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError
from ..code_schemas import MAX_IMAGE_BYTES

def prepare_image(raw):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.format not in ('JPEG','PNG','WEBP') or source.width*source.height>24_000_000 or getattr(source,'is_animated',False):
                    raise ValueError()
                image=ImageOps.exif_transpose(source).convert('RGB')
                image.thumbnail((1600,1600))
                for quality in (82,68,50):
                    output=io.BytesIO();image.save(output,format='WEBP',quality=quality,method=3)
                    if output.tell()<=MAX_IMAGE_BYTES:
                        return {'id':str(uuid.uuid4()),'alt':'','data':base64.b64encode(output.getvalue()).decode('ascii')}
        raise ValueError()
    except (ValueError,OSError,UnidentifiedImageError,Image.DecompressionBombError,Image.DecompressionBombWarning):
        raise HTTPException(400,'请选择静态JPG、PNG或WebP图片（最大2400万像素）；压缩后需不超过300KB')
