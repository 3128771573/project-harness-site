# 可选浏览器回归

2026-11-08 独立阅读更新：`code-reader-smoke.cjs` 使用本机生产预览5177及模拟接口，1440/390/320检查默认简洁、文件/模式切换只请求1次且组件持续存在、README安全预览、阅读外观、2500行虚拟渲染及完整复制、折叠运行指南与统计选择。旧code-library-smoke同步移除前台统计开关预期并保持后台流程检查。截图位于忽略的 `.test-artifacts/code-reader/`。

2026-11-08 `code-library-smoke.cjs`：本机Vite5177与合成API，1440浅色/390深色，检查大厅、详情、安全代码展示、复制/统计选择/运行指南、后台保存/分享失败回退/二维码/统计。使用已有playwright-core及Edge，不连接生产账号；截图位于忽略的 `.test-artifacts/code-library/`。后端专项 `tests/test_code_library.py` 仅使用隔离数据库。

2026-11-04 FOC接入：`node tests/foc-lab/engine.test.cjs` 运行移植包9项纯数学检查；`foc-entry-smoke.cjs` 在本机5177生产预览检查1440/390/320宽度的首页入口、工作台仿真/参数/主题、进度保留及返回主站。接口模拟，不连接生产账号；截图位于忽略的 `.test-artifacts/foc-entry/`。

2026-11-04 首屏优化：`node --test tests/entry-requests.test.mjs` 验证一次性请求、账号匹配及维护/失败结果；`entry-weather-smoke.cjs` 验证手机/桌面天气代码延后下载、城市控件及下载失败提示。`entry-performance-smoke.cjs` 在本机5177生产预览测量主体显示及资源体积（390px、150ms延迟、200KB/s、CPU4倍减速、模拟API180ms），支持 ENTRY_METRIC_LABEL/ENTRY_METRIC_RUNS，默认3次，结果保存于忽略的 `.test-artifacts/entry-performance/`；不能当作公网测速。浏览器脚本通过已有NODE_PATH指向playwright-core后直接node运行。

2026-11-01 `navigation-continuity-smoke.cjs`：生产预览5177（HARNESS_PREVIEW_URL可设）、合成接口、直接node运行。验证导航/搜索/页脚DOM跨页保留、主题及几何一致、站点请求合并与短缓存、手机断点、返回滚动、慢加载取消、开关更新及首页快捷按钮。不对生产运行真实API用例，截图位于忽略的 `.test-artifacts/navigation-continuity/`。

2026-10-31 `subdomain-visits-smoke.cjs`：本机模拟接口，验证子域站点/HTTP类型筛选、详情/CSV、失败保留重试及普通管理员不可见；390浅色/1440深色与admin角色均通过。旧admin-logs-smoke 44项保持。实际采集与IP信任由独立PG/nginx候选校验，不对生产运行危险浏览器测试。

2026-10-31 `receipt-scans-smoke.cjs`：本机 Vite5176（可设 HARNESS_PREVIEW_URL）+ playwright-core/Edge，以模拟接口验证320/390/1440px、重复扫码脱敏历史、两步签收、已签收/完成/取消不展示表单、失败重试与禁止GPS；不访问生产订单。运行 `node tests/receipt-scans-smoke.cjs`。实际并发与验证码另在独立 PostgreSQL 候选验证，见 [专项交付](../../docs/receipt-scans-20261031.md)。

2026-10-31 `order-shortlinks-smoke.cjs`：使用本机 Vite（默认 127.0.0.1:5176，可设 HARNESS_PREVIEW_URL）及 playwright-core/Edge，验证普通/专用/签收短链、完整片段、不转发主站凭据、失败回退、SVG/PDF 与原下载审计；390 浅色和 1440 深色均通过。运行 `node tests/order-shortlinks-smoke.cjs`；全部接口模拟，不创建真实订单或短链。产物在已忽略的 `.deploy-work/order-shortlinks/`。既有 `orders-regression.cjs` 模拟站点资料补齐公开交互开关，19 项通过。

2026-10-30 `nav-appearance-smoke.cjs` 45项模拟检查，含开关两态、触屏/键盘搜索、欢迎遮挡、外观保存与失败草稿。`node tests/site-appearance-colors.test.mjs` 17项颜色对比与路径验证。后端 `tests/test_appearance.py` 使用隔离SQLite，联合发布另跑独立PG候选，生产不写测试外观。

2026-10-29 当前 `welcome-smoke.cjs`（26 项）验证 IP 欢迎条的会话记忆、暂停/关闭与布局；`home-weather-smoke.cjs`（35 项）验证独立天气、并行 IP 查询、共享缓存、手动城市、预报/空气质量独立失败、缺省状态及六组主题布局，并使任何设备定位调用直接报错。均使用 `playwright-core` 在本机预览直接执行，外部请求全部拦截。旧 `welcome-location-smoke.cjs` 已随 GPS 功能移除，不能恢复其两步定位功能。`search-metadata-smoke.cjs`（23 项）验证初始 HTML、标准图标、路由和异步更新后的搜索标题/摘要。模拟结果不代表第三方实际连通。


2026-10-25 新增 `lookup-routes-regression.cjs`（28 项，模拟接口）：验证 `/lookup`、旧分享/打印卡链接迁移与编号保留、显式确认、真实人民币/收退款说明、隐私范围、新授权头与 320/390/1440px 两种主题。通过 `node ops/run-browser-fixture.cjs frontend/tests/lookup-routes-regression.cjs` 从根目录运行，依赖设置与其他模拟用例一致，不能连接生产 API。

2026-10-23 缺陷回归新增 `public-account-audit-smoke.cjs`、`admin-security-usability-smoke.cjs`、`orders-regression.cjs`、`maintenance-editor-regression.cjs`、`availability-storage-regression.cjs`。接口均使用隔离模拟数据；设置 `HARNESS_PREVIEW_URL=http://127.0.0.1:5174` 后可对生产构建运行，覆盖慢保存/草稿、错误翻页、未提交筛选、链接竞态、维护目标快照、账号切换与禁用存储。不需要真实账号。

`auth-races.test.mjs` 验证真实 Axios 拦截器的并发刷新、跨账号旧响应、多标签刷新和业务成功响应保留。在 frontend 中先执行 `node node_modules/esbuild/bin/esbuild tests/auth-races.test.mjs --bundle --platform=node --format=esm --packages=external --outfile=.test-artifacts/auth-races.test.mjs`，再执行 `node --test .test-artifacts/auth-races.test.mjs`。使用已有构建工具，没有新增应用依赖。

`maintenance-status-smoke.cjs`（40 项）同样只能对独立本机 QA 后端运行，修改隔离维护规则并在 finally 解除；与其他真实 API 用例顺序运行。覆盖全站/账号限制、自动窗口开始和结束、取消跳转、断网保留已打开页面、公开原因隔离及三类页面的 24 组主题/宽度布局。结果在 `.test-artifacts/maintenance-status/`。

`website-admin-smoke.cjs`（42 项）和 `session-security-smoke.cjs`（36 项）需要独立本机 QA 后端与 `qa_owner` 测试账号，连接真实隔离 SQLite API。**不要对生产运行，不要并行运行**：安全用例会按 IP 结束其他会话。分别验收公告全流程和双浏览器安全提示、单会话/密码复核/强制下线/安全审计。结果在 `.test-artifacts/website-admin/`、`.test-artifacts/session-security/`；地图注入示例不代表真实定位。

`node tests/showcase-privacy-smoke.cjs` 使用 `playwright-core` 与 Edge，测试 API 全部模拟，场景预览用真实 SVG/WebGL；覆盖隐私默认关闭/主动允许/撤回/跨标签同步/存储失败、卡片预览生命周期、触屏与减少动态效果、无 WebGL/节省流量回退和五类公开页的 40 组布局。建议针对生产构建执行：先构建，再 `vite preview --host 127.0.0.1 --port 5174`。结果与截图写入 `.test-artifacts/showcase-privacy/`。

`node --test tests/static-page-syntax.test.mjs` 检查 `public/play/*.html` 内联脚本语法（Vite 不会转换或检查这些静态脚本）。

`node tests/contact-smoke.cjs` 使用模拟联系方式验证 GitHub 安全属性、mailto 编码、剪贴板成功/拒绝回退、手机布局、终端/快捷菜单、延迟加载深链接焦点及空/危险配置隐藏；不打开外部网页或发送邮件。

`node tests/quality-smoke.cjs` 沿用下述环境，使用模拟接口验证公安/联系设置、实际隐私期限、作品预览与未保存提醒、409 保留输入、编辑保持页码、归档恢复、权限、404 和手机布局；测试资料与号码均为隔离示例，不写生产。

`workspace-smoke.cjs` 需要可用的 Playwright 和 Chromium/Edge。测试会启动隔离浏览器、模拟 API，不连接生产账号或数据库。

1. 启动 `npm run dev -- --host 127.0.0.1`。
2. 在已安装 Playwright 的 Node 环境运行 `node tests/workspace-smoke.cjs`。也可通过 `NODE_PATH` 指向已有 Playwright 包目录；这不是应用运行依赖。
3. 可选设置 `HARNESS_BROWSER_PATH` 为浏览器可执行文件绝对路径，`HARNESS_PREVIEW_URL` 为本地预览地址。

截图写入已忽略的 `.test-artifacts/`，用户名、IP、密码均为测试数据。覆盖资料、设备、主题、后台账号、确认/取消、失败重试、手机导航、未保存修改和公开主页。

账号页面回归还覆盖搜索/清空、右侧详情、当前账号保护、权限修改取消、停用确认、重置密码、一次性凭据、新建表单清空、角色卡片、浅色/深色及手机卡片布局。

`node tests/home-smoke.cjs` 验证新主页：help/ls/about/theme/enter/clear、命令历史、未知命令及文本转义、无需命令即可浏览、个人空间登录跳转、保存的主题、320/390/768/1024/1440 宽度、减少动态效果、鼠标停止后的动画空闲及离页取消。截图同样写入 `.test-artifacts/`。无新增运行依赖，测试使用模拟 API。

0.14 增加粒子实际绘制/暂停/持久化、首屏外及快捷面板暂停、静态光点、终端折叠菜单、Tab 补全、清屏、快捷搜索排序/空结果/键盘选择/焦点恢复及跳转；关闭粒子后验证动画空闲，离页后验证无遗留帧请求。

- `admin-logs-smoke.cjs`：三类日志的筛选、分页、详情、CSV公式防护、JSON范围、读取失败保留与重试、服务端访问搜索、手机/明暗主题；合成数据，不登录生产。旧 `admin-polish-smoke.cjs` 转为该测试兼容入口。
