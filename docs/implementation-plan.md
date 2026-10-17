# SDK任务运行器与GitHub交付 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task in the current chat. Steps use checkbox (`- [ ]`) syntax for tracking. Do not spawn subagents unless explicitly requested.

**Goal:** 构建可独立调用OpenHands SDK的命令行任务运行器，完成购物程序修复、独立测试验收与事件报告，提交并推送到GitHub，验证CI。

**Architecture:** 父进程管理任务目录和状态，子进程承载SDK Agent，独立验证进程运行固定测试。SDK事件按字段白名单输出摘要，任务报告依据实际验证结果。先交付运行器，后续服务与页面复用该执行核心。

**Tech Stack:** Python3.12、OpenHands SDK/Tools1.55.1、uv、pytest、ruff、Git与GitHub Actions。测试验收使用Python标准库unittest。

**Spec:** ../specs/2026-10-17-sdk-runner-design.md（已包含用户追加的GitHub要求）。

## Global Constraints

- 工程C:/workplace/agent-dev-platform；SDK及Tools固定1.55.1，Python3.12。
- 预置任务shopping-repair，验收预期11项、0失败、0错误、0跳过、退出码0、固定测试哈希不变。
- SDK max_iteration_per_run=12，worker180秒上限，验证30秒上限。参数可降低以便测试，不可通过模型自行扩大。
- 本地工作目录不作为安全沙箱承诺，仅处理预置练习，不覆盖原会话文件。
- 不复制令牌、不导出官方设置、不将完整事件或LLM配置持久化为公开报告。
- CI不调用真实模型。真实SDK任务和无模型测试分别报告。
- GitHub账号James23172，拟仓库agent-dev-platform，初建私有；main基线、feat/sdk-runner开发，不覆盖已有内容，不强推。

## Review Focus

- Windows路径含空格或中文：subprocess使用参数数组与明确cwd，测试准备目录含空格。
- 测试发现为空：退出码0且Ran0也必须拒绝；在verification任务加入测试。
- Agent修改固定测试或导入缓存旧模块：前后核对文件哈希，验证使用全新进程；在runner任务加入测试。
- worker异常或取消后留下子进程：进程控制覆盖真实超时与子进程清理，Windows与POSIX分别验证。
- 错误和事件带凭据字段：使用白名单和脱敏，测试嵌套api_key、token、Authorization及环境载荷不会进入摘要。

## 文件责任

src/agent_dev/cli.py为命令入口；config.py为非敏感配置；tasks.py为记录和状态；runner.py为父进程编排；sdk_worker.py为SDK调用；events.py为摘要；verification.py为验收；processes.py为进程生命周期。fixtures/shopping-repair为固定练习，tests为平台测试，.github/workflows/ci.yml为自动验证。runs不入Git。

### Task 1: 独立工程、Git基线与任务记录

**Files:** pyproject.toml、uv.lock、.gitignore、README.md、src/agent_dev/__init__.py、tasks.py、tests/test_tasks.py、docs/design.md、docs/implementation-plan.md。

**Interfaces:** create_task(run_root: Path, task_name: str) -> TaskRecord；save_task(record: TaskRecord) -> None；transition(record: TaskRecord, status: str, reason: str | None = None) -> None。TaskRecord包含id、task_name、status、run_dir、created_at、updated_at、reason。id为UUID；写JSON采用UTF-8、临时文件替换。

- [ ] 核查目标目录和GitHub私有/公开同名仓库；新目录git init -b main，先提交已认可的设计与实施计划，再建立feat/sdk-runner。
- [ ] 创建Python3.12独立环境、固定依赖并锁定；开发依赖pytest与ruff解析后由uv.lock固定。
- [ ] 写tests/test_tasks.py：连续两次create_task产生不同UUID；创建record为created；合法状态created→running→verifying→succeeded；终态不允许回到running；中文reason持久化后可读取；existing run_dir不覆盖。
- [ ] 运行uv run pytest tests/test_tasks.py -q，确认未实现接口导致失败。
- [ ] 实现任务记录与合法转换；created可因配置/夹具失败进入failed，运行中可进入failed/timed_out/cancelled；verifying可进入succeeded/failed/timed_out。
- [ ] 复跑上述测试，确认通过；提交任务记录模块。

### Task 2: 夹具与独立验收

**Files:** fixtures/shopping-repair/cart.py、test_cart.py、test_cart_boundaries.py、README.md；verification.py；tests/test_verification.py。

**Interfaces:** verify_workspace(workspace: Path, expected_count: int = 11, timeout_seconds: float = 30) -> VerificationResult；snapshot_tests(workspace: Path) -> dict[str, str]。VerificationResult包含tests_run、failures、errors、skipped、exit_code、timed_out、passed、output_summary。

- [ ] 从原基线复制错误实现与固定11项测试，只复制允许的文本文件，测试夹具无本机路径和凭据；明确归属为教学夹具。
- [ ] 写验收测试：已知错误夹具不通过；修正版11项通过；空目录即使进程返回0也不通过；1项跳过不通过；非法模块导入记errors；测试目录含空格可以正确运行；超时明确timed_out。
- [ ] 运行uv run pytest tests/test_verification.py -q，确认失败。
- [ ] 实现新Python子进程中的unittest discovery，序列化真实TestResult计数，通过独立结果文件读取；不靠解析Agent文字。验证入口不放在Agent修改目录内，命令参数固定。
- [ ] 校验结果文件结构，超时、文件缺失、无效JSON与子进程非零均不能误判通过。
- [ ] 复跑测试，手动执行错误与修正版验收，保存本机证据；提交验收模块。

### Task 3: 进程生命周期与事件摘要

**Files:** processes.py、events.py、tests/test_processes.py、tests/test_events.py。

**Interfaces:** run_managed(command: list[str], cwd: Path, timeout_seconds: float, env: dict[str,str] | None = None) -> ProcessResult；summarize_event(event: object) -> dict[str, object]；append_event(path: Path, summary: dict[str, object]) -> None。ProcessResult含returncode、timed_out、cancelled、stdout_tail、stderr_tail。

- [ ] 写进程测试：实际短命令成功、退出码非零、超时、含空格路径；生成子进程的超时案例结束后确认子进程消失。
- [ ] 写事件测试：保留事件类型、工具名、调用编号；凭据和完整环境载荷不写入摘要；未知事件只保留类型，不序列化完整对象；单行摘要长度限制1000字符。
- [ ] 运行对应pytest，确认失败，再实现参数数组启动、Windows进程树终止和POSIX进程组终止；清理只针对本任务进程，保存诊断不泄露参数密钥。
- [ ] 实现事件字段白名单，默认不记录完整工具参数和输出；异常信息通过同一脱敏函数处理。
- [ ] 复跑真实进程测试与事件测试，提交执行控制模块。

### Task 4: SDK适配与运行器

**Files:** config.py、sdk_worker.py、runner.py、tests/test_config.py、tests/test_runner.py、tests/test_sdk_contract.py。

**Interfaces:** load_config() -> RunConfig；run_sdk_task(task_dir: Path, config: RunConfig) -> None；run_task(task_name: str, run_root: Path, config: RunConfig, worker_command: list[str] | None = None) -> TaskRecord。RunConfig含model、auth_mode、persistence_dir、max_iterations=12、timeout_seconds=180，不包含可输出凭据值。

- [ ] 写配置测试：模型缺失时configuration_error；API模式从进程环境取Key而非JSON；订阅模式使用SDK原生存储目录，不复制OAuth文件；无效模式报错。
- [ ] 写runner测试，使用测试专用worker真实子进程：未修复→failed；已修复→succeeded；改动测试→failed；超时→timed_out；异常→failed；产物保存；不能覆盖源夹具。mock worker不标记为真实Agent运行。
- [ ] 先运行测试确认失败，再实现父流程的创建目录、初始测试、worker、独立验收、报告。报告不凭Agent总结判断成功。
- [ ] 实现SDK worker：LLM、Agent、FileEditorTool、TerminalTool、TaskTrackerTool、Conversation(workspace=..., callbacks=..., max_iteration_per_run=12)；依据实际SDK接口关闭资源；默认不输出完整SDK配置与原始持久化数据。
- [ ] 添加SDK契约测试，真实构造必要SDK对象但不进行模型请求，核对回调与工具注册接口；不依赖全局已安装环境。
- [ ] 运行全部pytest与ruff，提交SDK适配和编排模块。

### Task 5: 命令入口、真实任务与说明

**Files:** cli.py、tests/test_cli.py、README.md、docs/learning.md。

**Interfaces:** main(argv: list[str] | None = None) -> int；命令uv run agent-dev run shopping-repair；可用verify子命令只检查预置run目录。成功返回0，任务失败1，配置/参数问题2，取消130。

- [ ] 写CLI测试：help、未知任务拒绝、不存在配置拒绝、运行产物位置可查；先失败再实现命令分派。
- [ ] 运行全部测试。仅用无模型夹具结果不可宣称SDK任务已成功。
- [ ] 使用用户已授权的本机现有认证运行一个预置修复任务，最大12轮/180秒；若认证失效，停在本机重新登录步骤，不自动换API。
- [ ] 检查真实report.json、前后测试、固定测试哈希和事件摘要；失败则定位并修复，不修改业务测试预期。
- [ ] README写清运行环境、SDK归属、个人模块、命令、认证在本机配置、无沙箱限制和真实验收状态；不把助手生成代码记为用户独立编写。
- [ ] 提交命令入口、文档和脱敏的结果说明，不提交runs。

### Task 6: GitHub CI、推送与远端核验

**Files:** .github/workflows/ci.yml、README.md、必要的CI配置。

**Interfaces:** push/pull_request触发，Python3.12，ubuntu-latest与windows-latest矩阵；执行uv sync --locked --extra dev、uv run ruff check .、uv run pytest tests -q。

- [ ] 查询官方checkout/setup-uv等Action版本并固定到已核对的提交SHA；CI权限contents:read，timeout-minutes:20，不配置任何模型密钥。
- [ ] 全部本地测试与静态检查通过后，检查git diff --cached及git ls-files，排除.env、auth、runs、缓存、原始日志和个人信息。
- [ ] 通过现有授权创建私有仓库（同名存在则先核查，不覆盖）；设置origin。推送main与feat/sdk-runner，创建可审阅PR；用户已有推送授权，不再询问普通推送。
- [ ] 查看Actions各平台结果；失败则修复后再推送。没有完成的远端检查明确列为待验证，不将本地通过当成远端通过。
- [ ] 汇报仓库/PR链接、真实模型任务结果、CI状态、用户复现入口与下一学习点。默认保留PR待审阅，不自动合并或公开仓库。

## 计划自检

设计中的任务与状态、初始失败、SDK回调、独立验收、次数/超时、Windows、认证、凭据摘要、GitHub工作流均对应上述任务。前后端与多Agent协作未混入本阶段。已声明接口与返回类型在相邻任务中保持一致；所有Review Focus均有对应测试。

## 执行方式

默认在当前聊天中由主助手逐项实施和解释，不主动使用子Agent。按writing-plans技能，书面实施计划仍需用户审阅；当前未创建产品工程、未创建GitHub仓库、未推送新代码。用户对GitHub推送的授权已记录，审阅后的正常提交与推送不重复请求。
