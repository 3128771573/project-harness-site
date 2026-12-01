-- 004 作品条目：个人作品展示（公开只读 + 后台草稿/发布/归档）
-- 幂等：可重复执行；表已由应用 create_all 创建时这里只补索引。
BEGIN;

CREATE TABLE IF NOT EXISTS project_entries (
    id VARCHAR(36) PRIMARY KEY,
    slug VARCHAR(100) NOT NULL,
    title VARCHAR(100) NOT NULL,
    summary VARCHAR(400) NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    tech_stack JSON NOT NULL DEFAULT '[]',
    source_url VARCHAR(1000),
    demo_url VARCHAR(1000),
    cover_path VARCHAR(255),
    status VARCHAR(16) NOT NULL DEFAULT 'draft',
    published_at TIMESTAMPTZ,
    pinned BOOLEAN NOT NULL DEFAULT FALSE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    author_uid VARCHAR(36) REFERENCES users(uid),
    version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_project_entries_slug ON project_entries (slug);
CREATE INDEX IF NOT EXISTS ix_project_entries_status ON project_entries (status, published_at);
CREATE INDEX IF NOT EXISTS ix_project_entries_order ON project_entries (pinned, sort_order);

COMMIT;
