-- 上线前备份数据库，由部署方执行。重复执行安全；不删除账号、表或历史数据。
-- 如果旧库存在大小写不同但同名的账号，先人工消歧，再执行本迁移。
BEGIN;
ALTER TABLE users ALTER COLUMN email DROP NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username_lower ON users (lower(username));
COMMIT;
