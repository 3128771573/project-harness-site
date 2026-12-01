from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    DATABASE_URL: str = "postgresql+asyncpg://harness:harness_dev_pw@localhost:5432/harness"
    JWT_SECRET: str = "change-me-in-prod-please"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    CORS_ORIGINS: str = "http://localhost:8080"
    UPLOAD_DIR: str = "/app/uploads"
    MAX_AVATAR_SIZE: int = 2 * 1024 * 1024
    SUPERADMIN_USERNAME: str = ""
    SUPERADMIN_PASSWORD: str = ""
    SUPERADMIN_EMAIL: str = ""
    # Dedicated 32-byte base64 key. Keep it outside DB backups; never rotate without re-encryption.
    ORDER_DATA_KEY: str = ""
    ORDER_ATTACHMENT_QUOTA_MB: int = Field(256,ge=1,le=1024)
    ORDER_PUBLIC_BASE_URL: str = ""

    # --- 运维与性能相关 ---
    VISIT_LOG_ENABLED: bool = True  # 仅控制可选 PAGE 分析，不关闭 API 安全运行记录
    VISIT_LOG_RETENTION_DAYS: int = 30  # 访问记录保留天数，<=0 永久保留
    LOGIN_LOG_RETENTION_DAYS: int = 365
    AUDIT_LOG_RETENTION_DAYS: int = 365
    SECURITY_LOG_MIN_DAYS: int = 200  # 工程余量；有效下限不会小于 200 天
    CLEANUP_INTERVAL_HOURS: int = 6  # 清理协程间隔
    VISITS_STATS_CACHE_SECONDS: int = 30  # 访问统计聚合缓存
    SYSTEM_STATUS_CACHE_SECONDS: int = 5  # 系统监控采样缓存（网络速率需两次采样，采集较慢）

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def log_retention(self) -> dict[str, int | bool]:
        """公开有效期限，不暴露环境配置；0 表示配置为长期保留。"""
        floor = max(200, self.SECURITY_LOG_MIN_DAYS)
        def effective(days: int) -> int:
            return max(floor, days) if days > 0 else 0
        return {
            "page_enabled": self.VISIT_LOG_ENABLED,
            "page_days": max(0, self.VISIT_LOG_RETENTION_DAYS),
            "security_days": effective(self.VISIT_LOG_RETENTION_DAYS),
            "login_days": effective(self.LOGIN_LOG_RETENTION_DAYS),
            "audit_days": effective(self.AUDIT_LOG_RETENTION_DAYS),
        }


settings = Settings()
