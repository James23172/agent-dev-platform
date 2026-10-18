# 本机Web部署设计与实施记录

用户要求直接走完后续部署流程。默认范围：现有SDK运行器的本机单用户Web部署，监听127.0.0.1:8011，保留CLI，不做公网、多人或多Agent扩展。按用户直接完成要求，常规设计与实施选择由助手执行，不重复请求流程性批准。

## 设计

- FastAPI提供页面、健康检查、创建/列表/详情/报告/事件摘要/取消接口。只允许预置shopping-repair，不接受任意路径、命令、认证载荷。
- run_task保留CLI兼容；新增execute_task执行已创建记录，使HTTP返回的UUID与后台记录一致。
- 单个后台执行线程承载同步编排，SDK仍在原受控子进程执行；一次只允许一项活动任务，忙时409，不建立隐式无界队列。
- JSON记录沿用已有runs，后台取消通过Event传给worker和验收进程；关闭服务取消活动任务并等待清理。单服务文件锁避免同目录双实例；重启只将Web提交的未完成任务记为server_interrupted，不伪装为恢复执行。
- 页面同源提交和轮询，显示历史、状态、测试计数、事件摘要与修复代码；输出白名单，不提供任意文件下载或worker配置。
- 启动/状态/停止PowerShell脚本，隐藏后台窗口；配置保留本机忽略文件，复用已有认证目录，不复制令牌。服务关闭使用本机随机控制令牌，不开放公网。

## 实施顺序与验收

1. TDD拆分创建/执行，测试UUID一致和取消事件清理，原CLI回归。
2. TDD单任务服务、重启记录、FastAPI接口：202快速返回、查询、503配置缺失、409忙、取消、路径/来源拒绝、不泄露认证。
3. 添加同源静态页面、部署脚本与说明；实际打开页面检查交互。
4. 执行全部离线测试、ruff、打包；真实HTTP提交SDK任务，核对前后11项与哈希；停止和重启后确认历史可查询。
5. 更新README、验收记录和学习断点，提交推送现有开发分支并核对Windows/Linux CI。PR保持待审阅。

## 文件

修改runner.py/processes.py/verification.py，新增service.py/api.py/web/index.html、scripts/start-local.ps1、stop-local.ps1、status-local.ps1。依赖与uv.lock固定。API测试不发模型请求，模型实测单独记录。SQLite、React和外部队列不为完成这一部署强行引入。

参考：[FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/)、[TestClient](https://fastapi.tiangolo.com/tutorial/testing/)。
