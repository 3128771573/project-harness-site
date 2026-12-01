import re
from datetime import datetime
from urllib.parse import urlsplit

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, TypeAdapter, field_validator

AVATAR_PATH_RE = re.compile(r"^/uploads/avatars/[A-Za-z0-9_-]{1,80}\.(?:jpg|jpeg|png|webp|gif)$")
PROJECT_SLUG_RE = r"^[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?$"
PROJECT_RESERVED_SLUGS = frozenset(
    {"admin", "api", "projects", "project", "new", "edit", "preview", "privacy", "tools", "notes", "login", "demo", "docs"}
)


class LoginRequest(BaseModel):
    account: str = Field(min_length=1, max_length=255, validation_alias=AliasChoices("account", "email"))
    password: str = Field(min_length=1, max_length=128)
    challenge_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    captcha: str = Field(min_length=1, max_length=12)


class RefreshRequest(BaseModel):
    refresh_token: str


class SecondFactorRequest(BaseModel):
    challenge: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    code: str = Field(min_length=1, max_length=32)


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)


class SessionItem(BaseModel):
    id: str
    device: str | None = None
    ip: str | None = None
    created_time: datetime
    expires_at: datetime
    revoked: bool


class LoginLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ip: str | None = None
    device: str | None = None
    user_agent: str | None = None
    success: bool
    reason: str | None = None
    created_time: datetime


class LoginLogList(BaseModel):
    items: list[LoginLogItem]
    total: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uid: str
    username: str
    email: EmailStr | None = None
    nickname: str | None
    avatar: str | None
    bio: str | None
    role: str | None = None
    created_time: datetime

    @field_validator("role", mode="before")
    @classmethod
    def role_to_name(cls, v):
        # SQLAlchemy 关系对象转角色名
        if v is not None and not isinstance(v, str):
            return getattr(v, "name", None)
        return v


class ProfileUpdate(BaseModel):
    nickname: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=2000)
    avatar: str | None = Field(default=None, max_length=512)

    @field_validator("avatar")
    @classmethod
    def _avatar_path(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if not AVATAR_PATH_RE.match(value):
            raise ValueError("头像地址不合法")
        return value


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut
    security_notice: dict | None = None


class AdminStats(BaseModel):
    total_users: int
    today_new_users: int
    active_users: int
    admin_users: int


class UserAdminOut(BaseModel):
    uid: str
    username: str
    email: EmailStr | None = None
    role: str | None = None
    is_active: bool
    created_time: datetime


class UserAdminList(BaseModel):
    items: list[UserAdminOut]
    total: int
    page: int
    page_size: int


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserRoleUpdate(BaseModel):
    role: str = Field(min_length=1, max_length=32)


class SystemStatus(BaseModel):
    cpu: dict
    memory: dict
    disk: dict
    network: dict
    system: dict
    temps: list[dict] = []
    collected_at: datetime


class RefreshTokenAdminOut(BaseModel):
    id: str
    uid: str
    username: str | None = None
    created_time: datetime
    expires_at: datetime
    revoked: bool


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    description: str | None


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None
    created_time: datetime
    permissions: list[PermissionOut]


class PublicSiteSettings(BaseModel):
    site_name: str
    site_description: str
    icp_number: str
    police_record_number: str = ""
    police_record_icon: str = ""
    operator_name: str = ""
    contact_email: str = ""
    github_url: str = ""
    accent_color: str = ""
    home_background: str = ""


class SystemSettingsUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    site_name: str = Field(min_length=1, max_length=64)
    site_description: str = Field(min_length=1, max_length=300)
    icp_number: str = Field(default="", max_length=64)
    police_record_number: str = Field(default="", max_length=48, pattern=r"^(?:|[\u4e00-\u9fff]{1,6}公网安备[0-9]{14}号)$")
    police_record_icon: str = Field(default="", max_length=160, pattern=r"^(?:|/record-icons/[A-Za-z0-9_-]+\.png)$")
    operator_name: str = Field(default="", max_length=64)
    contact_email: str = Field(default="", max_length=254)
    github_url: str = Field(default="", max_length=200)

    @field_validator("github_url")
    @classmethod
    def valid_github_profile(cls, value: str) -> str:
        if not value:
            return ""
        try:
            parts = urlsplit(value)
        except ValueError:
            raise ValueError("请填写有效的 GitHub 主页链接")
        if parts.scheme != "https" or parts.netloc.lower() != "github.com" or parts.query or parts.fragment:
            raise ValueError("仅支持 https://github.com/用户名 格式的主页链接")
        username = parts.path.strip("/")
        if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", username) or "--" in username or parts.path not in (f"/{username}", f"/{username}/"):
            raise ValueError("请填写 GitHub 个人主页，不要填写仓库或其它页面")
        return f"https://github.com/{username}"

    @field_validator("contact_email")
    @classmethod
    def valid_contact_email(cls, value: str) -> str:
        return str(TypeAdapter(EmailStr).validate_python(value)) if value else ""


class SystemSettingsOut(PublicSiteSettings):
    pass


class AdminUserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_]+$")
    email: EmailStr | None = None
    nickname: str | None = Field(default=None, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="user", pattern=r"^(user|admin|super_admin)$")


class AdminLoginLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    uid: str | None = None
    email: str | None = None
    ip: str | None = None
    device: str | None = None
    success: bool
    reason: str | None = None
    created_time: datetime


class AdminLoginLogList(BaseModel):
    items: list[AdminLoginLogItem]
    total: int


class AuditLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_name: str | None = None
    action: str
    resource: str | None = None
    detail: str | None = None
    ip: str | None = None
    success: bool
    created_time: datetime


class AuditLogList(BaseModel):
    items: list[AuditLogItem]
    total: int


class AdminResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


class VisitLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    uid: str | None = None
    username: str | None = None
    ip: str | None = None
    device: str | None = None
    path: str
    method: str | None = None
    referer: str | None = None
    status_code: int | None = None
    created_time: datetime


class VisitStats(BaseModel):
    total_visits: int
    today_visits: int
    unique_ips: int
    today_unique_ips: int
    page_views: int


class VisitLogList(BaseModel):
    items: list[VisitLogItem]
    total: int
    stats: VisitStats


def _clean_link(value: str | None) -> str | None:
    """只接受 http/https 外链，拒绝本机/内网与带引号的控制字符。"""
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    if len(text) > 1000:
        raise ValueError("链接过长")
    if re.search(r"[\s<>\"'`,]", text):
        raise ValueError("链接包含非法字符")
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError("链接必须以 http:// 或 https:// 开头")
    host = parts.netloc.rsplit("@", 1)[-1].lower()
    if host in ("localhost", "0.0.0.0", "[::1]") or host.startswith(("127.", "10.", "192.168.", "169.254.")):
        raise ValueError("链接不能指向本机或内网地址")
    if host.endswith(".local"):
        raise ValueError("链接不能指向内网主机名")
    return text


def _clean_tech(values: list[str]) -> list[str]:
    if len(values) > 12:
        raise ValueError("技术标签最多 12 个")
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = (raw or "").strip()
        if not item:
            continue
        if len(item) > 30:
            raise ValueError("单个技术标签最多 30 个字符")
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(item)
    return cleaned


class ProjectCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=100, pattern=PROJECT_SLUG_RE)
    title: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1, max_length=400)
    body: str = Field(min_length=1, max_length=20000)
    tech_stack: list[str] = Field(default_factory=list)
    source_url: str | None = Field(default=None, max_length=1000)
    demo_url: str | None = Field(default=None, max_length=1000)
    pinned: bool = False
    sort_order: int = Field(default=0, ge=0, le=9999)

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: str) -> str:
        slug = value.strip().lower()
        if slug in PROJECT_RESERVED_SLUGS:
            raise ValueError("这个 slug 是保留路径，请换一个")
        if slug.endswith("-") or "--" in slug:
            raise ValueError("slug 只能包含小写字母、数字和单个连字符")
        return slug

    @field_validator("title", "summary", "body")
    @classmethod
    def _text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("内容不能为空")
        return text

    @field_validator("tech_stack")
    @classmethod
    def _tech(cls, value: list[str]) -> list[str]:
        return _clean_tech(value)

    @field_validator("source_url", "demo_url")
    @classmethod
    def _links(cls, value: str | None) -> str | None:
        return _clean_link(value)


class ProjectUpdate(ProjectCreate):
    version: int = Field(ge=1)


class ProjectCardOut(BaseModel):
    slug: str
    title: str
    summary: str
    tech_stack: list[str] = Field(default_factory=list)
    cover_path: str | None = None
    pinned: bool = False
    published_at: datetime | None = None
    updated_at: datetime


class ProjectDetailOut(ProjectCardOut):
    body: str
    source_url: str | None = None
    demo_url: str | None = None


class ProjectListOut(BaseModel):
    items: list[ProjectCardOut]
    total: int
    page: int
    page_size: int


class ProjectAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    title: str
    summary: str
    body: str
    tech_stack: list[str] = Field(default_factory=list)
    source_url: str | None = None
    demo_url: str | None = None
    cover_path: str | None = None
    status: str
    published_at: datetime | None = None
    pinned: bool = False
    sort_order: int
    author_uid: str | None = None
    version: int
    created_at: datetime
    updated_at: datetime


class ProjectAdminList(BaseModel):
    items: list[ProjectAdminOut]
    total: int
    page: int
    page_size: int
