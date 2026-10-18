# Agent Dev Platform

基于 [OpenHands Software Agent SDK](https://github.com/OpenHands/software-agent-sdk) 的本机 AI 开发工作台。创建空白项目或导入本地代码副本，输入自然语言需求，让 Agent 创建与修改代码；同一项目可继续对话，在工作区查看实际文件、工具输出、文本差异和静态网页预览。无需预先准备 Git 仓库。

**已实现：** 三栏工作台、独立项目与多轮开发消息、文件浏览、真实工具输出、变更对比、沙箱静态预览、UUID 任务状态、超时与取消清理、CLI、预置练习独立验收、Windows/Linux 无模型 CI。
**后续计划：** 交互式编辑/终端、后端应用预览、可选 GitHub 集成与角色协作。当前没有企业多租户、容器隔离或生产部署。

## 原理与贡献边界

```mermaid
flowchart LR
    A[空白项目 / 本地副本] --> B[自然语言开发需求]
    B --> C[返回任务 UUID / 后台执行]
    C --> D[有次数和时间上限的 SDK Worker]
    D --> E[文件编辑 / 命令执行]
    E --> F[公共回复 / 工具输出 / 文件差异]
    F --> G[浏览代码与预览 / 继续对话]
```

Agent、LLM、Conversation、编辑器和终端工具来自官方 SDK；本仓库新增任务管理、进程编排、验收规则、摘要策略、CLI、Web/API 与 CI。代码由学习者在 AI 助手辅助下搭建，不声明 SDK 原创、独立完成全部代码或企业生产部署。

**开发任务的“执行完成”不等于“测试通过”。** Worker 必须正常退出且 SDK 到达 finished；轮数耗尽、暂停或错误不能算完成。任意项目暂未接入独立测试编排，报告明确标记 `not_independently_verified`。工具输出是模型实际执行的检查证据，公共回复保留未验证内容。

原购物车练习保留在 `/practice`，仍要求固定测试未变、11 项实际执行、0 失败/错误/跳过及退出码 0。这个规则仅用于该练习。哈希校验不能代替恶意代码隔离。

## 本地启动

运行需要 [uv](https://docs.astral.sh/uv/) 和模型网络连接；uv 安装 Python 3.12。下面用 Git 获取平台源码，平台内创建空白项目无需 Git。依赖由 `uv.lock` 锁定，SDK/Tools 均为 1.55.1。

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

打开 [本机工作台](http://127.0.0.1:8011/)，点击“创建空白项目”，然后输入需求，例如“创建一个计数器网站，支持加一和归零”。左侧管理项目，中间继续开发对话，右侧切换文件、执行输出、变更与预览。后台一次只接收一个任务，繁忙时返回 409；关闭网页不会取消任务。

“导入本地文件夹”会复制支持的代码与资源到平台工作区，跳过隐藏文件、已知凭据文件及依赖目录；不会直接改原项目。限制为 500 个文件 / 5 MB，每个可浏览文件最多 256 KB。项目与实际文件在忽略目录 `projects/<UUID>/workspace`，对话轮次在 `runs/<UUID>`。

开发对话由平台保存需求与公共回复，每轮使用新 SDK 会话，带入最近 6 轮公共上下文和当前文件。这不是 SDK 完整内部状态恢复，不保存模型推理或完整 SDK 配置。文件只读浏览，执行输出为真实命令/结果节选，尚非交互终端。预览支持本地静态 HTML/CSS/JS/资源，使用不共享工作台权限的 iframe；不托管后端服务，禁用外网请求。沙箱中本地存储可能不可用，SDK 提示应用使用内存回退。

脚本隐藏启动服务，日志和本机控制信息保存在忽略目录 `.runtime`。`start-local.ps1 -Port 其他端口` 可换端口。服务仅监听 `127.0.0.1`。Linux/macOS 可在项目根目录执行 `uv run agent-dev-web --port 8011`，Ctrl+C 停止。

任务 JSON 保存在 `runs`，正常重启保留历史。异常终止后的 Web 未完成任务标记为 `server_interrupted`，需要重新提交，不会自动续跑；CLI 历史不被重启扫描改写。运行目录文件锁防止两个 Web 实例同时调度同一批任务。

| API | 用途 |
| --- | --- |
| `GET /health` | 存活与本机配置结构检查；不保证远端模型认证有效 |
| `POST /api/projects` | JSON `{"name":"项目名称"}` 创建空白项目；可选 `source_path` 导入本地副本 |
| `GET /api/projects`、`GET /api/projects/{id}` | 项目与已保存的开发轮次 |
| `POST /api/projects/{id}/messages` | JSON `{"text":"开发需求"}`，202 返回任务编号 |
| `GET /api/projects/{id}/files`、`file?path=...`、`changes` | 工作区文件、文本内容与最近一轮变更 |
| `GET /api/projects/{id}/preview/index.html` | 沙箱静态网页预览 |
| `POST /api/tasks` | JSON `{"task_name":"shopping-repair"}`，立即返回 202 与任务编号 |
| `GET /api/tasks`、`GET /api/tasks/{id}` | 历史与状态 |
| `GET /api/tasks/{id}/report`、`events`、`code` | 白名单报告、事件摘要、cart.py 对比 |
| `POST /api/tasks/{id}/cancel` | 请求取消，状态随后落盘 |

交互接口文档见 [本机 API 文档](http://127.0.0.1:8011/docs)。文件浏览仅接受项目内相对路径，工作台不提供任意宿主文件读取或直接 Shell API。停机脚本自动读取本机控制令牌，不必在聊天中发送。详见 [工作台设计](docs/superpowers/specs/2026-10-18-workbench-design.md) 与 [初版本地部署设计](docs/2026-10-18-local-deployment.md)。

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

- 当前全局一次执行一个单 Agent 任务，无排队和多 Agent 协作；Web 仅用于本机可信操作，无用户登录、权限体系和公网部署。
- 模型执行最多 12 轮、180 秒，前后验收各最多 30 秒；总耗时还含启动与清理。平台测试可以降低 worker 上限。
- 本地 Workspace 使用宿主机权限，**不是安全沙箱**，仅运行可信预置练习。路径检查、哈希与进程树清理都不是恶意代码防护。
- 任务目录不提交 Git。摘要不保存完整 prompt、工具参数/输出或完整 SDK 配置。子进程输出暂存在本机临时文件，结束后删除；故障报告仅记录类别和原因代码。
- 练习固定测试未覆盖所有输入类型；开发任务不自动套用练习测试，无通用成功率保证。静态预览不代表后端应用已经运行，有限文本快照不包含依赖、隐藏文件或完整大项目。

## 学习与开发

[设计](docs/design.md) · [实施计划](docs/implementation-plan.md) · [学习入口](docs/learning.md)

使用小分支、明确提交、PR 与 CI。CI 验证平台控制逻辑及离线 SDK 接口，不代替真实模型验证。
