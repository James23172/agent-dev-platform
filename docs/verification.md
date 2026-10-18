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
