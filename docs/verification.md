# 第一阶段验收记录

时间：2026-10-17。Windows、Python 3.12、OpenHands SDK/Tools 1.55.1。

## 真实模型任务

- 本机任务 ID：`87475620-44a7-4425-ae4e-1291a4aaa136`。
- 模式 `sdk_agent`，本机已有订阅认证，未复制凭据到仓库。
- 修复前：11 tests，6 failures，0 errors，0 skipped，exit code 1。
- 修复后：11 tests，0 failures，0 errors，0 skipped，exit code 0。
- 固定测试 SHA-256 未变，worker exit code 0，最终 `succeeded`。
- 约 43 秒；随后新进程 `agent-dev verify` 再次通过。

完整任务文件仅保存在本机忽略目录 `runs`。此处不提交原始事件、模型配置或认证信息。结果只证明一次预置练习，不代表多 Agent、生产部署或通用修复成功率。

## 平台自动化测试

平台测试不发模型请求。覆盖状态、实际子进程成功/失败/超时/取消/清理、空测试与跳过拒绝、导入错误、测试改动拒绝、配置不序列化凭据、SDK 离线构造及 CLI。

实际检查以本地 `uv run pytest tests -q`、`uv run ruff check .` 和 PR 上最新 Windows/Linux CI 为准。

## 2026-10-18 本机 Web 部署

- 服务：FastAPI/Uvicorn，`127.0.0.1:8011`，仅本机访问。提供提交、历史、状态、取消、报告、代码对比和安全事件摘要。
- 实际通过 headless Edge 打开页面并点击提交，收到 HTTP 202；任务 `2c570706-24d6-40e9-a19d-117da54ec42c`，执行类型 `sdk_agent`，没有用离线替身代替模型。
- 11 项测试：修复前 6 failures，修复后 0 failures / errors / skipped；测试哈希未改变、worker 退出 0，状态 `succeeded`。提交到观察完成约 40 秒（含网页轮询）。
- 浏览器无 JavaScript 错误，页面实际显示成功报告和代码；截图及详细验收证据保存在本机忽略目录 `.runtime`，不提交模型原始响应。
- 使用脚本真实停止并重启服务，任务历史和报告仍可查询；再次启动报告 Already running；独立 CLI 重新验收 11 项全通过。
- 补充检查：启动第二实例被文件锁拒绝（exit 3），既有服务控制元数据保持不变，原服务健康检查仍正常。
- Windows 虚拟环境会由基础 Python 执行，停止脚本同时检查允许的解释器、项目、模块和端口，并使用随机本机控制令牌请求正常关闭；不按端口强杀进程。
- 平台自动化测试覆盖 Web 生命周期、单任务并发、取消、重启历史、异常中断恢复、配置拒绝、Origin 检查、白名单输出及重复实例控制文件保护。CI 不运行真实模型。

本轮实现与验证由 AI 助手执行，用户尚未独立复现。此结果是本机单 Agent 预置任务闭环，不代表多 Agent、任意仓库修复或企业生产部署。

## 2026-10-18 开发工作台验证（后续迭代）

用户确认需要类似 OpenHands 的项目开发工作台，默认从空白工作区开始，不强制接入 Git 仓库。首页已替换，旧练习保留在 `/practice`。

- headless Edge 实际创建空白项目 `85bbb1be-efa0-49bb-9239-7e6948013991`（学习计数器），项目未初始化 Git。
- 第一轮真实 SDK 任务 `99c72dd0-9f9a-4662-b669-aadbd6b19125`，约 31 秒，生成内联 HTML/CSS/JS 的 index.html，标题与加一按钮可见。
- 第二轮真实 SDK 任务 `dc489f5a-3b88-4ed2-9349-52a114c67109`，约 114 秒，在同一文件保留加一、增加归零、修改标题。worker 均退出 0。平台历史保留两轮 public exchanges，后轮通过应用上下文与实际文件继续工作，不是 SDK 内部会话恢复。
- 第二轮 Agent 说明“检查命令因终端执行异常未能确认通过”。保留该说明，任务报告仍为 `not_independently_verified`，没有声明平台独立验收通过。
- 随后独立浏览器验证：点击加一后数字为 1，点击归零后为 0；新标题可见。停止/重启后项目与两轮历史仍在。无浏览器 JS 错误。
- 静态预览另通过临时文件验证相对路径外部 CSS 和 module JavaScript；临时文件已删除。iframe 保持不透明 origin，仅预览资源允许 null-origin CORS，不给主 API 添加 CORS 权限。
- 浏览器回归（使用接口替身、不调用模型）：二进制资源排第一时仍选择文本文件、已删除的选中文件清空、完成轮次后预览自动刷新，均通过。
- 本机截图及证据在忽略目录 `.runtime/workbench-live.png`、`workbench-terminal.png`、`workbench-evidence.json`、`workbench-regression.json`。
- 新平台测试覆盖项目副本、路径范围、文件差异、异步开发、取消、历史、预览策略、事件脱敏与 SDK 非 finished 状态拒绝。Windows 普通权限下符号链接创建测试跳过；Linux CI 可实际运行。

本轮由助手编写和验证。当前无交互式编辑器/终端、后端应用预览、GitHub 导入/发布或多 Agent 协作；这些不算已完成能力。
