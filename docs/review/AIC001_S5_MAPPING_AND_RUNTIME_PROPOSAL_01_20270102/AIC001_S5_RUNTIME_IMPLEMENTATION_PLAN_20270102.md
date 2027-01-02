# AIC-001｜八部门运行时实现方案（待创始人确认映射并批准专项事项）

- 方案 ID：`AIC001-S5-RUNTIME-IMPLEMENTATION-PLAN-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 性质：**实施设计；不是已实施记录，不是 S5 验收记录**。
- 目标：在**不破坏现有任务链、权限隔离和人工审批边界**的前提下，达到 D-S5-03：八个业务部门均能被 AI 总经理识别、规划、分配并执行真实业务任务，完整经过责任主体接收、专业智能体执行、结果/状态/TaskLog 持久化、汇总与质量审核，停在等待人工审批。
- 依据：[创始人决策记录](./AIC001_S5_FOUNDER_DECISION_AND_STATUS_RECORD_20270102.md)、[八部门映射方案](./AIC001_S5_EIGHT_DEPARTMENT_MAPPING_PROPOSAL_20270102.md)、[五部门能力评估](./AIC001_S5_FIVE_DEPARTMENT_CAPABILITY_ASSESSMENT_20270102.md)、[新增专业角色专项申请](./AIC001_S5_SPECIAL_APPROVAL_REQUEST_NEW_SPECIALIST_ROLES_20270102.md)、[责任主体路由与权限专项申请](./AIC001_S5_SPECIAL_APPROVAL_REQUEST_RESPONSIBILITY_ROUTING_20270102.md)。

> **当前未实施。** 方案中的新增角色、路由/权限调整均须创始人确认映射并批准相应专项申请后执行；本文件不构成任何角色、角色权限、数据库权限或生产变更的授权。

## 一、当前运行时与 D-S5-03 目标差距（只读核查）

| 环节 | 当前代码事实 | 与目标差距 / 需要变化 |
|---|---|---|
| AI 总经理识别与规划 | `manager._available_departments` 只接受“本部门存在 `department_head` 且部门代码在 `TASK_EXECUTOR_DEPARTMENT_CODES`”的部门 | 当前八业务部门仅 `market_research`、`content_marketing` 可规划；需引入创始人确认的 8 部门责任映射并保留现有 `technology_automation` 支撑中心能力 |
| 责任主体接收 | 规划子任务 `assigned_agent_id` 固定为部门主管；专业执行前守卫要求任务负责人属于任务部门且类型为 `department_head/specialist/reviewer` | `strategy` 已确认责任主体 AI 总经理是 executive，当前无法接收；五部门拟由 AI 总经理临时管理，也需被映射守卫接受；需窄化权限/路由调整 |
| 专业智能体执行 | `professional.run_task` 要求专业智能体属于任务部门，负责人有效且属于任务部门；执行后 `assigned_agent_id` 更新为专业智能体；已有成功/失败/权限测试基线 | `strategy` 及五部门当前无专业执行者；需新增 6 名专业执行智能体及其严格输出 schema；执行守卫只需接受**创始人确认的责任主体映射**，其他越权规则保持 |
| 专业选择与链路编排 | 经理规划只到部门/主管；专业执行由调用方指定 `specialist_slug`；S3 的 WF01-WF04 为文案任务专用 | 需在 S5 运行链路编排器中按部门映射到批准的专业执行者；不修改/重开 S3 已验收 WF10/WF01-WF04 |
| 结果持久化与审计 | Task 状态、Output、TaskLog、ModelUsage、预算预留均已存在并有测试基线 | 新增部门/角色需沿用并验证；不新增表结构 |
| 汇总与质量审核 | 经理汇总要求子任务完成；质量审核 `pass` 将根任务置为 `awaiting_approval`，不自动批准/发布；失败路径已有测试基线 | 保持现状；新增部门链路逐项验证；不更改审批边界 |
| 人工审批 | 没有通用任务人工审批 API；`Approval` 表/状态存在；质量 pass 仅到 `awaiting_approval` | S5 可验证“等待人工审批”边界；**实际人工审批操作接口不在当前代码中**。若要求 S5 内提供审批操作 API/UI，需另定范围（可能与 S6 重叠），不得默认为已完成 |
| 权限/审计边界 | 任务所有者/特权用户、专业执行、跨部门守卫已有测试 | 新增映射权限必须严格限定，保留默认拒绝与越权测试；不改变用户角色/数据库授权 |
| 测试/基线 | 组织基线 4/4、任务链与权限基线 7/7 已通过（FakeProvider、隔离库） | 角色/路由/映射变化后需按影响更新并重跑对应基线；已验收 S3/S4/WF10 不重开 |

关键源码：`backend/src/ai_company/services/manager.py`（`_available_departments`、子任务分配）、`professional.py`（`run_task` 守卫）、`specialist_catalog.py`（`SPECIALIST_DEFINITIONS`、`TASK_EXECUTOR_DEPARTMENT_CODES` 自动推导）、`organization.py`（种子）、`schemas/specialists.py`（严格输出）、`config.py`（预算/子任务上限）、`db/models.py`（Task/Output/Approval 等）。

## 二、目标运行时设计

### 2.1 责任主体映射层（不新增数据库表）

- 由创始人确认后，以**代码内不可变映射/受控配置文件**记录 8 个业务部门的责任主体 slug（`strategy→ai-general-manager`、`market_research→head-market-research`、`content_marketing→head-content-marketing`，五部门推荐→`ai-general-manager`；最终以创始人确认为准）。映射必须与正式确认记录逐行一致并有测试/哈希校验。
- 经理规划改为从该映射读取可用业务部门及责任主体；保留现有 `technology_automation` 支撑中心的可用性。不得接受映射外部门或非映射智能体。
- 映射只表示管理责任/任务接收，不自动赋予专业执行、审批、发布、付款、雇佣或外部系统权限。
- 不修改数据库结构；不新增数据库角色或 GRANT；不改变用户角色。

### 2.2 专业执行角色（6 名新增，待专项批准）

- 新增 `specialist-strategy`、`specialist-sales-customer-service`、`specialist-product-planning`、`specialist-operations-management`、`specialist-finance-analysis`、`specialist-hr-admin`。
- 每名角色都：属于对应业务部门、`agent_type=specialist`、使用现有 DeepSeek 配置/模型，输出严格 JSON 结构（基于现有 `SpecialistResultStrict` 体系），**无外部工具、无写入业务系统、无付款/发布/招聘/法律决定权限**；只产出待审阅草稿并明确假设/限制/人工审批项。
- 新增 `SPECIALIST_DEFINITIONS` 后，`TASK_EXECUTOR_DEPARTMENT_CODES` 自动覆盖 six 新增部门；八部门各至少 1 名专业执行者。
- 组织种子自动创建新增专业智能体；推荐方案不新增部门主管；部门数量保持 11。推荐方案实施后智能体总数 17（1 executive + 3 department_head + 12 specialist + 1 reviewer），专业定义 13 个。具体 schema/名称/边界见专项申请。

### 2.3 细化的任务分配与专业执行守卫（专项批准后）

1. **经理规划：** 可用部门集合 = 创始人确认的 8 个业务部门映射 + 现有 `technology_automation` 支撑中心。规划结果校验子任务部门必须在集合内；子任务 `assigned_agent_id` = 该部门映射责任主体 slug 对应智能体。
2. **责任主体接收：** 任务分配后记录 `manager.subtask_assigned` 及责任主体；映射为 AI 总经理的部门，其子任务可分配给 AI 总经理（executive）——**仅限创始人确认的映射部门**。
3. **专业执行守卫（窄化调整）：** 保留现有守卫逻辑（任务状态、任务部门、专业智能体部门一致、活跃、负责人有效等）。仅当任务 `department_id` 对应创始人确认的八部门映射，且当前负责人是该部门映射责任主体时，允许其通过“负责人属于任务部门且类型允许”的检查；**其他 executive、其他部门负责人或任意未映射智能体一律拒绝**。专业智能体执行后 `assigned_agent_id` 仍按现有行为更新为专业智能体。
4. **撤销/停用/未映射：** 不活跃映射智能体、缺失映射、未确认部门继续默认拒绝；不做通配式放开。
5. **专项申请：** 该应用层权限/路由规则变更单独提交，不属于数据库权限变更；但在获批前不得实施。

### 2.4 八部门链路编排与专业执行者选择

- 采用 **S5 链路验证/编排器（独立脚本）** 调用现有 API：创建任务 → 经理规划 → 校验责任主体分配 → 按部门映射选择已批准专业执行者 → 专业智能体执行 → 校验任务状态/Output/TaskLog/用量 → 汇总 → 质量审核 → 验证 `awaiting_approval`。不新增外部服务、不新增付费服务、不重开 S3 已验收工作流。
- 每个部门至少一个真实业务任务；推荐一部门一任务（共 8 个根任务），避免修改 `manager_max_subtasks` 默认值 6；如需单个任务拆至 8 部门，另行评估将上限提高至 8（配置影响、非数据库结构变更）。
- 专业执行者选择：market_research→`specialist-market-research`；content_marketing 保留现有三名专业角色，按 S5 任务类型选择（证据可使用其中一名/多任务）；strategy→`specialist-strategy`；其余五部门→各自新增专业智能体。选择映射须在证据中记录。
- 质量审核保持 `security_quality` 的 `specialist-quality-review`；不由 AI 总经理或部门主管替代。

### 2.5 人工审批与失败边界

- **成功：** 质量审核 `pass` → 根任务 `awaiting_approval`；不自动批准/发布；人工审批操作不属于当前已实现 API（如需实际审批动作，另行提出范围）。
- **失败：** 经理输出无效/部门无效（409/502 等既有行为）、专业智能体不存在/非执行角色（409）、跨部门/非所有者（403/409）、模型/provider 失败、输出 schema 校验失败、质量 `needs_revision` 等均不得伪造完成；错误/TaskLog 保留。D-S5-03 的失败路径证据将覆盖代表性失败与全部新增角色的 schema/权限边界。
- **Persistence：** 沿用 Task、Output、TaskLog、ModelUsage、预算预留；新增部门逐项核对任务状态、Output、日志、用量可回读；不新增数据库结构。
- **不自动重试/幂等：** 沿用既有行为，不擅自增加自动重试或幂等改造；它们属于 S3-W2/后续增强（本次未纳入 S5）。

## 三、实施阶段（获得批准后执行）

1. **阶段 0｜确认与审批：** 创始人确认五部门管理责任与完整 8 行映射；批准 6 名新增专业角色；批准责任主体路由/分配权限窄化调整；确认真实模型测试预算/边界。未批准前不实施相关事项。
2. **阶段 1｜角色与 schema：** 新增 6 个专业结果 schema、目录定义、指导语与种子；实施推荐的无新增 head 方案；更新组织概览。
3. **阶段 2｜映射与权限/路由：** 实现 8 部门责任映射、经理规划可用部门/分配、专业执行守卫窄化调整；更新组织种子摘要输出（现有 `available_department_codes` 的语义需反映新增可规划部门，避免输出仍只显示 3 个）。
4. **阶段 3｜编排器与确定性测试：** 实现 S5 链路编排器；使用 FakeProvider/隔离库完成新角色、映射完整性、八部门成功/失败、权限/越权、输出持久化、质量审核/人工审批边界测试；更新受影响的既有测试。
5. **阶段 4｜受控真实任务：** 在隔离临时环境使用现有 DeepSeek 配置，执行八个部门各一的真实业务任务；记录成功/失败路径、Task/TaskLog/Output、用量与预算、脱敏证据与临时环境清理。不触碰生产/既有服务；不读取/输出/轮换密钥。
6. **阶段 5｜正式测试集与验收申请：** 生成 S5 完整测试集/测试报告/脱敏机器证据，更新需求追踪矩阵、WBS 状态与正式验收申请；提交 ChatGPT 独立审查并由创始人最终验收。**在独立审查和创始人验收前不宣称 S5 通过。**

## 四、受影响的既有测试与回归范围（只读识别）

按创始人“只有相关变化才重跑”的要求，本轮未重跑；以下为实施后必须更新/重跑的范围：

| 现有测试 | 当前假设 | 推荐方案实施后的变化 |
|---|---|---|
| `backend/tests/test_manager_api.py::test_organization_seed_is_idempotent` | `total_agents == 11`、`created_agents == 11`、`len(specialist_slugs) == 7` | 推荐方案：17 个智能体、13 个专业定义；部门数仍 11；需更新断言并新增映射/角色断言 |
| `backend/tests/test_specialists_api.py::test_specialist_catalog_seed_has_professional_roles` | 目录 `len(items) == 7` 及既有 kind 集合 | 目录增至 13；kind 集合扩展；需更新 |
| `backend/tests/test_manager_api.py::test_invalid_plan_fails_without_children_and_retry_counts_toward_quota` | 将 `finance` 作为不可用部门 | `finance` 将成为可用业务部门；须改用非执行部门（如 `data_knowledge`）验证非法部门行为 |
| `backend/tests/test_s5_organization_baseline.py`（既有基线测试） | 断言 11 个智能体、3 head、6 specialist、7 专业定义等 | 推荐方案需更新数量与新增角色断言；因角色/映射变化需重跑 |
| `backend/tests/test_manager_api.py::test_plan_success_persists_subtasks_and_audit_usage` | 子任务分配对象类型均为 department_head | 既有 payload（market/content）仍为 head；新增 S5 测试需覆盖 AI 总经理作为映射责任主体的分配，不能扩展旧断言为所有部门均为 head |
| 任务链/权限基线 7 条（第 22 轮） | market_research/content_marketing 链路、权限守卫 | 角色/映射/路由变化后按影响重跑；现有市场/内容链路不得破坏 |
| S4 知识引用/专业执行相关测试 | 既有 manager/specialist 行为 | 共享 `manager.py`/`professional.py` 变更会影响这些测试路径，需做针对性回归；不重开 S3/S4 验收阶段，不重跑 WF10/S3 阶段全套 |

**实施后新增测试（必须）：** 8 部门责任映射 8/8 与专业执行者存在/归属校验；经理规划覆盖 8 个业务部门（含 AI 总经理映射路径）；每部门成功链路；每个新角色 schema 成功/无效输出失败；跨部门/未映射/任意 executive/未认证/非所有者拒绝；质量 pass `awaiting_approval` 不自动批准；质量失败/Provider 失败/输出无效不伪成功；TaskLog/Output/用量持久化；预算上限与清理；保留 `technology_automation` 支撑中心能力。

## 五、真实任务计划与预算（待执行）

### 5.1 八个部门的真实任务输入（候选业务 brief，非假成功）

| 部门 | 候选真实业务任务（输入为合成业务场景，不含真实客户/个人数据） | 专业执行者（建议） |
|---|---|---|
| `strategy` | 为 AIC-001 下一季度 AI 产品组合制定战略备选与推荐 | 新增 `specialist-strategy` |
| `market_research` | 为中小企业 AI 办公助手完成市场调研与验证路径 | 现有 `specialist-market-research` |
| `content_marketing` | 为官网撰写公司简介文案（或按内容策划任务选择既有角色） | 现有专业角色 |
| `sales_customer_service` | 为中小企业客户制定销售外呼与客服升级流程草案 | 新增 `specialist-sales-customer-service` |
| `product_rd` | 为知识库引用功能编写产品需求与验收标准 | 新增 `specialist-product-planning` |
| `operations` | 设计 AI 任务运营周报与异常升级 SOP 草案 | 新增 `specialist-operations-management` |
| `finance` | 基于给定预算输入做月度 AI 推理成本与情景分析 | 新增 `specialist-finance-analysis` |
| `hr_admin` | 编写 AI 智能体岗位职责与入职流程草案 | 新增 `specialist-hr-admin` |

> 真实模型输出必须是实际模型生成并持久化，不得用固定文本/模拟结果替代；每个部门的任务输入将在正式测试集中固定与脱敏。失败路径和权限测试另列。

### 5.2 预算、资源与保护

- 不新增付费服务或供应商；仅使用现有 DeepSeek 配置。新增角色无固定订阅/授权费，仅在实际执行时产生模型调用费用。
- 每个部门主链最多 4 次调用（经理 plan、专业执行、经理 summary、质量审核）= 最多 32 次主链调用；加失败/重试/权限测试留有少量余量。
- 按 S3 实测成本（1763 tokens / `$0.001199`）及保守 5,000 tokens/次估算，32 次主链调用约 `$0.11`（不含重试）；即使增加失败/重试余量也远低于 100 CNY/日政策上限。**实际 cost_usd 以模型账本记录为准。**
- 拟设置：单任务上限 `$0.10`；S5 受控测试日上限 `10.00 CNY`（低于既有 100 CNY/日）；若达到上限立即停止并报告，不绕过预算守卫，不新增付费服务。真实调用仅在隔离临时环境，不修改生产配置。
- 临时环境：临时隔离 PostgreSQL/临时 API（如需）；不启动/修改既有 8000 API、既有 n8n 或生产服务；测试后删除临时环境、凭据并记录端口释放。无密钥读取/输出/轮换。

## 六、风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| AI 总经理承担五个未覆盖部门管理责任，跨度高（推荐方案下共 6/8 业务部门） | 管理负荷/责任边界不清，可能影响任务质量 | 仅管理协调，不代表专业执行；所有专业输出由领域 specialist；设置可读审计/TaskLog；如创始人认为跨度不可接受，改用备选 A（5 个新 head）或 B（product_rd 跨中心） |
| 跨部门/executive 责任主体被错误允许分配 | 权限隔离弱化/越权 | 采用创始人确认的逐部门映射白名单；只接受对应部门映射责任主体；其余一律拒绝；新增负向权限测试；不扩大用户角色/数据库权限；专项批准 |
| 新增 6 个专业角色的输出质量/幻觉风险 | 业务交付不可靠，尤其财务/人事/客户 | 严格 JSON schema/长度/枚举；禁止外部数据编造；标注假设/限制/人工审批项；输出只作草稿；真实财务/HR/客户动作须人工批准；测试成功/失败/无效输出 |
| 真实模型成本/时延/失败 | 超预算或运行不稳定 | 预算预留/任务上限/日上限；FakeProvider 单元测试；真实调用仅隔离环境；失败不伪成功；成本/用量证据；不自动重试 |
| 共享代码改动影响既有 S2/S3/S4 链路 | 回归 | 仅窄化映射/权限；保留现有守卫；定向回归相关 manager/professional/specialist/knowledge 测试；不重开已验收阶段；发现缺陷即停并报告 |
| 现有测试/种子计数变化 | 测试失败或误报 | 实施时同步更新计数/catalog/finance 用例并重跑受影响基线（按创始人要求仅在相关变化后重跑） |
| 人工审批仅为 `awaiting_approval`，无通用审批接口 | 不能在实际 UI 中执行审批 | 明确 S5 只验证“等待人工审批”边界；如需审批 API/UI，另定范围（可能与 S6 重叠） |
| S1 历史门禁 | 官方 S5 验收前置 | 按 D-S5-01 A 记录；已核对材料未见对 S5 运行/安全/权限/数据完整性的已证实影响；实施中持续验证，若发现影响即暂停受影响部分并报告；S1 不因此成为正式验收 |
| 无真实数据库/模型访问的本轮方案与未来实现偏差 | 实施返工 | 实施前以现有源码与基线证据为准；阶段 1-4 逐步测试；不把方案当成已实施事实 |

## 七、专项审批与停止条件

- **需专项批准：** （1）6 名新增专业执行智能体；（2）责任主体路由/分配权限窄化调整（应用层权限规则）；如选择备选 A 需另批准 5 名新增 head；如选择 B 需确认跨中心责任。映射本身需创始人确认。
- **无需新增专项授权的事项（批准后自主实施）：** 6 个结果 schema/目录/种子代码、8 部门责任映射模块、S5 链路编排器、测试更新、隔离环境受控模型调用（在预算内）、脱敏证据整理；不涉及数据库结构/权限、生产部署、既有服务启停、密钥、额外付费服务。
- **停止条件：** 创始人拒绝/修改新角色或映射 → 暂停对应实施并提交修订；发现权限/数据/安全缺陷 → 停止相关链路并报告；真实调用接近预算上限 → 停止；任何需生产部署/数据库结构/权限/密钥/服务启停/额外付费的操作 → 不实施，另行申请。
- **不宣称：** 本方案不是 S5 验收；测试通过/实施完成/ChatGPT 审查均不等于创始人正式验收。

## 八、最终 S5 提交清单（实施完成后补齐）

1. 创始人确认后的八部门责任映射记录；
2. 责任主体与专业执行者对应关系；
3. 八部门逐一真实任务规划/分配/执行证据；
4. Task 状态、Output、TaskLog、结果持久化证据；
5. 质量审核、人工审批边界、失败路径证据；
6. 权限隔离与越权拒绝测试；
7. S5 完整测试集、测试报告与脱敏机器证据；
8. 预算、资源使用、风险与临时环境清理记录；
9. 更新后的需求追踪矩阵、WBS 状态与正式验收申请。

**当前状态：等待创始人确认映射及两项专项申请；S5 仍未验收。**
