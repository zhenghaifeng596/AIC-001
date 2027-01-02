# AIC-001｜技术中心 T2 最小人工审批机制设计

- 文档 ID：`AIC001-TECH-CENTER-T1-T2-HUMAN-APPROVAL-DESIGN-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T1_DESIGN_ONLY — 未实现、未新增 API/字段 — 需 T2 专项批准**
- 性质：T2 最小人工审批机制设计；不是审批功能已实现，不是 T1/T2 验收。
- 依据：创始人 T1 指令 §二.5、§四、§五.8；现有 `Approval` 模型与质量审核边界。
- 相关：[服务目录与复用](./AIC001_TECH_CENTER_T1_SERVICE_CATALOG_AND_REUSE_PLAN_20270102.md)、[工具权限设计](./AIC001_TECH_CENTER_T1_TOOL_PERMISSION_AND_ISOLATION_DESIGN_20270102.md)、[T0 专项清单](../AIC001_TECH_CENTER_T0_ASSESSMENT_AND_PLAN_01_20270102/AIC001_TECH_CENTER_T0_SPECIAL_APPROVAL_REGISTER_20270102.md)。

## 一、结论与现状

**可行性结论：优先复用现有 `Approval` 表与状态，可在不新增数据库表/枚举值的情况下承载 T2 最小人工审批；但必须新增审批 API/服务层（或向现有操作入口增加审批检查），且这些 API 在 T1 未获授权、未实现。**

当前事实：

- `Approval` 已有：`task_id`、`operation_type`、`summary`、`payload`、`status`（`pending/approved/rejected/cancelled/expired`）、`requested_by_id`、`approver_id`、`decision_note`、`requested_at`、`decided_at`、`expires_at`。
- 当前只有 ORM/迁移层模型与测试，**没有审批 API/审批 UI/通用审批后台**。
- `/quality/tasks/{id}/review` 的 `pass` 只把 Task 置为 `awaiting_approval`，**不创建 Approval 行、不自动批准、不执行受保护操作**；`Approval` 行数为 0 已由 T1 集成测试验证。
- 不存在“AI 自动审批通过”的路径；T1 不新增。

## 二、最小角色与权限

| 角色 | 谁 | 权限 | 禁止 |
|---|---|---|---|
| 申请人 | 任务所有者/需求发起人（人类用户）或按任务政策授权的系统组件 | 对已判定需要审批的受保护操作发起审批请求；填写 operation_type、摘要、范围、payload；在未执行前撤回 | 不能批准自己的请求（唯一创始人例外在下文明确记录）；不能篡改已决审批 |
| 审批人 | 人类 founder/admin（由现有 JWT/用户系统认证） | 查看请求与证据；在有效期内批准或拒绝，填写 decision_note | AI 智能体、质量审核智能体、技术中心主管、无权用户不能批准；不能批准已撤回/已过期/已消费的请求 |
| 执行者 | 获批受保护操作的服务层/平台操作者 | 只能在有效 `approved` 审批下，按 payload 同一范围执行一次 | 未审批/拒绝/撤回/超时/已消费不得执行；不得扩大操作范围 |
| 审计者 | founder/admin、后续经批准审计角色 | 查询审批、TaskLog、操作审计 | 不能以查看代替审批；不自动修改审批结论 |

> 人工审批是**人类用户对受保护操作的授权**，不是 AI 质量结论。质量审核 pass 只是进入 `awaiting_approval`；它既不是“批准”，也不是“执行”。

## 三、审批对象与最小 API 设计（T2 申请范围，不是 T1 实施）

### 3.1 审批对象

`Approval` 关联 Task；`operation_type` 明确受保护操作（例如未来 T2 某个已获批准的受控工具执行、或外部动作）。最小设计应先覆盖**单一、可命名、与任务绑定的受保护操作**；T1/T2 不定义“任意生产操作通用审批”平台。

`payload` 至少包含：操作类型、任务/服务/角色标识、操作参数摘要/指纹、允许环境、预算/调用上限（若适用）、期限、证据引用、预期结果与停止条件。**不得存密钥明文**。

### 3.2 最小 API（建议，新增 API 需 TC-APR-09 窄化批准）

| 方法/路径 | 用途 | 权限/约束 |
|---|---|---|
| `POST /api/v1/approvals` | 为任务创建一条 `pending` 审批请求（`expires_at` 必填） | 任务所有者/founder/admin；仅允许已定义的 operation_type；拒绝重复未决请求；写 TaskLog `approval.requested` |
| `GET /api/v1/approvals/{approval_id}` | 查看单条审批及关联 Task/证据 | 申请人、founder/admin；其他用户 404/403 |
| `GET /api/v1/approvals` | 分页列出可见审批 | 申请人看自己；founder/admin 可看全部；筛选 task/status |
| `POST /api/v1/approvals/{approval_id}/decision` | 以 `{"decision":"approve"|"reject","note":...}` 决策 | 仅人类 founder/admin；行锁；pending 且在有效期内；重复决策 409；写 TaskLog/Task 状态 |
| `POST /api/v1/approvals/{approval_id}/withdraw` | 申请人撤回尚未消费的审批（pending 或 approved 但未消费） | 仅申请人/founder/admin；映射 `Approval.status=cancelled`，payload 记录 `reason_code=withdrawn`；已消费不可撤回；写 TaskLog |

- 不新增“AI 审批”接口；不增加通用生产操作后端或自动执行器。
- 无 UI 要求；最小实现可先 API + TaskLog。若需要审批后台/管理界面，另属 TC-APR-09/ S6 边界，T1 不实施。
- 如审批列表/搜索需求需要，后续可增加；T1 仅建议最小集合。

### 3.3 超时与撤回映射

- **撤回**（申请人主动）：`pending → cancelled`（payload `reason_code=withdrawn`）；`approved` 但尚未消费也可撤回，转为 `cancelled`，之后不可执行。
- **超时**：以 `expires_at` 为准；读取、决策和执行入口在每次操作前检查当前时间；过期将 `pending → expired`（懒清理）；不要求 T2 新增后台 Worker。
- **批准**：`pending → approved`，记录 `approver_id/decided_at/decision_note`；批准是**单次操作的授权**，不得自动执行。
- **拒绝**：`pending → rejected`，记录决定与原因；不得执行。

## 四、任务状态变化（不新增 TaskStatus）

| 事件 | Approval 状态 | Task 状态 | 说明 |
|---|---|---|---|
| 创建审批请求 | `pending` | 保持 `awaiting_approval` | 请求进入人工队列；不执行受保护操作；写 TaskLog |
| 批准 | `approved` | **保持 `awaiting_approval`** | 批准本身不等于执行，也不等于完成；执行器需再次核验审批 |
| 受保护操作成功执行 | `approved`（记录一次性消费） | 视操作类型进入 `completed`（或既有流程定义的后续状态） | 只有实际执行成功才完成任务；不得以批准代替 Output/执行证据 |
| 受保护操作执行失败 | `approved`（已消费） | `failed` | 写失败日志/错误，不伪造成功；初始失败可重试策略另行批准 |
| 拒绝 | `rejected` | `failed` | 写 TaskLog `approval.rejected`；不得执行；申请人可修改后重新创建 Task/审批（不复用被拒绝审批） |
| 申请人撤回 | `cancelled`（reason=withdrawn） | `cancelled` | 若未执行；写 TaskLog；已消费不可撤回 |
| 超时 | `expired` | `cancelled` | 不得执行；写 TaskLog `approval.expired`；如需继续，新建审批，不延长已过期记录 |

> 由于当前 TaskStatus 没有 `approved`，本设计不以批准直接修改任务为 `completed`；批准是操作前置条件，完成必须有实际执行结果。该映射不新增数据库枚举/字段。

## 五、审批与 Task/TaskLog 关联

- `Approval.task_id` 为强制关联；审批必须能追溯到同一 Task 和服务/操作。
- 创建/决策/撤回/超时/消费均在关联 Task 写 TaskLog，建议事件：
  `approval.requested`、`approval.approved`、`approval.rejected`、`approval.withdrawn`、`approval.expired`、`approval.consumed`。
- TaskLog details 记录：`approval_id`、`operation_type`、`requested_by_id`、`approver_id`、`decision`、`from_status`、`to_status`、`expires_at`、`payload_sha256`（不记敏感原文）。
- 审批记录不替代工具 `ToolExecution` 审计；如未来用于工具执行，`ToolExecution.approval_id` 应与有效 Approval 关联并在执行前校验。两者均保持只追加/不可伪造证据。

## 六、未审批不得执行：执行闸门设计

1. 受保护操作入口必须接收 `approval_id`（或从 Task 唯一关联的待执行审批中解析，但不得猜测）。
2. 执行前锁行检查：Approval 存在；`task_id` 匹配；`status=approved`；`expires_at` 未过；`approver_id` 存在且为人类 founder/admin；`operation_type` 与执行请求一致；`payload` 指纹一致；未被消费。
3. 任一检查失败：拒绝执行（403/409），写拒绝审计/TaskLog，不调用工具/模型/外部系统。
4. 执行消费必须与操作审计原子提交：记录 `approval.consumed`（TaskLog details 或 `Approval.payload` 的消费记录 + Task 状态）并在同一事务内锁定 Approval/Task；重复执行返回 409，禁止二次使用。
5. 审批的时间、操作范围、环境、预算/次数、停止条件以 payload 为准；执行器不得扩大到未批准范围。
6. 本次设计优先不新增 `consumed_at` 字段；若评审认为必须在数据库字段级记录一次性消费，则需新增迁移/字段，按 TC-APR-08 另行提交批准，T1 不实施。

## 七、授权、质量审核与审批的分离

- **质量审核**：AI 质量审核智能体输出 pass/needs_revision；pass 只置 `awaiting_approval`；不自动创建或决定批准。
- **人工审批**：只有人类 founder/admin 可批准/拒绝；AI 智能体不能作为 approver，不能通过提示词或工具调用绕过。
- **技术中心**：技术中心主管/两名专业角色不拥有审批批准权限；它们只能作为需求方/申请参与者提供技术方案和证据。
- **平台操作**：在生产/数据库/密钥/付费/部署等仍需专项批准的事项中，审批不替代该事项本身的专项批准；两者可叠加，不可互相替代。

## 八、T1/T2 边界、最小测试计划与需批准事项

- **T1 已完成**：仅设计；复核现有 `Approval` 字段与状态可复用；验证当前 `awaiting_approval` 边界、无自动 Approval、无自动执行；未新增审批 API/表/字段。
- **T2 待批准后最小测试**：
  1. 创建→pending、仅关联 Task；未决/拒绝/撤回/过期均无法执行；
  2. approve/reject 只能 founder/admin；AI/质量审核/普通成员不可批准；
  3. approve 不改变 Task 为 completed、不触发执行；批准后单次消费成功后完成；
  4. 拒绝→Task failed；撤回→cancelled；超时→expired/cancelled；重复决策/重复执行 409；
  5. TaskLog/Approval 关联、payload 指纹、审批与工具/受保护操作的审计一致；
  6. 回滚/禁用开关：审批服务异常 fail closed，不能退化为无审批执行。
- **需要的专项批准**：TC-APR-09（仅 T2 最小审批 API 的窄化范围；与原 V3 Step5 通用审批后台分开，避免无意扩大）；若需数据库字段/迁移，则另按 TC-APR-08 批准；任何受保护真实操作仍按 TC-APR-01～07 对应事项批准。
- **T1 不批准、不实施**以上 API/字段/生产操作；本文件只是 T1 必须提交的 T2 机制设计。
