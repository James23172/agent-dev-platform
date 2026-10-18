# 当前架构

平台是本机可信项目开发工作台，默认空白项目，可导入本地副本。无需Git仓库。API请求与后台任务解耦，以UUID查询。

- `workbench_api.py`：项目、开发需求、验收规则和独立重验接口。
- `service.py`：持久化、单任务线程调度、文件锁、取消、异常重启处理。
- `development.py`：启动受控SDK进程；正常结束后调用平台自动验收。
- `sdk_adapter.py`：官方Agent/LLM/工具构造，复用本机认证。
- `acceptance.py`：固定本轮规则、保护已有测试/包入口、复制待检文件、调度独立验收和写报告。
- `browser_acceptance.cjs`：Node/Playwright真实浏览器、私有HTTP静态资源、opaque iframe和有序功能步骤。
- `verification.py`：独立Python unittest发现与真实计数；零项/失败/错误/跳过不能通过。
- `processes.py`：时间限制和进程树清理。`tasks.py`：受限状态转换。
- `projects.py`：平台所有的工作目录、导入副本、范围内文件与差异。

开发完成不等于验收通过；passed→succeeded，failed→failed，inconclusive→needs_review，超时/取消各自保留。网页基础检查和功能规则覆盖分开说明。

详细：[工作台设计](superpowers/specs/2026-10-18-workbench-design.md)、[自动验收与旧练习移除](superpowers/specs/2026-10-18-automatic-acceptance.md)。前者关于未接入自动验收及保留旧练习的描述已由后者替代。更早设计仅为历史，不再代表可用接口。
