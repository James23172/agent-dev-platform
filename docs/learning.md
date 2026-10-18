# 当前学习入口

1. 在工作台选择或创建项目，发送一个小需求。
2. 跟随 `workbench_api.message → TaskService.submit_development → execute_development`，看HTTP返回与后台执行的分离。
3. 阅读`sdk_adapter.py`和`run_development_worker`，分清上游Agent能力与平台新增编排。
4. 在“验收”设置确定性的功能规则，查看`acceptance.py`如何在模型结束后运行独立检查。
5. 看`acceptance.json`的status/coverage/checks与总报告，区分基础通过、功能通过、失败和待人工验收。
6. 故意将一个预期数字改错，点击“立即验收”，确认真实失败后恢复规则。

Workspace是实际文件目录，Git/GitHub可后加。输入框保持“先选择或创建项目”的现状，本轮未修改。

本人实际操作与助手完成的范围分别记录；通过检查不是独立编写代码或掌握架构的证明。完整验证材料见`verification.md`与本机忽略目录`.runtime`。
