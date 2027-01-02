# AIC-001｜S5-W4 就绪评估与 S5-6 测试设计（待创始人决定后执行）

- 文档 ID：`AIC001-S5-W4-READINESS-AND-TEST-DESIGN-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 性质：**S5_READINESS_TEST_DESIGN_PREPARED — PENDING_FOUNDER_DECISIONS — S5_NOT_ACCEPTED**
- 本轮方式：只读源码/测试检查与测试设计；**未运行测试、未查询数据库、未调用真实模型、未修改代码或任何状态**。
- 依据：[创始人 S3 验收决定第 8 点](../AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_01_20270102/AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_RECORD_20270102.md)、[S5 入口与八部门责任主体映射决策请求](../AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_ENTRY_AND_RESPONSIBILITY_MAPPING_DECISION_REQUEST_20270102.md)、[R4 WBS](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_FINAL_UNIFIED_WBS.json)、[验收标准 §6 / §6.1](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_ACCEPTANCE_CRITERIA.md)。

> 本文件是条件性设计与评估。S5 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`、S5-W4 仍为 `PARTIALLY_IMPLEMENTED`、均 `formally_accepted=false`。未确认的映射、未批准的运行时范围不得计为完成。

## 一、S5 验收要求与当前资产对照

WBS 的 S5-6 要求：八部门责任主体映射完整性检查（8/8 均有可核验责任主体且状态为已确认）、幂等种子测试、权限/分配/质量审核测试、独立测试库；S5 验收还需独立审查与创始人确认。

| 编号 | 验收要求（摘要） | 现有资产（只读检查） | 当前缺口 / 待决 |
|---|---|---|---|
| S5-1 | 八个业务部门均存在且可枚举，代码/名称/职责可查 | 组织种子含 11 个部门（8 个业务部门 + 3 个支撑中心）；`test_organization_seed_is_idempotent` 断言 11 部门/11 智能体；`GET /api/v1/agents` 可按库读取智能体（含 `department_id`），但**未见部门列表 API** | 可用只读 DB 查询/种子测试/Agent 列表作为证据；是否需要新增只读组织视图 API 由创始人/实施决定 |
| S5-2 | 8 部门责任主体映射表 8/8 有真实、可核验、创始人确认的责任主体 | WBS 已预置 8 行表；当前 3 个候选（`strategy`→AI 总经理，`market_research`/`content_marketing`→现有主管候选）、5 个未覆盖（`sales_customer_service`、`product_rd`、`operations`、`finance`、`hr_admin`）；未确认 | **主要缺口**：创始人须确认 3 候选并决定 5 个未覆盖部门（复用现有角色 / 新增角色 / 暂缓）；映射状态当前均为候选或未覆盖 |
| S5-3 | 任务被分配至部门及负责人/智能体；状态与 TaskLog/输出可查 | 既有 `test_plan_success_persists_subtasks_and_audit_usage`、`test_market_specialist_success_persists_output_usage_and_audit` 等覆盖可执行部门链路；`test_invalid_plan_fails_without_children_and_retry_counts_toward_quota` 以 `finance` 作为无效部门，说明当前不能向 `finance` 规划 | 当前 `manager._available_departments` 仅路由到有部门主管且属于 `TASK_EXECUTOR_DEPARTMENT_CODES` 的部门；八业务部门中只有 `market_research`、`content_marketing`。范围口径待 D-S5-03 |
| S5-4 | 汇总与质量审核可运行；质量 pass 仅使任务 `awaiting_approval`，不自动批准/发布 | 既有 `test_summary_requires_completed_children_and_persists_manager_summary`、`test_full_specialist_summary_quality_flow_awaits_human_approval`、`test_quality_review_can_fail_without_auto_approval` | 既有测试可作回归参考；S5-6 需在独立测试库重新取得 S5 阶段证据（本轮未重跑） |
| S5-5 | 未授权用户执行分配/审批或跨部门越权时被拒 | 既有 `test_manager_only_allows_task_owner_or_privileged`、`test_specialist_department_and_owner_guards`、`test_a4_auth_permissions.py` 等 | 需在最终映射/运行时口径确定后，补 S5 阶段权限/审计证据；不得因映射而自动授予新权限 |
| S5-6 | 阶段测试集、独立审查、创始人验收 | 尚未形成 S5 阶段测试集/审查结论/验收记录 | 待 D-S5-01～03 决定，实施后生成 S5 测试集并提交独立审查与创始人验收 |

补充：R4 WBS 将 S5-W4 的计划窗口排在 2027-01-10 之后并标记 `DEFERRED_FOUNDER_ROLE_MAPPING_AND_CAPACITY`；创始人 2027-01-02 已指示按路线推进 S5。本设计按该指示准备，角色映射、容量与正式验收仍需按决定处理。

## 二、既有测试资产（只读定位，本轮未运行）

- 组织种子：`backend/tests/test_manager_api.py::test_organization_seed_is_idempotent`（11 部门、11 智能体、二次种子不新增、7 个专业角色、AI 总经理名称）。
- 专业角色目录：`backend/tests/test_specialists_api.py::test_specialist_catalog_seed_has_professional_roles`。
- 经理规划/权限：`backend/tests/test_manager_api.py::test_plan_success_persists_subtasks_and_audit_usage`、`test_manager_only_allows_task_owner_or_privileged`、`test_invalid_plan_fails_without_children_and_retry_counts_toward_quota`（以 `finance` 为无效部门）。
- 汇总/质量审核：`backend/tests/test_manager_api.py::test_summary_requires_completed_children_and_persists_manager_summary`、`backend/tests/test_specialists_api.py::test_full_specialist_summary_quality_flow_awaits_human_approval`、`test_quality_review_can_fail_without_auto_approval`。
- 专业执行/权限：`backend/tests/test_specialists_api.py::test_market_specialist_success_persists_output_usage_and_audit`、`test_specialist_department_and_owner_guards`。
- 认证与角色权限：`backend/tests/test_a4_auth_permissions.py`。

> 上述测试是历史资产，**不等于 S5-6 已执行证据**。S5-6 需在创始人决定后，在独立测试库以受控方式重跑 S5 相关定向测试并保存新证据；不重复运行与 S5 无关的已通过阶段测试。

## 三、待创始人决定（不自动沿用）

1. **D-S5-01 S1 依赖：** 允许 S1 历史映射作为 S5 正式验收非阻断、要求先验收 S1、或暂缓 S5；
2. **D-S5-02 映射：** 确认三个候选，并选择五个未覆盖部门复用现有角色兼任 / 批准新增角色 / 暂缓；
3. **D-S5-03 运行时口径：** 最小口径（映射 8/8 + 现有任务链可运行，现有可执行部门示例）或全部门可执行（八业务部门均可由 AI 总经理规划、分配、执行）；
4. **D-S5-04 准备授权：** 是否可在决定作出前继续只读评估、映射材料与测试设计。

若 D-S5-02 选择复用现有角色：按决策请求中的建议映射（AI 总经理兼管 `sales_customer_service`、`operations`、`finance`、`hr_admin`，技术部主管兼任 `product_rd`）仅为建议，须创始人逐项确认或修改；不得将候选/建议写成已确认。

## 四、建议的最小实施路径（条件性：假设 D-S5-02 A 且 D-S5-03 A）

1. **形成创始人确认记录**：将创始人确认后的 8 行映射写入正式 S5-W4 映射确认记录（状态由候选/未覆盖改为已确认）。
2. **映射可核验化（不改数据库结构/权限）**：
   - 以仓库内机器可读映射文件 + 只读校验脚本/测试为主要方式，核对 8/8 映射全部有责任主体、每个 slug 在隔离测试库的种子中真实存在；
   - 不新增角色、不修改任务路由、不修改数据库结构或权限；
   - 如创始人希望系统内提供只读组织视图，另行确认是否新增只读 API（属增强，不在最小路径默认范围）。
3. **定向测试**：新增 S5 映射完整性测试；在独立测试库重跑与 S5 相关的既有组织种子、任务分配/执行/汇总/质量审核与权限定向测试；保存脱敏证据与结果。
4. **提交 S5-6 正式测试集及审查**：按第五节矩阵生成 S5 测试集与报告，提交 ChatGPT 独立审查，再由创始人决定 S5 验收。

若 D-S5-03 选择 **全部门可执行（B）**：现有约束（`manager._available_departments` 要求部门主管且在 `TASK_EXECUTOR_DEPARTMENT_CODES`；`professional.run` 校验 `agent.department_id == task.department_id`）意味着需修改路由/执行/权限规则或新增角色，属扩大范围，须另批范围、工时与预算；在获批前不实施。

## 五、S5-6 测试矩阵草案（尚未执行；结果待实施后填入）

| 测试 ID | 对应要求 | 测试方法（拟） | 预期结果 / 证据 | 依赖 |
|---|---|---|---|---|
| `S5-T-01` | S5-1 | 隔离测试库执行组织种子；只读查询部门与业务部门代码；核对 Agent 所属部门 | 8 个业务部门（及 3 个支撑中心）全部存在且可枚举；记录部门代码/名称 | 无（按决定后的范围执行） |
| `S5-T-02` | S5-2 | 读取创始人确认后的映射记录；逐部门验证责任主体 slug 在隔离测试库中存在、类型/归属符合确认范围；核对无候选/未覆盖 | 8/8 全部为已确认且可核验；无新角色；无候选冒充 | D-S5-02 |
| `S5-T-03` | S5-W4 | 隔离测试库连续执行两次种子；比较部门/智能体计数与 ID | 幂等：第二次无新增；11 部门/11 智能体（或决定后批准的准确数量）稳定 | D-S5-02（如新增角色则数量随批准变化） |
| `S5-T-04` | S5-3 | 通过任务 API 创建任务，经理规划 → 分配给决定后批准的可执行部门/责任主体；专业智能体执行 | 任务/子任务状态、`assigned_agent_id`、TaskLog、Output 可查；状态使用既有枚举 | D-S5-03（最小口径用现有可执行部门示例） |
| `S5-T-05` | S5-4 | 汇总已完成子任务并执行质量审核；覆盖 pass 与阻断/不通过两路径 | 质量 pass 仅到 `awaiting_approval`，不自动批准/发布；阻断不能为 pass | D-S5-03 |
| `S5-T-06` | S5-5 | 未认证、非任务所有者、跨部门/非执行角色尝试分配或执行 | 分别返回 401/403/409 等；不产生模型调用或伪造完成；审计/TaskLog 记录 | D-S5-02/D-S5-03 |
| `S5-T-07` | 边界 | 核对本次映射未新增角色、未新增数据库结构/权限；映射仅用于批准范围 | 无未授权变更；数据库结构/权限未变 | 实施后核对 |
| `S5-T-08`（条件性） | D-S5-03 B | 八业务部门逐一经理规划/分配/执行 | 全部可运行；涉及额外实现，须另批范围与工时 | 仅在 B 获批后设计 |

测试环境约定：独立测试库；优先使用 FakeProvider 或受控测试替代，**不默认发起真实模型调用**；如需真实调用，另行确认预算与授权。证据需含测试日志/结果、任务/TaskLog/Output、脱敏组织与映射核验、令牌泄漏扫描与临时环境清理记录。

## 六、本轮未做事项与停止条件

- 未运行任何测试、真实模型调用、数据库查询或服务操作；
- 未创建/修改部门、智能体、任务路由、组织种子、数据库结构/权限、WBS 或验收状态；
- 未将候选或建议映射写成已确认，未替创始人作决定；
- 仅在允许范围内完成只读评估与测试设计；**待创始人回复 S5 决策请求后，再按决定实施、测试并提交 S5-6 独立审查与创始人验收。**

## 七、证据入口

- [S5 入口与八部门责任主体映射决策请求](../AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_ENTRY_AND_RESPONSIBILITY_MAPPING_DECISION_REQUEST_20270102.md)
- [S5 映射决策草稿 JSON](../AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_EIGHT_DEPARTMENT_MAPPING_DRAFT_20270102.json)
- [S3 正式验收与 S5 进入记录](../AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_01_20270102/AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_RECORD_20270102.md)
- [S5 测试矩阵草案 JSON](./AIC001_S5_W4_TEST_MATRIX_DRAFT_20270102.json)
