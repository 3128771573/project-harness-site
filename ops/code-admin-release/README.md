# 后台代码库与工程兼容专项发布

固定基线：线上前端0.36.1/后端0.21.0 → 前端0.37.0/后端0.22.0。不得直接用于后续其他版本。

默认/`--prepare`仅只读核对线上版本、输入白名单、构建时间、保护配置、公网模式和容器基线，在忽略的 `.deploy-work/code-admin-release/` 打包。应用变化涉及前后端，不使用前端单独入口。

```powershell
& backend/.venv/Scripts/python.exe ops/code-admin-release/prepare.py --prepare
& backend/.venv/Scripts/python.exe ops/code-admin-release/prepare.py --deploy
```

`--deploy`需既有用户授权，本次用户已长期明确允许日常修改直接上线。流程在服务器私有目录备份原环境、数据库和源码，顺序构建候选，用新建隔离PostgreSQL和合成账户检查权限/项目快照/图片/多语言/统计与原开关、订单和会话，再按发布锁和维护规则切换，仅关闭本次自动维护。不登录生产管理员或向生产写测试内容。

后台新增字段均在内容JSON内，无新表或既有表DDL；图片不放公网uploads，原保护配置、端口、密钥、数据库/状态容器及其他后端文件必须不变。源码归属和真实检查见 [交付](../../docs/code-admin-20261108.md)。

备份为 `/data/harness/backups/code-admin-<发布号>/`，rollback.sh只恢复应用，不回灌数据库或移除新内容。旧模型不识别新JSON字段，因此回滚后不要用旧编辑器保存已有扩展字段的内容。失败或状态未知保留本次维护，不能批量清理其他维护规则。
