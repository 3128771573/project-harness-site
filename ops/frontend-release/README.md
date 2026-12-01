# 受控前端发布入口

此目录从项目已使用的前端候选/备份/回滚流程整理而来，不依赖被忽略的 `.deploy-work` 脚本。先读 [协同指南](../../docs/AGENT-COLLABORATION.md) 和 [根协作约束](../../AGENTS.md)。

适用范围只有 `frontend` 应用。需要本机 Python 3.11+、OpenSSH、已正确配置并验证主机指纹的 `harness` SSH 别名，以及刚完成构建和相关验收的 `frontend/dist`。

从仓库根目录执行；当前机器可用 `backend/.venv/Scripts/python.exe`：

```powershell
& backend/.venv/Scripts/python.exe ops/frontend-release/release.py --help
& backend/.venv/Scripts/python.exe ops/frontend-release/release.py --prepare
```

默认与 `--prepare` 相同：读取服务器源码哈希、容器元数据、健康版本与磁盘空间，在 `.deploy-work/frontend-release/` 生成包和清单；不上传、不启用维护、不改变容器。准备编号不是已上线编号。

已有明确发布授权、文件已冻结且验收完成后：

```powershell
& backend/.venv/Scripts/python.exe ops/frontend-release/release.py --deploy
```

`--deploy` 重新预检和打包，不复用旧准备包；上传独立暂存文件，由服务器已有维护包装器取得发布锁、开启本次自动维护，再备份、构建候选、验证完整资源哈希和健康、替换前端、复核保护配置及其他容器。正常结束仅关闭本次自动维护。

运行输出不是浏览器验收的替代。完成后仍需检查可用性、实际页面及本次功能，并更新交接。失败保留维护，回滚只恢复前端，不导入数据库备份。

重要限制：后端期望版本来自本地 `backend/app/main.py`，与服务器不同会停止。构建早于输入、版本锁不同、端口改变、容器不运行、磁盘少于 2 GiB、并发发布或基线漂移均会停止。先调查原因，不删除保护断言。脚本不检查你的完整业务验收、授权或源码中的所有敏感信息，这些仍需发布者核查。

2026-10-27 更新：识别且保持已确认的 public/offline 模式，public 只允许现有 80/443 与回环 8080，状态回环 8082，后端/数据库无宿主机端口；额外端口仍拒绝。候选与切换后的资源检查读取公开功能状态，关闭时要求实验、查询、旧查询页与 `/play/` 返回 403，其他资源仍核对哈希。8 项离线保护测试及 Bash 语法检查通过。本次前后端联合上线使用专项入口，不能据此声称当前修改过的日常入口已执行过正式发布。

产物与锁：`.deploy-work/frontend-release/`；本地锁 `release.lock`，服务器锁 `/data/harness/deploy-maintenance.lock`。锁残留先确认相关进程确已结束。备份沿用已使用的 `showcase-<发布号>` 前缀，位于 `/data/harness/backups/`。不能用准备包的编号去推断实际生产版本。

可在根目录执行 `python ops/frontend-release/test_release_guards.py` 做离线防误操作检查。整理后入口已做 Python/Bash 语法检查、默认不发布/版本不符/构建过期/公开映射拒绝等保护测试，以及真实只读 `--prepare`；首次实际 `--deploy` 已在本次获授权的终端更新中完成：发布 `20261025-111150`、前端 0.26.0 / 后端保持 0.19.2，候选与切换后 123 资源哈希和 31 项匿名实站检查通过，维护正常关闭；见 [交付](../../docs/terminal-update-20261025.md)。后续仍须针对实际改动重新验收。
