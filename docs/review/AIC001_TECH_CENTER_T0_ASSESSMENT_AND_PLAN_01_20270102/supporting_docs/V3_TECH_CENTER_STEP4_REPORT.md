# V3.1 技术中心升级 · 第 4 步：工具权限网关报告

- 项目：AIC-001
- 日期：2026-12-23（Asia/Shanghai）
- 状态：**第 4 步已实现并通过真实 PostgreSQL API 集成测试；按负责人指令保留成果、暂停实质开发，等待第三步补充验收与后续明确批准；第 5 步“人工审批后台”未开始。**
- 前置：用户已确认第 3 步验收通过；本轮不调用真实模型/媒体 API，不购买服务，不部署云端。

## 一、本步实际交付

新增 `/api/v1/tools`，共 **5 条路径、5 个操作**；OpenAPI 由 29/35 增至 **34 路径/40 操作**。

| 方法 | 路径 | 权限/作用 |
|---|---|---|
| GET | `/tools/catalog` | 已登录用户；列出当前 9 个受支持安全工具 |
| GET | `/tools/grants` | founder/admin；查询 AgentTool 授权 |
| PUT | `/tools/grants/{agent_id}/{tool_name}` | founder/admin；创建/更新一条授权（含启用/禁用） |
| POST | `/tools/execute` | 已登录任务所有者；经网关执行工具并持久审计 |
| GET | `/tools/executions` | founder/admin 全部；其他用户仅自己请求的审计记录；支持 task/agent/tool/decision 过滤 |

### 当前仅有的受支持工具（不会自动扩展到任意 shell）

`repo.read`、`repo.write`、`tests.run`、`git.status`、`git.diff`、`git.current_branch`、`git.create_branch`、`git.stage`、`git.commit`。

- 复用第 1 步已验收的 `TechCenterToolkit`：结构化 argv、无 shell、真实路径解析、超时杀进程组、清理环境变量、Git hooks 禁用。
- **没有注册**任意终端、网络、环境变量读取、生产 DB、n8n、Docker、云部署或密钥读取工具；`allow_network` / `allow_env_read` 不能设为 true。
- 工具工作区必须由 `TOOL_WORKSPACE_ROOT` 显式设置绝对路径且不能是项目源码根目录；未设置时 `/tools/execute` 返回 503，默认不开放执行。

## 二、权限校验（逐次执行）

每次 `/tools/execute` 都在任务行锁下独立判断，任何失败都写拒绝审计：

1. 登录用户必须是该 Task 的创建者，或 founder/admin；其他用户 403。
2. 必须传 `agent_id`；该 agent 必须存在且 `is_active`。
3. `Task.assigned_agent_id` 必须等于该 agent；Task 状态仅允许 `assigned` 或 `running`。
4. 必须存在 `AgentTool(agent_id, tool_name, is_enabled=true)` 授权。
5. `AgentTool.permissions` 必须是合法 JSON 策略；空/损坏/旧格式默认拒绝。
6. `allowed_paths`：`repo.read`、`repo.write`、`tests.run`、`git.stage` 至少一个授权路径；解析后的真实路径必须位于授权路径内；拒绝 `..`、工作区外路径、绝对路径和符号链接逃逸。
7. 密钥类路径即使落在允许目录也拒绝：`.env`、`.env.*`（`.env.example` 除外）、`.envrc`、`.git`、`.ssh`、`secrets`、`*.pem`、`*.key`、`*.p12`、`id_rsa*`、`id_ed25519*`。
8. 变更工具 `repo.write`、`git.create_branch`、`git.stage`、`git.commit` 需要 `allowed_branch_prefixes`；当前/请求分支不在前缀内即拒绝；`main` 等不在允许前缀内不能改。
9. 每次调用还受 `max_calls_per_task`（只统计 allowed，包括执行失败的 allowed 尝试）约束；`tests.run` 可用 timeout ≤ `max_timeout_seconds`；读取有 `max_read_bytes` 上限。
10. 所有允许和拒绝调用都写 `tool_executions`（任务行锁 + session flush）；写文件时 `arguments_summary` 只存路径/长度，不存文件内容。允许调用另存 stdout/stderr（截断到 runner 上限）、退出码、耗时、成功标记；拒绝调用写 error_code/error_message。

### 授权策略字段（`AgentTool.permissions`）

```json
{
  "version": 1,
  "allowed_paths": ["src", "tests"],
  "allowed_branch_prefixes": ["feature/"],
  "max_timeout_seconds": 30,
  "max_calls_per_task": 20,
  "max_read_bytes": 20000,
  "allow_network": false,
  "allow_env_read": false
}
```

- `version` 只能为 1；未知字段拒绝（Pydantic `extra=forbid`）；路径必须为相对路径且不含 `..`。
- 缺授权、未知工具、路径越界、分支不符、参数无效、调用上限用尽、agent/任务关联不符、未配置工作区都会明确拒绝。
- `repo.read` 返回内容与 SHA-256；`repo.write` 返回写入字节数与 SHA-256；`tests.run` 返回真实 pytest 子进程退出码/输出；Git 操作返回真实退出码/输出。
- 工具执行使用真实子进程和真实临时 PostgreSQL 审计；不是 Mock。

## 三、文件与测试

### 新增/修改文件

- 新增 `backend/src/ai_company/schemas/tools.py`：工具名/授权/执行请求/审计响应模型。
- 新增 `backend/src/ai_company/services/tool_gateway.py`：工具目录、授权策略校验、任务绑定、路径/分支/调用上限、真实分派与持久审计。
- 新增 `backend/src/ai_company/api/routes/tools.py`：5 条工具 API 路径。
- 修改 `backend/src/ai_company/api/router.py`：注册 tools 路由。
- 修改 `backend/src/ai_company/config.py`、`.env.example`：新增显式 `TOOL_WORKSPACE_ROOT`，默认未设置即禁用。
- 新增 `backend/tests/test_tool_gateway_api.py`：7 项真实 PostgreSQL API 集成测试，使用临时 Git 工作区。

### 实际执行与结果

```text
.venv/bin/ruff format ...
.venv/bin/ruff check ...
scripts/check.sh
scripts/run_database_checks.sh
```

- 静态检查：Ruff 通过；`scripts/check.sh` 99 files formatted、前端 lint/typecheck/2 Vitest/build 通过。
- 无数据库：**50 passed, 51 skipped, 30 subtests passed in 1.69s**（7 项新工具网关 API 测试按环境跳过）。
- 真实 PostgreSQL 18.7 全套：**101 passed, 30 subtests passed in 9.98s**（比第 3 步的 94 增加 7 项工具网关测试）。
- 迁移未新增：仍为 `20261223_0002`；升级/check/降级零残留/再升级通过。
- Mock：原 10 项 + 安全 12 项仍通过。
- 真实模型/媒体 API 调用：0；采购/充值：0；云部署：0。

### 7 项新工具网关集成测试

1. 工具目录要求认证；只有 founder/admin 能查看/创建授权；未知工具、缺路径、缺分支前缀、非法路径被拒；重复 PUT 更新同一授权并保留 id。
2. 未显式设置工具工作区时 `/tools/execute` 返回 503，默认不执行。
3. 无授权、无效参数、pending 任务、agent 未绑定、非任务所有者、未知 agent、inactive agent 七种拒绝全部持久写入审计。
4. `repo.read` 允许读取授权文件；越权目录、`..` 路径、`.env`、`.pem`、符号链接指向 `.env`、工作区外路径全部拒绝。
5. 在 feature 分支真实写文件、`git.status/diff/stage/commit/current_branch/create_branch` 成功；切到 main 写入被 `branch_not_allowed` 拒绝；非法分支前缀、`src/.env` 暂存被拒；写文件审计不保存全文。
6. `tests.run` 真实执行 pytest 子进程成功、返回退出码/输出；同任务第二次调用达到 `max_calls_per_task=1` 后拒绝 `tool_call_limit_reached`。
7. 审计列表权限隔离：founder/admin 看全部，普通用户仅自己请求的记录；按 task/tool/decision 过滤返回正确。

### 发现并修复

- 网关分派最初准备通过 `ToolSpec.action` 反射调用 GitOperations 方法，但实际方法名为 `status_short/diff_stat/current_branch`；已改为显式 `GIT_READ_ONLY_METHODS` 映射后再测试。
- 一次测试断言误以为 `git status --short` 会展示未跟踪目录内单个文件名，实际输出折叠为 `?? src/`；已改为验证目录状态，重跑后 101 项全通过。
- 以上均已修复并复测。

## 四、尚未完成 / 本轮边界

- **未实现 OS 级网络隔离/容器沙箱。** `tests.run` 会执行工作区 Python 测试代码，因此测试代码自身仍可能访问网络；网关不暴露网络工具且禁用了 `allow_network` 字段，但不能把当前实现称为对任意不可信代码的完整网络沙箱。容器/系统级隔离留待后续部署阶段。
- 未实现每任务 Git worktree/自动分支创建；当前要求专用共享工作区 + 授权路径前缀 + 分支前缀，未覆盖 main。
- 未实现技术部五个执行角色数据库种子、LLM 工具调用编排；网关通过现有 AgentTool 逐次授权，任何获得明确授权的 agent 皆可用。
- 人工审批集成（第 5 步）未实现：本步所有已注册工具均为普通低风险工具，尚无需要审批的部署/合并/生产 DB 工具。
- 未实现生产 DB/n8n/Docker/云部署工具；没有真实媒体生成。
- 用户尚未验收第 4 步；未进入第 5 步。

## 五、下一步

按“未通过验收不得进入下一阶段”：**等待用户验收第 4 步**。通过后按顺序进入 **第 5 步：人工审批后台**。

证据：[tech_center_step4_evidence.json](../logs/v3_architecture/tech_center_step4_evidence.json)
