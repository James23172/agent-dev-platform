# 从这里开始理解工程

目标是学会解释一次任务如何从输入变成可验证结果。

1. `src/agent_dev/cli.py` 的 `main()` 解析参数，调用 `run_task()`，根据终态选择退出码。
2. `runner.py` 创建目录、复制夹具、记录初始失败、启动 worker、核对测试哈希、独立验收与保存报告。
3. `tasks.py` 管理 `created → running → verifying → succeeded`；失败、超时与取消是独立终态。
4. `sdk_worker.py` 将官方 `LLM → Agent → Conversation` 接入任务目录。`send_message()` 传递要求；回调的 ActionEvent/ObservationEvent 是调用与执行反馈。
5. `verification.py` 用新进程运行 unittest，避免依赖 Agent 总结或导入缓存。
6. `processes.py` 控制时限。Windows 使用 Job Object，POSIX 使用进程组，结束后清理本任务子进程。

## 第一次本人操作

运行 `uv run pytest tests -q`，配置本机认证，然后执行 `uv run agent-dev run shopping-repair`。记下自己的 UUID，执行 `uv run agent-dev verify <UUID>`。

打开 `before.json`、`after.json` 与 `workspace/cart.py`，尝试回答：

- 为什么模型说测试通过不能直接判定成功？
- 为什么每次复制目录，不能修改源夹具？
- 为什么金额用整数分？
- ActionEvent 和 ObservationEvent 分别代表什么？
- 测试变少、被跳过或被改过，平台怎样处理？

助手实现与本机验证不等于学习者已经独立掌握。需本人复现与复述。

## GitHub 工作流

`main` 保存基线，`feat/sdk-runner` 提交第一版，PR 展示改动与 CI。每次做一个明确小改动，检查后提交、推送、观察 Windows/Linux CI。

下一阶段先增加任务查询 API，再接页面；单 Agent 稳定后再讨论规划、编码、审查角色协作，复用当前执行核心。
