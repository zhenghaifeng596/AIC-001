# AIC-001｜技术中心 T1 工具权限、隔离、审计与拒绝设计

- 文档 ID：`AIC001-TECH-CENTER-T1-TOOL-PERMISSION-ISOLATION-DESIGN-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T1_DESIGN_ONLY — 工具工作区默认禁用 — T1_NOT_ACCEPTED**
- 性质：T1 工具与权限架构设计；**不启用工具、不创建授权、不执行真实工具、不扩大任何权限**。
- 依据：创始人 T1 指令 §二.3、§三、§四；T0 工具网关存量证据。
- 相关：[服务目录与复用](./AIC001_TECH_CENTER_T1_SERVICE_CATALOG_AND_REUSE_PLAN_20270102.md)、[T2 人工审批设计](./AIC001_TECH_CENTER_T1_T2_HUMAN_APPROVAL_DESIGN_20270102.md)。

## 一、现有 9 个工具（只读核查）

| 工具 | 性质 | 关键参数/限制 | 当前状态 |
|---|---|---|---|
| `repo.read` | 读取 | 只读文件、工作区路径、大小上限、拒绝 `.env`/`.git`/密钥类路径 | 已实现、已测试；**未授权/未启用** |
| `repo.write` | 写入 | 需路径授权、分支前缀授权；不允许写敏感路径 | 同上 |
| `tests.run` | 执行受测代码 | 结构化 argv 的 `pytest`，限路径、超时；**会执行工作区代码**，当前无 OS/网络沙箱 | 同上；存在真实执行风险 |
| `git.status` | Git 只读 | 只读工作区状态 | 同上 |
| `git.diff` | Git 只读 | 显示 diff stat | 同上 |
| `git.current_branch` | Git 只读 | 当前分支 | 同上 |
| `git.create_branch` | Git 写入 | 需授权分支前缀；拒绝危险分支名 | 同上 |
| `git.stage` | Git 写入 | 需路径授权；拒绝暂存 `.env`/`.git`（`.env.example` 例外） | 同上 |
| `git.commit` | Git 写入 | 需分支/提交消息策略；不提供 push/merge/远端/历史重写 | 同上 |

无任意 shell、网络、环境变量、数据库、n8n、Docker、云、密钥或部署工具。

## 二、权限判定链

1. **入口认证**：现有 JWT；`/tools` 执行接口要求当前用户。
2. **任务访问权**：当前用户须为任务所有者或 founder/admin；任务存在。
3. **工作区存在性**：`TOOL_WORKSPACE_ROOT` 必须已显式配置且是专用目录；未配置返回 503；当前 `.env` 未设置该值，工具工作区禁用。
4. **智能体有效**：智能体存在且 active；`task.assigned_agent_id == agent.id`；Task 状态必须为 assigned/running。
5. **显式 AgentTool 授权**：同一 agent/tool 的授权必须存在且 `is_enabled=true`；无默认授权。
6. **策略完整性**：读取/写入工具需要至少一个 allowed path；Git 分支修改工具需要 allowed branch prefix；缺失/损坏策略默认拒绝。
7. **路径/分支/密钥拒绝**：真实路径解析后必须位于工作区且属于授权范围；拒绝 `.env`、`.git` 内部、密钥/证书类路径、符号链接逃逸；仓库写入要求允许分支；禁止 main 默认直接写入。
8. **调用上限/超时**：按 Task+Agent+Tool 统计已允许次数，达到 `max_calls_per_task` 即拒绝；timeout 超过 grant 上限拒绝。
9. **审计**：允许和拒绝均写 `tool_executions`；写内容只记录路径和字符数，不存正文；记录 permission_decision、code、耗时等。

## 三、技术中心的最小权限关系（设计）

### 3.1 当前 T1 规则

- `head-technology-automation`：**0 默认工具授权**。其职责是技术中心责任主体、服务目录内设计协调；没有工具执行/部署/数据库权限。
- `specialist-technology-planning`：**0 默认工具授权**。只输出技术方案。
- `specialist-automation-engineering`：**0 默认工具授权**。只输出自动化设计。
- `ai-general-manager`、`specialist-quality-review`：无技术中心工具权限。
- 任何工具都不得由“角色名称/职责描述”自动推导授权；必须逐 agent/工具显式 `AgentTool` 授权并经创始人/管理员操作。

### 3.2 T2 才可申请的按角色最小权限草案（未创建、未授权）

| T2 候选角色（未批） | 最小工具集草案 | 明确不授予 |
|---|---|---|
| `tech-software-engineer`（TC-APR-01 未批） | 建议仅 `repo.read`、`repo.write`（限定专用工作区/分支前缀）、`tests.run`（限路径/超时/次数）、只读 git + `git.stage`/`git.commit`（限定分支/消息） | 无任意 shell/网络/DB/云/密钥工具；不 merge/push/部署 |
| `tech-qa-engineer`（TC-APR-01 未批） | 建议只读 `repo.read`、`git.status`/`git.diff`/`git.current_branch`、受控 `tests.run`；不授予写入/提交权限 | 不改产品代码、不自我批准、不代替人工审批 |

工具工作区与 AgentTool 授权属于 **TC-APR-02**；受控 LLM 工具编排属于 **TC-APR-03**；OS/容器隔离与出网限制属于 **TC-APR-04**；真实模型调用预算属于 **TC-APR-05**。四项均未批准。

## 四、隔离设计（T2 必须获批后实施）

- **工作区隔离**：专用目录，不在源码根目录；读取/写入/测试路径在授权范围；不把项目 `.env`/凭证装入工作区；不把生产数据/密钥挂载给执行进程。
- **进程与网络隔离（待批）**：T2 执行 `tests.run`/代码工具前需独立的 OS 级/容器级沙箱，网络默认禁用或将出网限制在批准域；资源/超时/调用次数限制；以低权限用户运行；不继承父进程秘密环境；结束后回收临时资源。
- **分支/变更边界**：仅在授权前缀分支读写/提交；不自动 push/merge；不触碰 main 或已验收历史分支；变更须独立审查和人工批准；仓库可见性/保护设置不在 T1/T2 自动变更范围。
- **数据/凭证边界**：不挂载生产数据库；不读取真实密钥；不自动产生付费调用；如需数据库最小权限、HBA/认证或秘密管理，另提具体方案和回滚。
- **审计边界**：每个工具调用、拒绝、授权变更与审批准入均有可追溯记录；审计正文不存敏感值。

## 五、未授权/越权/敏感路径测试设计

| 测试目标 | 已有测试（T1 回归实际通过） | T1 结论 |
|---|---|---|
| 未配置工作区即拒绝执行 | `test_tool_gateway_api.py::test_execute_is_disabled_without_explicit_tool_workspace` | PASS；当前默认禁用 |
| 未授权/越权调用与拒绝审计 | `test_tool_gateway_api.py::test_execution_denials_are_persisted` | PASS；拒绝落库 |
| 读取路径、符号链接、`.env`/`.git`/密钥路径 | `test_tool_gateway_api.py::test_read_paths_symlinks_and_sensitive_files_are_enforced` | PASS；真实路径校验 |
| 写入/Git 分支前缀限制 | `test_tool_gateway_api.py::test_repo_write_and_git_operations_need_allowed_branch` | PASS；分支守卫 |
| 调用上限/真实子进程/审计 | `test_tool_gateway_api.py::test_tests_run_real_subprocess_and_enforces_call_limit` | PASS；已有测试使用受控临时工作区 |
| 跨任务/跨 agent 绑定、任务状态 | `test_tool_gateway_api.py` 执行拒绝与审计用例 | PASS（现有守卫） |
| 工作区遍历/命令注入/超时/安全环境 | `test_tooling.py` 6 项 | PASS；仍非完整 OS 沙箱 |
| T1 无默认授权、默认禁用 | `test_technology_center_api.py::test_t1_tool_workspace_remains_disabled_with_no_default_grants` | PASS：catalog 9、grants 0、execute 503、AgentTool 0 |

> T1 没有修改工具网关或工具库；上述回归是复用既有有效测试，不重复新增同一逻辑。T1 新增的 1 项测试只验证“T1 组织种子后仍无默认授权/工作区禁用”的边界。

## 六、T1 明确未做

- 未启用 `TOOL_WORKSPACE_ROOT`；未创建/启用任何 AgentTool 授权；未调用 `/tools/execute` 成功路径。
- 未启用 LLM 工具调用循环；未接入工具与模型循环、n8n、Docker、数据库或外部 API 工具。
- 未修改 OS/容器网络、出网、防火墙、生产环境、密钥、仓库可见性或分支保护。
- 未将工具执行、代码/QA/SRE 能力写成技术中心当前已具备能力；T2/T3 需逐项批准和实施。
