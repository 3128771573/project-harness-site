"""Bounded text-only uploads. Code is never executed or extracted to disk."""
import re, base64, io, json
from urllib.parse import urlsplit
from pathlib import PurePosixPath
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_BYTES = 6 * 1024 * 1024
MAX_FILE_BYTES = 1024 * 1024
MAX_FILES = 300
MAX_IMAGE_BYTES = 300 * 1024
MAX_MEDIA_BYTES = 1536 * 1024
EXTENSIONS = {'.c','.h','.cpp','.hpp','.cc','.py','.js','.ts','.jsx','.tsx','.json','.md','.txt','.css','.html','.htm','.yml','.yaml','.toml','.ini','.cfg','.csv','.sql','.sh','.bat','.ps1','.rs','.go','.java','.cmake','.xml','.svg','.ino','.s','.asm','.mk','.gitignore'}
EXTENSIONS.update({'.cxx','.hxx','.cs','.kt','.kts','.swift','.lua','.rb','.php','.vue','.svelte','.scss','.less','.r','.m','.f','.f90','.v','.sv','.vhd','.vhdl','.proto','.ipynb','.rst','.properties','.prefs','.pdsc','.gpdsc','.gradle','.map','.ioc','.uvprojx','.uvoptx','.sct','.ld','.icf','.ewp','.eww','.ewd','.project','.cproject','.launch','.gdbinit','.hex','.dts','.dtsi','.conf','.config','.prj','.qsf','.qpf','.xdc'})

def safe_path(value):
    if not isinstance(value,str) or len(value)>200 or '\\' in value or ':' in value or any(ord(c)<32 for c in value):
        raise ValueError('文件路径不合法')
    p=PurePosixPath(value)
    if p.is_absolute() or any(x in ('','..','.') for x in value.split('/')) or len(p.parts)>10:
        raise ValueError('请使用项目内相对路径')
    if any(x.lower() in ('.git','node_modules','.venv','venv','__pycache__') for x in p.parts):
        raise ValueError('请移除依赖目录和Git内部文件')
    if p.name.lower() in ('.env','id_rsa','id_ed25519') or p.suffix.lower() in ('.pem','.key','.p12','.pfx'):
        raise ValueError('请移除密钥和环境配置，仅上传可公开的源码')
    if p.suffix.lower() not in EXTENSIONS and p.name.lower() not in ('makefile','dockerfile','license','.gitignore','.project','.cproject','.gdbinit','.clang-format','.clangd','.editorconfig','.mxproject','cmakelists.txt'):
        raise ValueError('只支持源码、文本和说明文件')
    return value

class File(BaseModel):
    model_config=ConfigDict(extra='forbid')
    path: str
    content: str = Field(max_length=MAX_FILE_BYTES)
    @field_validator('path')
    @classmethod
    def path_ok(cls,v): return safe_path(v)
    @field_validator('content')
    @classmethod
    def text_ok(cls,v):
        if '\x00' in v or len(v.encode('utf-8'))>MAX_FILE_BYTES: raise ValueError('单文件须为不超过1MB的文本')
        return v

class Guide(BaseModel):
    model_config=ConfigDict(extra='forbid')
    prerequisites: str = Field(default='',max_length=6000)
    windows: str = Field(default='',max_length=6000)
    macos: str = Field(default='',max_length=6000)
    linux: str = Field(default='',max_length=6000)
    expected: str = Field(default='',max_length=6000)
    troubleshooting: str = Field(default='',max_length=6000)
    hardware: str = Field(default='',max_length=6000)
    build: str = Field(default='',max_length=6000)
    flash: str = Field(default='',max_length=6000)

class DemoImage(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id: str = Field(pattern=r'^[a-f0-9-]{36}$')
    alt: str = Field(default='',max_length=180)
    data: str = Field(max_length=MAX_IMAGE_BYTES*4//3+4)
    @field_validator('data')
    @classmethod
    def image_ok(cls,v):
        from PIL import Image
        try:
            raw=base64.b64decode(v,validate=True)
            if len(raw)>MAX_IMAGE_BYTES:raise ValueError()
            with Image.open(io.BytesIO(raw)) as im:
                if im.format!='WEBP' or im.width>1600 or im.height>1600 or getattr(im,'is_animated',False) or im.info.get('exif') or im.info.get('xmp'):raise ValueError()
                im.verify()
        except Exception:raise ValueError('请通过图片上传入口添加静态演示图片')
        return v

class DemoVideo(BaseModel):
    model_config=ConfigDict(extra='forbid')
    title: str = Field(default='',max_length=120)
    url: str = Field(max_length=1500)
    @field_validator('url')
    @classmethod
    def safe_url(cls,v):
        try:
            p=urlsplit(v)
            if p.scheme!='https' or not p.hostname or '.' not in p.hostname or p.username or p.password or p.port not in (None,443) or any(ord(x)<33 for x in v):raise ValueError()
        except ValueError:raise ValueError('视频链接须为有效的HTTPS网页地址')
        return v

class Content(BaseModel):
    model_config=ConfigDict(extra='forbid')
    title: str = Field(min_length=1,max_length=120)
    summary: str = Field(default='',max_length=600)
    language: str = Field(default='C',max_length=40)
    languages: list[str] = Field(default_factory=list,max_length=12)
    platforms: list[str] = Field(default_factory=list,max_length=12)
    target: str = Field(default='',max_length=120)
    images: list[DemoImage] = Field(default_factory=list,max_length=6)
    videos: list[DemoVideo] = Field(default_factory=list,max_length=8)
    difficulty: Literal['入门','进阶','高级'] = '入门'
    tags: list[str] = Field(default_factory=list,max_length=16)
    series: str = Field(default='',max_length=100)
    series_order: int = Field(default=0,ge=0,le=9999)
    readme: str = Field(default='',max_length=50000)
    guide: Guide = Field(default_factory=Guide)
    files: list[File] = Field(default_factory=list,max_length=MAX_FILES)
    main_file: str = Field(default='',max_length=200)
    license: str = Field(default='',max_length=100)
    release_note: str = Field(default='',max_length=4000)
    pinned: bool = False
    sort_order: int = Field(default=0,ge=0,le=9999)
    @field_validator('tags','languages','platforms')
    @classmethod
    def tags_ok(cls,v):
        if any(not t.strip() or len(t)>40 for t in v):raise ValueError('标签应为1至40字')
        return list(dict.fromkeys(t.strip() for t in v))
    @model_validator(mode='after')
    def bounded(self):
        paths=[f.path for f in self.files]
        if len(set(x.casefold() for x in paths))!=len(paths):raise ValueError('文件路径重复（忽略大小写）')
        if sum(len(f.content.encode('utf-8')) for f in self.files)>MAX_BYTES:raise ValueError('源码总量不得超过6MB')
        if len({x.id for x in self.images})!=len(self.images):raise ValueError('演示图片标识重复')
        if sum(len(x.data)*3//4 for x in self.images)>MAX_MEDIA_BYTES:raise ValueError('演示图片合计不得超过1.5MB')
        if self.languages:self.language=self.languages[0]
        elif self.language.strip():self.languages=[self.language.strip()]
        if len(json.dumps(self.model_dump(),ensure_ascii=False).encode())>10*1024*1024:raise ValueError('项目内容编码后超过10MB，请减少源码或图片')
        if self.main_file and self.main_file not in paths:raise ValueError('主文件不存在')
        if not self.title.strip():raise ValueError('请填写标题')
        return self

def category_path(v):
    parts=[x.strip() for x in v.split('/')]
    if not parts or len(parts)>5 or any(not x or x in ('.','..') or len(x)>40 for x in parts) or len(v)>180:
        raise ValueError('分类最多5级，每级1至40字，以 / 分隔')
    return '/'.join(parts)

class Save(BaseModel):
    model_config=ConfigDict(extra='forbid')
    slug: str = Field(pattern=r'^[a-z0-9][a-z0-9-]{0,79}$')
    category: str = Field(default='',max_length=180)
    content: Content
    lock: int = Field(default=0,ge=0)
    @field_validator('category')
    @classmethod
    def cat(cls,v):return category_path(v) if v else ''

class ShareInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    label: str = Field(min_length=1,max_length=100)
    revision: int = Field(default=0,ge=0)
    view: Literal['quick','full']='quick'
    destination: Literal['main','mirror']='main'

class Event(BaseModel):
    model_config=ConfigDict(extra='forbid')
    event_id: str = Field(pattern=r'^[a-f0-9-]{36}$')
    revision: int = Field(ge=1)
    kind: Literal['view','copy','run_click','mirror_download']
    share: str = Field(default='',max_length=36)
