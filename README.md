# Agent Dev Platform

基于 [OpenHands Software Agent SDK](https://github.com/OpenHands/software-agent-sdk) 的编码任务运行器，是自主协作平台的第一阶段。当前支持一个教学任务：让 Agent 修复购物金额计算程序，由平台独立运行固定测试并判断是否通过。

**已实现：** UUID 任务目录、状态转换、SDK 工具调用、事件摘要、超时与取消清理、独立验收、CLI、Windows/Linux 无模型 CI。
**后续计划：** 任务 API、页面、角色分工与多 Agent 协作。当前没有企业多租户、容器隔离或生产部署。

## 原理与贡献边界

```mermaid
flowchart LR
    A[CLI 创建任务] --> B[复制教学夹具]
    B --> C[独立进程记录初始测试]
    C --> D[有次数和时间上限的 SDK Worker]
    D --> E[检查固定测试哈希]
    E --> F[新进程重新验收]
    F --> G[任务状态与 JSON 报告]
```

Agent、LLM、Conversation、编辑器和终端工具来自官方 SDK；本仓库新增任务管理、进程编排、验收规则、摘要策略、CLI 与 CI。代码由学习者在 AI 助手辅助下搭建，不声明 SDK 原创、独立完成全部代码或企业生产部署。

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

- 当前一次执行一个单 Agent 任务，尚无队列、Web 服务或多 Agent 协作。
- 模型执行最多 12 轮、180 秒，前后验收各最多 30 秒；总耗时还含启动与清理。平台测试可以降低 worker 上限。
- 本地 Workspace 使用宿主机权限，**不是安全沙箱**，仅运行可信预置练习。路径检查、哈希与进程树清理都不是恶意代码防护。
- 任务目录不提交 Git。摘要不保存完整 prompt、工具参数/输出或完整 SDK 配置。子进程输出暂存在本机临时文件，结束后删除；故障报告仅记录类别和原因代码。
- 固定测试未覆盖所有 Python 输入类型、并发、断电恢复与任意项目。

## 学习与开发

[设计](docs/design.md) · [实施计划](docs/implementation-plan.md) · [学习入口](docs/learning.md)

使用小分支、明确提交、PR 与 CI。CI 验证平台控制逻辑及离线 SDK 接口，不代替真实模型验证。
