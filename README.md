# Agent Dev Platform

基于 [OpenHands SDK](https://github.com/OpenHands/software-agent-sdk) 的本机 AI 开发工作台。创建空白项目或导入本地副本，输入需求，查看代码、工具输出、文件差异与静态预览；每轮开发后由平台独立自动验收。无需预先准备 Git 仓库。

## 启动

需要 [uv](https://docs.astral.sh/uv/)、Node.js 20+、npm、可用模型认证。Python 3.12、SDK/Tools 1.55.1、Playwright 1.62.1 由锁文件固定。

```powershell
git clone https://github.com/James23172/agent-dev-platform.git
cd agent-dev-platform
git switch feat/sdk-runner
uv sync --python 3.12 --locked --extra dev
npm ci --ignore-scripts --no-audit --no-fund
```

仓库目前为私有，克隆需要账号权限。订阅模式将 `local-settings.example.json` 复制为 `local-settings.json`，填写模型名与已有 SDK 持久化根目录（含 auth 文件夹）。设置文件被 Git 忽略，不放 Key 或令牌。SDK 读取原有认证，不复制认证文件。

API Key 模式在启动服务的进程环境设置 `AGENT_DEV_MODEL`、`AGENT_DEV_AUTH_MODE=api_key`、`AGENT_DEV_API_KEY`。不在网页或聊天发送凭据；本机配置文件中的同名非敏感设置优先于环境变量。自定义 API Base URL 暂未开放。

Windows 浏览器验收使用系统 Edge；启动脚本同步 Python/npm 依赖并隐藏启动服务：

```powershell
.\scripts\start-local.ps1
.\scripts\status-local.ps1
.\scripts\stop-local.ps1
```

打开 [本机工作台](http://127.0.0.1:8011/)。点击“创建空白项目”或选择已有项目后输入需求；也可导入本地文件夹副本。导入最多500个支持的文件/5MB，每文件最多256KB，跳过隐藏文件、已知凭据和依赖目录。不会直接修改原文件夹。

Linux 安装 Chromium 后启动：

```bash
npx playwright install --with-deps chromium
uv run agent-dev-web --port 8011
```

`agent-dev` 是相同服务入口。仅监听127.0.0.1；静态预览不托管后端进程。文件和执行输出只读。

## 自动验收怎么工作

```mermaid
flowchart LR
    A[用户需求与已保存规则] --> B[固定本轮规则与已有测试哈希]
    B --> C[SDK 编辑代码]
    C --> D[平台保存待检文件副本]
    D --> E[独立浏览器 / Python 测试进程]
    E --> F[通过 / 失败 / 待人工验收]
    F --> G[逐项报告 / 后续开发]
```

每轮 Agent 正常结束后自动进入“验收中”。在右侧**验收**页查看结果；**立即验收**重新检查当前文件，不调用模型。历史任务不会自动改写为通过。

| 检查方式 | 实际检查内容 | 通过范围 |
| --- | --- | --- |
| 网页基础检查 | 真实浏览器在隔离 iframe 加载 index.html、确认可见内容、检查脚本和资源错误 | 仅基础运行，不代表业务功能全部正确 |
| 网页功能规则 | 按顺序检查完整文字、点击具名按钮、填写带标签或占位提示的输入框 | 仅已配置的步骤与预期结果 |
| Python 项目测试 | 在干净副本、新进程运行 unittest discover，记录实际数量/失败/错误/跳过 | 项目已有或新增测试覆盖的范围 |

自动模式优先识别根目录 index.html，否则识别 Python 文件；配置浏览器步骤时必须进行浏览器验收。未知项目、缺少浏览器、找不到测试或缺少网页入口显示“待人工验收”，不算通过。测试失败、跳过、脚本异常、资源错误会失败；超时和取消有独立状态。

**设置功能规则**示例：检查文字“0” → 点击按钮“加一” → 检查文字“1” → 点击按钮“归零” → 检查文字“0”。无需编写浏览器脚本。规则保存在工作区之外，开始开发时固定；运行中禁止修改。

已有 Python 测试和影响其发现的包入口文件在开发前记录哈希，被修改/删除则拒绝通过。新增的模型测试仍是项目测试，不等于独立人类需求。哈希和浏览器检查不构成恶意代码安全沙箱，也不证明任意自然语言要求全部满足。

## 项目、会话和报告

项目在忽略目录 `projects/<项目UUID>/workspace`；规则在对应项目目录的 `acceptance-policy.json`。每轮使用新的 SDK Conversation，带入最近六轮真实开发公共上下文及当前文件；手动验收记录不占用这六轮。不是 SDK 内部轨迹恢复，不记录推理或完整 SDK 配置。

`runs/<任务UUID>` 保存任务JSON、公共事件、变化快照、固定验收规则、待检文件副本、`acceptance.json`与总`report.json`，不进入Git。服务日志/停机控制信息在忽略目录`.runtime`。

全局只执行一个开发或验收任务，忙时409。关闭网页不取消；停止服务会请求取消并清理子进程。异常退出后，下次启动将未完成的Web任务标记失败，需要重新提交。无自动进程恢复。

SDK 最多12轮/180秒，独立验收最多45秒，另含复制与清理时间。开发任务仅在SDK到达finished且独立验收通过后为succeeded；无法验收为needs_review。

## API

| API | 用途 |
| --- | --- |
| `GET /health` | 存活、配置结构与活动任务，不代表远端认证有效 |
| `POST /api/projects` | name创建空白项目，可选source_path导入副本 |
| `GET /api/projects`、`GET /api/projects/{id}` | 项目与轮次历史 |
| `POST /api/projects/{id}/messages` | text提交开发需求，202返回UUID |
| `GET/PUT /api/projects/{id}/acceptance` | 查看/保存auto、browser或python规则 |
| `POST /api/projects/{id}/verify` | 独立重新验收，202返回UUID |
| `GET /api/projects/{id}/files`、`file?path=...`、`changes` | 文件、文本、差异 |
| `GET /api/projects/{id}/preview/index.html` | 沙箱静态预览 |
| `GET /api/tasks/{id}`、`report`、`events` | 状态、报告、允许展示的事件 |
| `POST /api/tasks/{id}/cancel` | 取消活动任务 |

规则格式：`{"mode":"browser","steps":[{"action":"click","text":"加一"},{"action":"text","text":"1"}]}`。输入步骤使用`action=fill`，text为标签/占位提示，value为填写内容。项目内相对路径有范围检查。主API不开放CORS，停机需本机控制令牌。接口文档见 [本机 /docs](http://127.0.0.1:8011/docs)。

旧固定练习已从产品、接口、CLI、源代码和安装包移除；旧忽略运行文件及历史学习记录保留，不再显示在当前任务API。

## 开发与验证

```powershell
$env:AGENT_DEV_BROWSER_TESTS = '1'
uv run pytest tests -q
uv run ruff check .
uv build
```

CI在Windows/Linux执行离线平台与真实浏览器测试，无模型凭据。实际模型验证、浏览器通过/失败证据见[验收记录](docs/verification.md)。

Agent、LLM、编辑器和终端工具来自官方SDK；本项目新增项目/任务管理、受控进程、公共事件、工作台和独立验收。代码为AI辅助开发，尚无多Agent、用户权限、容器隔离、GitHub导入发布或生产部署，不声明独立完成全部代码。

[架构](docs/design.md) · [学习入口](docs/learning.md) · [当前实施记录](docs/implementation-plan.md)
