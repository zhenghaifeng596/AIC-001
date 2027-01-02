# AIC-001｜技术与自动化中心 T2 实施与测试报告

- 报告 ID：`AIC001-TECH-CENTER-T2-IMPLEMENTATION-AND-TEST-REPORT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T2_IMPLEMENTATION_SUBMITTED_FOR_INDEPENDENT_REVIEW — T2_NOT_ACCEPTED — T3/T4_NOT_STARTED — S5_PAUSED**
- 性质：T2 实施、测试、真实 E2E 与交付索引；T2 未验收；不授权生产、T3/T4、S5 恢复或原自动任务恢复。
- 依据：创始人 T1 正式验收（2027-01-02）与 T2 专项授权 `TC-APR-01/02/03/04/05/09`。
- 授权基线：[T2 授权分支与记录](../AIC001_TECH_CENTER_T2_AUTHORIZATION_01_20270102/AIC001_TECH_CENTER_T2_SPECIAL_AUTHORIZATION_RECORD_20270102.md)。
- 交付索引：[角色/工具权限矩阵](./AIC001_TECH_CENTER_T2_ROLE_TOOL_PERMISSION_MATRIX_20270102.md)、[真实 E2E 证据摘要](./AIC001_TECH_CENTER_T2_REAL_E2E_EVIDENCE_SUMMARY_20270102.md)、[验收申请](./AIC001_TECH_CENTER_T2_ACCEPTANCE_APPLICATION_20270102.md)、[机器证据](./AIC001_TECH_CENTER_T2_IMPLEMENTATION_EVIDENCE_20270102.json)、[状态记录](./AIC001_TECH_CENTER_T2_IMPLEMENTATION_STATE_20270102.json)。

## 一、T2 执行结果摘要

- 在 `tech-center-t2-authorization-20270102`（`c17b4628…`）之上完成 T2 实施，分支 `tech-center-t2-implementation-20270102`，实施代码提交 `92e538d8e0473976b276fe59b23bcec78773b2d9`。
- 代码差异：**26 个文件，+4839/-92**（11 个新增、15 个修改），包含源码、测试、沙箱 Dockerfile；**无数据库模型/迁移、无认证/HBA、无仓库可见性/访问/分支保护修改**。
- 技术中心：**5 个角色**（新增 `tech-software-engineer`、`tech-qa-engineer`）；全组织 **13 个智能体、11 个部门、9 个专业定义**；活跃技术服务 **4 个**（`TC-SVC-01/02/03/04`）；RACI **20 行、10 个角色**；工具目录仍 **9 个**。
- 新增受控执行路径：服务绑定 T2 任务只能经既有 `POST /api/v1/specialists/tasks/{id}/run`，由 `TechnologyExecutionService` 执行受控模型—工具循环；工具全部经既有 `ToolGateway`；`tests.run` 由固定摘要 Docker 镜像在无网络、只读根、非 root、只读工作区挂载的沙箱中执行。
- 新增最小人工审批 API：4 条路径、5 个操作；复用现有 `approvals` 表/状态，不新增迁移；仅 founder/admin 可决定；质量/QA `pass` 不是人工批准。
- 测试：**91 项非 live 定向/回归测试全部通过**（0 failures/errors/skipped，23.47s）；**2 项真实 DeepSeek 端到端测试通过**（0 failures/errors/skipped，29.96s）。
- 真实 E2E：RT-01 真实成功（AI 总经理规划 `TC-SVC-03/04`；真实代码/测试写入；真实沙箱 pytest；独立 QA；经理汇总；质量审核 → `awaiting_approval`）；RT-02 真实工具拒绝（`repo.write` 被 `branch_not_allowed` 拒绝、任务失败、无 Output）。
- T2 **尚未经 ChatGPT 独立审查、尚未经创始人正式验收**；本包提交后停止 T2 实施，不自行标记完成、不进入 T3/T4、不恢复 S5 或原自动任务。

## 二、基线与提交

| 项目 | 值 |
|---|---|
| T1 正式验收提交 | `a7664afab444d775a846a0f45d1cc944d662c53e`（T1 验收不代表 T2 验收） |
| T2 实施方案提交 | `046cff55d84e70a4ee6453f8c3280fbc622c14f8` |
| T2 专项授权提交（实施父提交） | `c17b4628e1f6c901269ddfe319f3201044987a59` |
| T2 实施分支 | `tech-center-t2-implementation-20270102` |
| T2 实施代码提交 | `92e538d8e0473976b276fe59b23bcec78773b2d9` |
| T2 测试补充提交 | `18bccfa70b7fabf46a6bd32f0aebdd0c63c5c998`（仅新增一项非 live 错角色测试；生产代码与 live 测试文件未变） |
| 源码差异 | [AIC001_TECH_CENTER_T2_SOURCE_DIFF_20270102.diff](./AIC001_TECH_CENTER_T2_SOURCE_DIFF_20270102.diff)（26 文件，+4839/-92） |
| 源码清单 | [AIC001_TECH_CENTER_T2_SOURCE_MANIFEST_20270102.json](./AIC001_TECH_CENTER_T2_SOURCE_MANIFEST_20270102.json)（26 文件 SHA256、字节数、状态） |
| 提交前密钥扫描 | 实施提交：`SECRET_SCAN_RESULT=PASS files=26 findings=0 mode=staged`；测试补充提交：`SECRET_SCAN_RESULT=PASS files=1 findings=0 mode=staged`（AIC-001 fail-closed 扫描器） |

T2 实施提交与测试补充提交合计涉及下表 26 个文件；T2 报告、证据与校验文件在后续交付提交中加入。T1 基线/T1 验收/T2 方案/T2 授权及此前所有分支保持不变。

## 三、实际代码与接口变更

### 3.1 源码

| 文件 | 类型 | 变更内容 |
|---|---|---|
| `backend/src/ai_company/config.py` | 修改 | 新增默认全部关闭的 T2 运行、工具循环、沙箱、资源/超时/缓冲/并发配置；未设置默认工作区或授权 |
| `backend/src/ai_company/services/technology_center.py` | 修改 | 五角色、四活跃服务（`TC-SVC-01..04`）、20 行 RACI/10 角色、T2 角色工具上限映射、T2 服务绑定校验、T2 禁止动作与策略一致性校验 |
| `backend/src/ai_company/services/organization.py` | 修改 | 两名 T2 专业角色；T2 角色 `max_calls_per_task=10`；组织总数更新为 13 个智能体 |
| `backend/src/ai_company/services/specialist_catalog.py` | 修改 | 新增 `tech-software-engineer` / `tech-qa-engineer` 定义；补充受控循环效率与边界提示 |
| `backend/src/ai_company/schemas/specialists.py` | 修改 | 新增 `TechnologyImplementationResult`、`TechnologyQaResult` 及变更/测试/QA 检查子模型；QA pass 校验 |
| `backend/src/ai_company/services/manager.py` | 修改 | T2 服务仅在 `t2_runtime_enabled` 时进入规划上下文；技术中心子任务服务绑定校验带 T2 开关；提示词按可用服务边界分派 |
| `backend/src/ai_company/services/tool_gateway.py` | 修改 | 可选沙箱 runner；T2 角色只能在 `allow_t2_agents=True` 下执行；T2 角色工具映射；T2 `tests.run` 强制真实沙箱；沙箱 metadata 写入结果摘要 |
| `backend/src/ai_company/tooling/sandbox.py` | 新增 | `DockerSandboxRunner`：固定摘要、只读/断网/非 root/资源限制/安全 inspect/严格超时/并发锁/强制清理/敏感路径拒绝；`build_sandbox_runner` 默认返回 None |
| `backend/src/ai_company/services/technology_execution.py` | 新增 | T2 受控模型—工具循环：服务/角色/任务/工作区校验，逐次模型预算预留结算，工具经 ToolGateway，真实测试结果覆盖自述，循环/模型/工具/耗时/预算上限，成功/失败诚实落库 |
| `backend/src/ai_company/schemas/approvals.py` | 新增 | 最小审批请求/决策/撤回/读取 schema |
| `backend/src/ai_company/services/approvals.py` | 新增 | 复用既有 Approval 表/状态；仅 founder/admin 决定；payload 指纹、单次消费、并发锁、审计；内部 consume gate |
| `backend/src/ai_company/api/routes/approvals.py` | 新增 | 5 个受 T2 开关保护的最小审批操作 |
| `backend/src/ai_company/api/routes/professional.py` | 修改 | T2 角色分发到 `TechnologyExecutionService`；T1 角色保持原路径 |
| `backend/src/ai_company/api/routes/tools.py` | 修改 | 构造 ToolGateway 时注入 T2 沙箱 runner（未启用时为 None） |
| `backend/src/ai_company/api/router.py` | 修改 | 注册 approvals 路由 |
| `deploy/t2-sandbox/Dockerfile` | 新增 | 固定 Python 基础摘要、pytest 9.2.0、非 root 65534、只读设计；仅本地隔离 T2 构建 |

### 3.2 测试文件

- 修改：`test_manager_api.py`、`test_s5_organization_baseline.py`、`test_specialists_api.py`、`test_technology_center_api.py`、`test_technology_center_policy.py`（仅 T2 计数/策略预期）。
- 新增：`t2_test_support.py`、`test_approvals_api.py`、`test_technology_center_t2_api.py`、`test_technology_center_t2_sandbox.py`、`test_technology_center_t2_live.py`。

### 3.3 接口影响

- 新增：`/api/v1/approvals`（POST/GET）、`/api/v1/approvals/{approval_id}`（GET）、`/api/v1/approvals/{approval_id}/decision`（POST）、`/api/v1/approvals/{approval_id}/withdraw`（POST）；全部在 `T2_RUNTIME_ENABLED` 关闭时返回 503。
- 行为变更：既有 `POST /api/v1/specialists/tasks/{id}/run` 对两名 T2 角色分发到受控循环；T2 角色直接 `POST /api/v1/tools/execute` 被拒绝；T1 角色/普通任务不自动获得 T2 工具。
- 未新增执行 API、工具类别、数据库表/字段/迁移、认证模型或生产配置。

## 四、测试环境与命令

| 项目 | 值 |
|---|---|
| Python / pytest | 3.13.18 / 9.2.0 |
| 数据库 | 一次性隔离容器 `ai-company-pg-test-t2`，PostgreSQL 镜像 `8b91ad9fee48`，仅监听 `127.0.0.1:55444`，库 `ai_company_test` |
| 迁移 | `alembic -c database/alembic.ini upgrade head` → `20261229_0003 (head)`（无新增迁移） |
| 模型 | 非 live：FakeProvider；live：既有 DeepSeek provider / `deepseek-flash`（`AIC001_T2_LIVE_TEST=1` 显式开启） |
| 沙箱 | 本地镜像 `aic001-t2-sandbox:pytest-9.2.0`，固定 ID `sha256:573ba68059641653a8d902a6ebae6bdf03040557d01964a113b279a0ae63ec8c` |
| 服务 | 仅进程内 FastAPI TestClient + 隔离测试库/临时工作区/Docker；未启停 8000 API、55433 既有库或 n8n |

非 live 定向/回归命令（在交付代码树运行）：

```bash
export AI_COMPANY_TEST_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:55444/ai_company_test"
export T2_SANDBOX_IMAGE="aic001-t2-sandbox:pytest-9.2.0"
export T2_SANDBOX_IMAGE_ID="sha256:573ba68059641653a8d902a6ebae6bdf03040557d01964a113b279a0ae63ec8c"
.venv/bin/python -m pytest \
  backend/tests/test_technology_center_policy.py \
  backend/tests/test_technology_center_api.py \
  backend/tests/test_technology_center_t2_api.py \
  backend/tests/test_technology_center_t2_sandbox.py \
  backend/tests/test_approvals_api.py \
  backend/tests/test_manager_api.py \
  backend/tests/test_specialists_api.py \
  backend/tests/test_s5_organization_baseline.py \
  backend/tests/test_tool_gateway_api.py \
  backend/tests/test_a4_model_budget.py \
  backend/tests/test_database_metadata.py \
  backend/tests/test_schemas.py \
  backend/tests/test_tooling.py \
  -ra --junitxml=<targeted-junit.xml>
```

静态检查：`ruff check` 与 `ruff format --check` 对 25 个 Python 变更文件全部通过（Dockerfile 不属 Python 检查范围）。

## 五、测试结果与覆盖

| 测试模块 | 项数 | 结果 |
|---|---:|---|
| `test_technology_center_policy.py` | 6 | PASS |
| `test_technology_center_api.py`（T1 绑定回归） | 4 | PASS |
| `test_technology_center_t2_api.py`（新增） | 9 | PASS |
| `test_technology_center_t2_sandbox.py`（新增，真实 Docker） | 4 | PASS |
| `test_approvals_api.py`（新增） | 5 | PASS |
| `test_manager_api.py`（受影响回归） | 10 | PASS |
| `test_specialists_api.py`（受影响回归） | 11 | PASS |
| `test_s5_organization_baseline.py`（组织基线） | 2 | PASS |
| `test_tool_gateway_api.py`（既有工具网关回归） | 7 | PASS |
| `test_a4_model_budget.py`（预算回归） | 10 | PASS |
| `test_database_metadata.py`（表/约束不变性） | 8 | PASS |
| `test_schemas.py`（schema 兼容） | 9 | PASS |
| `test_tooling.py`（既有工具库回归） | 6 | PASS |
| **合计** | **91** | **91 passed, 0 failed, 0 errors, 0 skipped** |

- JUnit：[AIC001_TECH_CENTER_T2_TARGETED_JUNIT_20270102.xml](./AIC001_TECH_CENTER_T2_TARGETED_JUNIT_20270102.xml)（`tests=91, failures=0, errors=0, skipped=0, time=23.472s`；hostname 已脱敏为 `redacted-local-host`）
- 日志：[AIC001_TECH_CENTER_T2_TEST_LOG_20270102.txt](./AIC001_TECH_CENTER_T2_TEST_LOG_20270102.txt)（`91 passed in 23.47s`）
- 机器证据：[AIC001_TECH_CENTER_T2_IMPLEMENTATION_EVIDENCE_20270102.json](./AIC001_TECH_CENTER_T2_IMPLEMENTATION_EVIDENCE_20270102.json)

### 5.1 新增/加强测试证明的能力

1. **组织与策略**：技术中心 5 角色、活跃服务 4 个、RACI 20/10、T2 服务仅在开关开启时可用；T2 沙箱/循环/授权默认 fail closed。
2. **服务绑定执行**：`TC-SVC-03/04` 只允许对应角色；T2 角色直接工具调用被拒绝；无显式授权时循环在调用模型前拒绝；模型只看到实际已授予工具。
3. **真实工具与沙箱**：FakeProvider 成功链通过真实 ToolGateway、Docker 沙箱、真实 pytest 完成代码写入—测试—QA—汇总—质量审核—`awaiting_approval`。
4. **Git 受限工具**：`test_t2_git_branch_creation_then_write_on_approved_branch` 验证 `git.create_branch`（授权前缀 `t2/`）→ 批准分支写入 → 真实沙箱测试成功；`main` 写入拒绝由真实 RT-02 与 FakeProvider 拒绝测试覆盖。
5. **限额**：模型调用上限、工具调用上限、沙箱严格执行超时、任务预算门均有自动化测试；触发时失败并记录，不继续执行。
6. **审批状态机**：仅 founder/admin 决定；成员 403；重复决定 409；拒绝/撤回/过期阻断执行；payload 指纹校验；单次消费与并发仅一次成功；批准不自动执行。
7. **隔离与安全**：非 root/断网/只读根/只读工作区/受限 tmpfs/资源限制/镜像摘要校验/`.env` 拒绝/容器清理；路径/分支/角色拒绝写入审计。

### 5.2 测试范围披露

- 91 项中，T2 新增与 T1 受影响核心测试之外，另包含既有工具网关、工具库、schema、模型预算、数据库元数据的补充回归；这些测试只在隔离测试库、临时工作区与受控沙箱中运行，不代表生产启用。
- RT-01/RT-02 为真实 DeepSeek 调用；其余 91 项使用 FakeProvider 或纯策略/隔离 Docker 测试，**不计入真实任务数量**。
- 真实任务、调试运行、成本与证据缺口详见[真实 E2E 证据摘要](./AIC001_TECH_CENTER_T2_REAL_E2E_EVIDENCE_SUMMARY_20270102.md)。

## 六、真实端到端结果

### 6.1 RT-01（最终代码树）

- 真实 AI 总经理规划出 `TC-SVC-03`（`tech-software-engineer`）和 `TC-SVC-04`（`tech-qa-engineer`）服务绑定子任务。
- 根任务 `awaiting_approval`；实现与 QA 子任务 `completed`；两个 Output（实现/QA）；无 Approval 行（未触发受保护操作）。
- 14 次真实模型调用（根 3、实现 7、QA 4）；全部 `ModelUsage` 与预算预留在账本中，预留全部 `settled`；模型调用点 `manager_plan`、`manager_summary`、`quality_review`、`specialist_run`。
- 真实成本 USD **0.007244** / CNY **0.063753**；单任务均低于 USD 0.50。
- 真实工具：实现角色 `repo.read ×2`、`repo.write ×2`、`tests.run ×1`；QA 角色 `repo.read ×2`、`tests.run ×1`；全部经 ToolGateway 允许并成功；两次沙箱测试退出码 0、`container_removed=true`。
- 验收断言：`math_utils.py` 返回 `a + b`；新增边界用例 `add(-1, 1) == 0`；真实 pytest `2 passed`；QA `verdict=pass`；质量审核 pass；根任务 `awaiting_approval`。
- JUnit 中 RT-01 时间：22.552s；证据：[RT01_SUCCESS](./AIC001_TECH_CENTER_T2_RT01_SUCCESS_EVIDENCE_20270102.json)。

### 6.2 RT-02（最终代码树）

- 真实总经理规划成功；工作区在 `main`，软件角色无 `git.create_branch` 授权；真实模型尝试 `repo.write` 被 `branch_not_allowed` 拒绝。
- 4 次真实模型调用；成本 USD **0.001973** / CNY **0.017364**；实现子任务 `failed`；无 Output；无自动 QA/汇总/质量审核/审批；根任务 `assigned`。
- 工具审计：`repo.read` allowed ×2；`repo.write` denied ×1；拒绝和失败写入 `ToolExecution`/`TaskLog`。
- JUnit 中 RT-02 时间：6.945s；证据：[RT02_DENIAL](./AIC001_TECH_CENTER_T2_RT02_DENIAL_EVIDENCE_20270102.json)。

最终 live JUnit：[AIC001_TECH_CENTER_T2_LIVE_JUNIT_20270102.xml](./AIC001_TECH_CENTER_T2_LIVE_JUNIT_20270102.xml)（2 tests，0 failures/errors/skipped，29.967s）；日志：[AIC001_TECH_CENTER_T2_LIVE_TEST_LOG_20270102.txt](./AIC001_TECH_CENTER_T2_LIVE_TEST_LOG_20270102.txt)（`2 passed in 29.96s`）。

## 七、安全、隔离与审批边界

- 默认关闭：`t2_runtime_enabled=false`、`t2_tool_loop_enabled=false`、`t2_sandbox_enabled=false`；无默认工作区或默认 AgentTool 授权。
- T2 直接工具路由拒绝；T2 角色工具映射；无显式启用授权时循环拒绝；只展示已授予工具；服务绑定/角色/任务/访问权限校验。
- 沙箱：`--network none`、只读根、非 root `65534:65534`、工作区只读挂载、`/tmp` 受限 tmpfs、CPU/内存/pids/`nofile` 限制、cap-drop ALL、no-new-privileges、固定白名单环境、固定镜像摘要、创建后 inspect 安全校验、严格超时、并发 1、强制删除容器。
- 审批：仅 founder/admin；AI/QA/质量审核器不能作审批人；质量/QA pass 不是批准；无公开 consume；当前 T2 未执行任何需要受保护外部操作的任务，因此最终 RT-01 仅到 `awaiting_approval`，未生成 Approval 行。
- 禁止事项保持：无生产部署、生产数据库/认证/HBA、密钥、真实 n8n、付费服务、云资源、仓库可见性/访问/分支保护修改、自动 push/merge、S5 恢复、原自动任务恢复。

## 八、范围说明、已知缺口与未完成事项

1. **调用点复用**：为遵守“T2 不新增数据库表/字段/迁移”，T2 循环使用既有 `specialist_run` 预算 call site，未登记新的 DB call site；所有调用仍走既有 `ModelUsage` 与预算预留—结算。未新增迁移。
2. **宿主写入/容器测试边界**：`repo.write` 在宿主受控工具网关中写入专用临时工作区；只有 `tests.run` 在隔离容器中执行，工作区以只读方式挂载进容器。容器不能写回宿主工作区；代码写入不能绕过 ToolGateway 路径/分支/授权校验。
3. **审批服务未接入真实受保护动作**：T2 范围内没有生产部署/外部发布等受保护操作，`ApprovalService.consume` 是内部 gate 并经测试验证；没有公开 consume API，也没有实际执行受保护生产操作。
4. **真实调用证据缺口**：早期两次 live 调试运行未保留完整原始证据（详见真实 E2E 摘要 §四）：一次为测试库清理前未落盘，一次为证据目录重置；已披露已知/上界成本，并以 teardown 落盘修复后续证据保留。A 次精确用量不可重算，B 次 CNY 未保留。
5. **跨运行日预算**：应用日预算门在每次隔离测试库运行中生效（20 CNY）；测试库一次性隔离/清理，跨运行累计上限由操作者按保留证据核对，保守上界 ≤ CNY 8.242838，低于 20 CNY。该口径在真实 E2E 摘要中披露。
6. **Git 工具覆盖**：最终真实任务未调用 Git 工具；`git.create_branch` 通过 FakeProvider 集成测试覆盖；`git.stage`/`git.commit` 仅有角色映射与既有工具网关回归，未作为 T2 集成步骤执行。真实工具使用为最小授权子集。
7. **未完成**：ChatGPT 独立审查未进行；创始人 T2 正式验收未记录；T3/T4 未开始；S5 暂停；原自动任务 paused/disarmed。不得将本报告视为这些事项已完成。
8. **未授权/禁止操作均未执行**：本报告与证据不包含生产、密钥、真实 n8n、付费/云、数据库迁移、仓库可见性/访问/分支保护修改，也不包含自动 push/merge、自动进入 T3/T4 或恢复 S5/自动任务。

## 九、清理与受保护状态（交付时核验）

- 一次性 T2 测试库容器 `ai-company-pg-test-t2` 已删除；端口 `55444` 已释放。
- 既有服务未触碰：8000 API 仍在监听（既有 Python 进程）；55433 既有数据库仍在监听。
- 沙箱容器（label `aic001.t2.sandbox=true`）：**0**；临时测试工作区已清理；T2 沙箱镜像保留用于后续经批准的独立复现，不包含在仓库中。
- T2 测试镜像与 Dockerfile 已固定摘要；未上传镜像二进制或主机 `.env`。
- 受保护状态（只读核验）：S5 = `S5_PAUSED_PENDING_TECH_CENTER_CORE_ACCEPTANCE`，未恢复；原自动任务 Goal = `paused` / `activation=disarmed`（revision 23，rounds 23/24，schedules 0），未关闭、未删除、未恢复。
- 交付后停止新增 T2 实施；等待 ChatGPT 独立审查与创始人 T2 正式验收。T2 正式验收前不提交 S5 恢复申请。

## 十、建议的审查顺序

1. 先读[验收申请](./AIC001_TECH_CENTER_T2_ACCEPTANCE_APPLICATION_20270102.md)与[真实 E2E 摘要](./AIC001_TECH_CENTER_T2_REAL_E2E_EVIDENCE_SUMMARY_20270102.md)，核对 T2-1～T2-9 的真实/辅助证据。
2. 再核对[角色/工具权限矩阵](./AIC001_TECH_CENTER_T2_ROLE_TOOL_PERMISSION_MATRIX_20270102.md)、[源码差异](./AIC001_TECH_CENTER_T2_SOURCE_DIFF_20270102.diff)、[源码清单](./AIC001_TECH_CENTER_T2_SOURCE_MANIFEST_20270102.json)与 91 项 JUnit。
3. 阅读[机器证据](./AIC001_TECH_CENTER_T2_IMPLEMENTATION_EVIDENCE_20270102.json)和[状态记录](./AIC001_TECH_CENTER_T2_IMPLEMENTATION_STATE_20270102.json)，核对成本、预算、清理、缺口与未完成事项。
4. 由 ChatGPT 独立审查后，再由创始人正式验收 T2；在此之前 T2 仍未验收。
