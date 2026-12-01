-- 003: 后台性能相关索引（幂等，可重复执行）
-- 访问/登录/审计日志都是"按时间倒序分页 + 按时间清理"的访问模式，
-- 没有 created_time 索引时每次翻页都要全表扫描排序。
BEGIN;

CREATE INDEX IF NOT EXISTS ix_visit_logs_created_time ON visit_logs (created_time);
CREATE INDEX IF NOT EXISTS ix_visit_logs_created_ip ON visit_logs (created_time, ip);
CREATE INDEX IF NOT EXISTS ix_visit_logs_method ON visit_logs (method);
CREATE INDEX IF NOT EXISTS ix_login_logs_created_time ON login_logs (created_time);
CREATE INDEX IF NOT EXISTS ix_login_logs_success_created ON login_logs (success, created_time);
CREATE INDEX IF NOT EXISTS ix_audit_logs_created_time ON audit_logs (created_time);
CREATE INDEX IF NOT EXISTS ix_users_created_time ON users (created_time);

COMMIT;
