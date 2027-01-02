# AIC-001｜技术中心服务目录、需求流程与现有结构复用方案

- 文档 ID：`AIC001-TECH-CENTER-T1-SERVICE-CATALOG-AND-REUSE-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T1_IMPLEMENTATION_SUBMITTED_PENDING_INDEPENDENT_REVIEW — T1_NOT_ACCEPTED**
- 性质：T1 服务目录与实现/设计说明；不是角色/工具/数据库/审批授权，不是 T1 验收。
- 依据：创始人 T1 指令 §二.2/§二.3/§五；T1 源码提交 `335098ced6a9e3037b8184865ef0aef6e06b69bc`。
- 相关：[组织章程](./AIC001_TECH_CENTER_T1_ORGANIZATION_CHARTER_20270102.md)、[服务矩阵与 RACI](./AIC001_TECH_CENTER_T1_SERVICE_MATRIX_AND_RACI_20270102.md)、[工具权限与隔离设计](./AIC001_TECH_CENTER_T1_TOOL_PERMISSION_AND_ISOLATION_DESIGN_20270102.md)。

## 一、当前可用服务（仅 T1 设计类）

| 服务 ID | 服务 | 责任主体 | 执行专业角色 | 输出类型 | T1 交付物 | 明确不做 |
|---|---|---|---|---|---|---|
| `TC-SVC-01` | 技术方案设计 | 技术中心主管 | `specialist-technology-planning` | `technical_plan` | 技术目标/约束、方案组件、数据与工具准备、实施步骤、验证准备、风险/假设/限制/人工审批项 | 不写/不运行代码，不调用工具/子进程/数据库/外部系统，不部署、不采购，不代替独立技术 QA 或安全审计 |
| `TC-SVC-02` | 自动化流程设计 | 技术中心主管 | `specialist-automation-engineering` | `automation_design` | 触发器、有序步骤、输入/输出、审批关口、幂等、重试/超时/错误处理、护栏、假设/限制/下一步 | 不配置 n8n，不调用 API/业务系统，不发送消息，不写入业务系统，不部署或声称已上线 |

### 1.1 服务输入要求

- 技术方案设计：任务目标/背景、已知约束和范围/非范围、现有系统/数据/工具环境、期望交付与验收关注点、敏感性/合规/人工审批要求。
- 自动化设计：流程目标与触发条件、参与角色与审批关口、输入/输出和依赖系统（无需提供凭证）、失败/重试/幂等要求、范围/非范围。

### 1.2 当前不可用服务（规划，不是承诺）

| 服务 ID | 服务 | 目标阶段 | 阻塞审批/前提 |
|---|---|---|---|
| `TC-SVC-03` | 软件实现与维护 | T2 | `TC-APR-01`、`TC-APR-03`、`TC-APR-04`、`TC-APR-05` |
| `TC-SVC-04` | 独立技术测试与质量验证 | T2 | 同上；独立技术 QA 角色未创建 |
| `TC-SVC-05` | 平台运行与运维 | T3 | `TC-APR-06`、`TC-APR-07` |
| `TC-SVC-06` | 技术集成与自动化实施 | T3 | `TC-APR-06`、`TC-APR-07` |
| `TC-SVC-07` | 技术安全评估 | T3 | `TC-APR-06`、`TC-APR-07` |

上述服务不进入 AI 总经理的可用服务提示，也不能被 `technology_service_id` 选择。

## 二、技术需求流程（T1 设计目标与现有实现映射）

目标流程：**需求接收 → 需求分析 → 技术方案 → 自动化设计（如适用）→ 任务分配 → 质量检查/审批边界 → 结果反馈**。

| 阶段 | T1 可用性 | 复用现有结构 | 当前实现/缺口 |
|---|---|---|---|
| 需求接收 `RECEIVED` | T1 已运行 | `POST /tasks` 创建 `Task(pending)`；初始 TaskLog | 无独立技术需求表单；T1 通过任务标题/描述/`input_data` 要求提交范围、约束和验收输入 |
| 需求分析 `ANALYZED` | T1 已运行 | AI 总经理 `/manager/tasks/{id}/plan`；根任务 `analyzing`，生成子任务并写 TaskLog | T1 已在规划提示注入技术中心服务目录；真实模型遵循性未验证（未调用真实模型） |
| 技术方案 `TECHNICAL_SOLUTION` | T1 已运行 | 子任务分配给技术中心主管；任务所有者经现有 `/specialists/tasks/{id}/run` 触发 `specialist-technology-planning`，写 Output/TaskLog | 由任务所有者触发，不是技术中心自主执行；真实模型不在 T1 使用范围 |
| 自动化设计 `AUTOMATION_DESIGN` | T1 已运行 | 作为独立技术中心子任务分配给主管（服务 `TC-SVC-02`），触发 `specialist-automation-engineering` | 尚无自动编排循环；若需与方案同时进行，须由规划产生独立子任务/后续任务 |
| 任务分配 `ASSIGNED` | T1 部分 | AI 总经理规划将部门任务分配给技术中心主管；`technology_service` 绑定专业执行角色；执行入口校验角色匹配 | 主管没有自主分派/触发 API；该能力属于 T2 专项，不在 T1 伪装为已具备 |
| 质量检查 `QUALITY_REVIEW` | T1 已运行 | AI 总经理 `/manager/tasks/{id}/summarize`；质量审核 `/quality/tasks/{id}/review`；pass → `awaiting_approval` | 通用质量审核不等于技术 QA、代码测试或安全审计 |
| 人工审批边界 `AWAITING_HUMAN_APPROVAL` | T1 仅设计 | 现有 `TaskStatus.awaiting_approval` 与 `Approval` 模型 | 无通用审批 API；T1 不创建 Approval 行；T2 方案见 [人工审批机制设计](./AIC001_TECH_CENTER_T1_T2_HUMAN_APPROVAL_DESIGN_20270102.md) |
| 结果反馈 `FEEDBACK` | T1 部分 | Task.result_summary、Output、TaskLog、manager summary 可读 | 无独立通知/回执/正式签收；依靠任务所有者/创始人读取并人工反馈；后续由 T2/T3 另行设计 |

### 2.1 T1 实际新增的 intake/分配能力

1. **服务目录进入 AI 总经理规划上下文**：当 `technology_automation` 可用时，`_plan_request()` 注入 `technology_center_services_json` 与边界规则；只列 `available_services`（当前两项），不列规划中服务。
2. **结构化服务绑定**：`ManagerSubtask` 新增可选 `technology_service_id`。AI 总经理规划技术中心子任务时必须填写，且仅能选择当前可用服务；其他部门子任务不得填写。缺失/不可用/未知服务均返回 `manager_output_invalid`，不创建子任务。
3. **任务侧持久绑定**：子任务 `input_data.technology_service` 保存 `service_id`、名称、责任主管、执行专业角色、输出类型、状态和策略版本；`manager.subtask_assigned` TaskLog 的 details 记录 `technology_service_id`。
4. **执行角色约束**：当任务带有 `input_data.technology_service` 时，`/specialists/tasks/{id}/run` 只允许服务绑定执行角色运行；选择另一技术中心专业角色返回 409 `specialist_service_assignment_mismatch`，且不触发模型调用。
5. **兼容性**：直接通过 Task API 创建并手工分配的旧式技术中心任务不含服务绑定，仍遵循既有专业执行守卫；T1 规范要求技术需求经 AI 总经理 intake 使用服务绑定，未绑定直达路径的强制收敛留待 T2 专项。

> 该绑定是对现有 `ManagerSubtask` 的增量字段，不新增 API 路径、数据库表、数据库迁移、TaskStatus、ApprovalStatus 或新角色。接口响应会多一个 `technology_service_id` 字段，已在本轮既有经理测试回归中验证兼容。

## 三、Task / TaskLog / Workflow / Output / Approval 复用方案

| 现有结构 | 当前可用字段/行为 | T1 使用 | T2 待定/边界 |
|---|---|---|---|
| `Task` / `tasks` | 父子任务、状态、部门/负责人、`input_data`/`output_data`/`extra_data`、模型调用次数、预算等 | 根任务接收技术需求；子任务分配给技术中心主管；服务绑定写入 `input_data`；沿用 `awaiting_approval` 边界 | 不新增 TaskStatus；T2 若需内部自主分派/审批执行联动，需专项设计与代码变更 |
| `TaskLog` / `task_logs` | event_type、状态前后、details、agent、task | 现有 manager plan、subtask assign、specialist run、summary、quality 日志；T1 在 assign details 记录服务 ID | 审批事件和反馈事件在 T2 设计中规划；T1 不新增审批 TaskLog 实现 |
| `Workflow` / `workflows` | workflow code/definition/version/status/timeouts/retries；Task.workflow_id | 复用现有任务/流程关联能力，不创建技术中心新 Workflow 记录；T1 技术需求流程是治理流程，不等同于 n8n Workflow | 如 T2 要以 Workflow 表定义技术服务中心 SLA/审批流程，需提交设计与影响评估 |
| `Output` / `outputs` | task/agent、version、content/file、checksum、size、type、extra_data、approval_id（可空） | 技术方案/自动化设计继续通过现有 `Output` 持久化，带 SHA256/版本/类型 | 审批行与 Output 的正式关联、批准后版本状态在 T2 审批设计中确定；T1 不新增 Output 字段 |
| `Approval` / `approvals` | task、operation_type、summary、payload、status（pending/approved/rejected/cancelled/expired）、申请人/审批人、requested/decided/expires | T1 仅引用其存在与质量审核边界；**未创建任何 Approval 行** | 作为 T2 最小人工审批设计的优先复用对象；如仅复用现有字段，可免除新表；新 API 仍需专项批准 |
| `MediaVersion`/`MediaApproval` | V3 媒体版本专用审批 | T1 不用于技术中心审批 | 不与通用 `Approval` 混用；不扩展其语义 |
| `AgentTool`/`ToolExecution` | 工具授权、任务绑定、审计、拒绝记录 | 只读边界与设计；保持默认禁用、无默认授权 | T2 如启用工具，使用已批准的工具工作区、显式授权、路径/分支/调用上限和审计 |

## 四、T1 代码组织与最小变更边界

- 新增：`backend/src/ai_company/services/technology_center.py`（组织/职责/服务目录/矩阵/RACI/流程/边界的机器可读策略，含导入时一致性校验）。
- 修改：`backend/src/ai_company/services/manager.py`（规划上下文、服务字段校验、子任务绑定、TaskLog details）。
- 修改：`backend/src/ai_company/schemas/manager.py`（`ManagerSubtask.technology_service_id` 可选字段，服务目录格式约束）。
- 修改：`backend/src/ai_company/services/professional.py`（服务绑定执行角色校验与 409 错误）。
- 新增：`backend/tests/test_technology_center_policy.py`、`backend/tests/test_technology_center_api.py`。
- **未**修改数据库模型/迁移、路由数量、认证、权限、工具网关、工作区、n8n、部署、密钥或付费服务。

## 五、限制与未实现事项

- T1 没有技术中心的自主任务分派/自动编排循环；执行由任务所有者通过既有入口触发。
- 通过 Task API 的直接手工技术任务路径没有服务绑定，不能声称所有技术任务均已强制进入 T1 服务流程；T1 将规范需求改为经理 intake，T2 再申请收敛与自动化。
- 审批仅为设计；现状中质量 pass 后只有 Task 状态 `awaiting_approval`，不会自动生成 Approval 行，也不会执行受保护操作。
- 真实模型、真实工具、真实代码执行、真实 QA、部署、数据库/权限/密钥操作均未在 T1 授权范围。T1 代码变更只通过 FakeProvider 与隔离数据库验证。
