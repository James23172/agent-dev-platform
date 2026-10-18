# Agent Dev Platform

基于 [OpenHands Software Agent SDK](https://github.com/OpenHands/software-agent-sdk) 的编码任务运行器，是自主协作平台的第一阶段。当前支持一个教学任务：让 Agent 修复购物金额计算程序，由平台独立运行固定测试并判断是否通过。

**已实现：** UUID 任务目录、状态转换、SDK 工具调用、事件摘要、超时与取消清理、独立验收、CLI、本机 Web 页面与任务 API、Windows/Linux 无模型 CI。
**后续计划：** 角色分工与多 Agent 协作。当前没有企业多租户、容器隔离或生产部署。

## 原理与贡献边界

```mermaid
flowchart LR
    A[CLI 或 Web 创建任务] --> B[复制教学夹具]
    B --> C[独立进程记录初始测试]
    C --> D[有次数和时间上限的 SDK Worker]
    D --> E[检查固定测试哈希]
    E --> F[新进程重新验收]
    F --> G[任务状态与 JSON 报告]
```

Agent、LLM、Conversation、编辑器和终端工具来自官方 SDK；本仓库新增任务管理、进程编排、验收规则、摘要策略、CLI、Web/API 与 CI。代码由学习者在 AI 助手辅助下搭建，不声明 SDK 原创、独立完成全部代码或企业生产部署。

Agent 说“完成”不会直接使任务成功。必须满足固定测试未变、11 项实际执行、0 失败、0 错误、0 跳过及退出码 0。哈希检查用于发现练习中的测试改动，不能抵抗恶意代码或代替安全隔离。

## 本地启动

需要 Git、[uv](https://docs.astral.sh/uv/) 和网络；uv 安装 Python 3.12。依赖由 `uv.lock` 锁定，SDK/Tools 均为 1.55.1。

```powershell
git clone https://github.com/James23172/agent-dev-platform.git
cd agent-dev-platform
git switch feat/sdk-runner
uv sync --python 3.12 --locked --extra dev
uv run pytest tests -q
uv run ruff check .
```

仓库初始为私有，克隆需要所属账号的权限。第一版在 `feat/sdk-runner`，通过 PR 审阅后合入 `main`。

### Windows 网页部署

先按下面的认证说明完成本机配置。订阅模式可复制 `local-settings.example.json` 为 `local-settings.json`，填写模型和已有 SDK 持久化根目录；该文件被 Git 忽略，只放非敏感配置，不放令牌或 Key。配置文件中的值优先于同名进程环境变量。

```powershell
.\scripts\start-local.ps1
.\scripts\status-local.ps1
# 不使用时停止；同时取消活动任务并清理其子进程
.\scripts\stop-local.ps1
```

打开 [本机工作台](http://127.0.0.1:8011/)，点击“新建并运行任务”。页面展示任务状态、修复前后测试、固定测试校验、代码对比与 SDK 事件摘要。后台一次只接收一个任务，繁忙时返回 409；关闭网页不会取消任务。

脚本隐藏启动服务，日志和本机控制信息保存在忽略目录 `.runtime`。`start-local.ps1 -Port 其他端口` 可换端口。服务仅监听 `127.0.0.1`。Linux/macOS 可在项目根目录执行 `uv run agent-dev-web --port 8011`，Ctrl+C 停止。

任务 JSON 保存在 `runs`，正常重启保留历史。异常终止后的 Web 未完成任务标记为 `server_interrupted`，需要重新提交，不会自动续跑；CLI 历史不被重启扫描改写。运行目录文件锁防止两个 Web 实例同时调度同一批任务。

| API | 用途 |
| --- | --- |
| `GET /health` | 存活与本机配置结构检查；不保证远端模型认证有效 |
| `POST /api/tasks` | JSON `{"task_name":"shopping-repair"}`，立即返回 202 与任务编号 |
| `GET /api/tasks`、`GET /api/tasks/{id}` | 历史与状态 |
| `GET /api/tasks/{id}/report`、`events`、`code` | 白名单报告、事件摘要、cart.py 对比 |
| `POST /api/tasks/{id}/cancel` | 请求取消，状态随后落盘 |

交互接口文档见 [本机 API 文档](http://127.0.0.1:8011/docs)。页面与接口均不接收任意命令、路径或模型凭据。停机控制接口需要本机随机控制令牌，脚本自动读取，不必在聊天中发送。架构与验证范围见 [本地部署设计](docs/2026-10-18-local-deployment.md)。

### 已有 SDK 订阅认证

本机完成官方 SDK/OpenHands 登录后，将 `OH_PERSISTENCE_DIR` 指向已有持久化根目录，其下应有 `auth`。平台通过 SDK 原生存储读取和刷新认证，不复制令牌，不在失败时自动切换认证方式，也不启动交互登录。

```powershell
$env:AGENT_DEV_MODEL = "你的可用模型名称"
$env:AGENT_DEV_AUTH_MODE = "subscription"
$env:OH_PERSISTENCE_DIR = "C:\path\to\existing-openhands-state"
uv run agent-dev run shopping-repair
```

### API Key 认证

模型名和 Key 只放在进程环境。下面使用隐藏输入；不要把 Key 写入 Git、任务 JSON 或聊天。模型使用 SDK 提供方路由，此版本暂未提供自定义 API Base URL 参数。

```powershell
$env:AGENT_DEV_MODEL = "提供方/模型名称"
$env:AGENT_DEV_AUTH_MODE = "api_key"
$secretInput = Read-Host "API Key" -AsSecureString
$env:AGENT_DEV_API_KEY = [System.Net.NetworkCredential]::new("", $secretInput).Password
uv run agent-dev run shopping-repair
Remove-Item Env:AGENT_DEV_API_KEY
```

Linux 用 `export` 设置相同变量。CI 不调用模型，也不需要模型凭据。

## 查看与重复验收

CLI 输出任务 UUID、状态与完整任务目录。默认保存在当前目录的 `runs/<UUID>/`，不进入 Git。

| 文件 | 含义 |
| --- | --- |
| `task.json` | 任务状态、时间、失败原因代码 |
| `workspace/cart.py` | 本次 Agent 修改后的程序 |
| `before.json` / `after.json` | 修复前/后真实计数；未进入最终验收则无 after |
| `report.json` | 总报告，区分 `sdk_agent` 与测试专用 `test_worker` |
| `test-hashes.json` | 固定测试初始 SHA-256 |
| `events.jsonl` | 事件类型、工具名、调用 ID、可用的退出码摘要 |
| `worker-config.json` | 非敏感配置，不含 Key/令牌；含本机认证目录路径 |

```powershell
uv run agent-dev verify <任务UUID>
uv run agent-dev --runs-dir "C:\path with spaces\runs" run shopping-repair
```

`verify` 只接受预置任务规范 UUID，对照源夹具测试哈希，写入 `reverification.json`；不会改写原运行历史。退出码：成功 0、任务/验收失败 1、配置/参数错误 2、取消 130。

## 已验证结果

2026-10-17 在 Windows/Python 3.12 使用现有订阅完成一次真实 SDK 任务：初始 11 项中 6 项失败，修复后 11 项通过，固定测试哈希未变；再次独立验收通过。约 43 秒，worker 退出码 0。这是单次预置练习的证据，不是通用编码能力评分。详见 [验收记录](docs/verification.md)。

## 限制

- 当前一次执行一个单 Agent 任务，无排队和多 Agent 协作；Web 仅用于本机可信操作，无用户登录、权限体系和公网部署。
- 模型执行最多 12 轮、180 秒，前后验收各最多 30 秒；总耗时还含启动与清理。平台测试可以降低 worker 上限。
- 本地 Workspace 使用宿主机权限，**不是安全沙箱**，仅运行可信预置练习。路径检查、哈希与进程树清理都不是恶意代码防护。
- 任务目录不提交 Git。摘要不保存完整 prompt、工具参数/输出或完整 SDK 配置。子进程输出暂存在本机临时文件，结束后删除；故障报告仅记录类别和原因代码。
- 固定测试未覆盖所有 Python 输入类型、并发、断电恢复与任意项目。

## 学习与开发

[设计](docs/design.md) · [实施计划](docs/implementation-plan.md) · [学习入口](docs/learning.md)

使用小分支、明确提交、PR 与 CI。CI 验证平台控制逻辑及离线 SDK 接口，不代替真实模型验证。
