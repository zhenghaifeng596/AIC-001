# AIC-001｜八部门完整责任映射方案（待创始人确认）

- 方案 ID：`AIC001-S5-EIGHT-DEPARTMENT-MAPPING-PROPOSAL-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 性质：**S5-W4 责任映射建议方案；待创始人确认，不是已确认映射，不是角色/权限批准，不改变任何状态**。
- 目标依据：D-S5-02（部分确认、五部门待方案）、D-S5-03（八业务部门完整运行链路、真实任务）。
- 依据：[五部门能力评估](./AIC001_S5_FIVE_DEPARTMENT_CAPABILITY_ASSESSMENT_20270102.md)、[S5 创始人决策记录](./AIC001_S5_FOUNDER_DECISION_AND_STATUS_RECORD_20270102.md)、[R4 WBS](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_FINAL_UNIFIED_WBS.json)、[验收标准 §6/§6.1](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_ACCEPTANCE_CRITERIA.md)。

> **未确认状态：** `strategy`、`market_research`、`content_marketing` 的**责任主体身份**已获创始人确认（不代表权限/执行能力扩大）；其余五部门责任主体、全部专业执行者、任何新增角色与权限调整均待确认/批准。不得将本方案建议写成正式已确认映射。

## 一、推荐映射总表（供创始人确认或修改）

推荐管理原则：优先复用现有角色，由 **AI 总经理** 作为五个未覆盖部门的**临时管理责任主体**（仅负责接收、协调、分配、汇总；不据此主张具备领域专业执行能力）；六个缺少专业执行者的部门各新增 1 名领域专业执行智能体。**本方案不新增部门主管。**

| 部门代码 / 名称 | 责任主体（状态） | 专业执行者（状态） | 任务规划与分配方式 |
|---|---|---|---|
| `strategy` 战略与管理部 | AI 总经理 `ai-general-manager`（**已确认身份**；executive） | **新增** `specialist-strategy` 战略规划智能体（待批准） | AI 总经理规划后将子任务分配给 AI 总经理（需路由/权限专项批准）；由战略规划智能体执行 |
| `market_research` 市场研究部 | 市场研究部主管 `head-market-research`（**已确认身份**） | 现有 `specialist-market-research` 市场调研智能体 | 现有：经理规划分配给部门主管，专业智能体执行（不变） |
| `content_marketing` 内容营销部 | 内容营销部主管 `head-content-marketing`（**已确认身份**） | 现有 `specialist-content-planning`、`specialist-copywriting`、`specialist-image-video`（按任务类型选择） | 现有：经理规划分配给部门主管，专业智能体执行（不变） |
| `sales_customer_service` 销售与客服部 | AI 总经理（**建议临时管理，待确认**） | **新增** `specialist-sales-customer-service`（待批准） | 经理规划分配给 AI 总经理（需专项批准）；由销售与客服智能体执行 |
| `product_rd` 产品研发部 | AI 总经理（**建议临时管理，待确认**） | **新增** `specialist-product-planning`（待批准） | 同上；由产品规划智能体执行 |
| `operations` 运营管理部 | AI 总经理（**建议临时管理，待确认**） | **新增** `specialist-operations-management`（待批准） | 同上；由运营管理智能体执行 |
| `finance` 财务分析部 | AI 总经理（**建议临时管理，待确认**） | **新增** `specialist-finance-analysis`（待批准） | 同上；由财务分析智能体执行 |
| `hr_admin` 行政人事部 | AI 总经理（**建议临时管理，待确认**） | **新增** `specialist-hr-admin`（待批准） | 同上；由行政人事智能体执行 |

补充：

- 现有 `technology_automation` 支撑中心的主管与两个专业角色继续保留；不纳入 S5 八业务部门映射，但不破坏其既有能力。支撑中心 `security_quality` 的质量审核角色继续只做质量审核。
- 现有 `head-technology-automation` 不自动成为 `product_rd` 责任主体；如创始人偏好该备选，须在本次决定中明确确认跨中心责任（见第四节备选）。
- 现有角色不可作为六部门的完整专业执行者；理由见能力评估，不用文案/技术方案/自动化设计冒充专业执行。

## 二、逐部门职责边界、缺口与影响

| 部门 | 职责边界（建议） | 现有能力缺口 | 需新增角色 / 权限变更 | 预算、架构与测试影响 |
|---|---|---|---|---|
| `strategy` | AI 总经理负责管理/协调/接收/汇总；仅由专业智能体产出战略分析草稿；不自动执行战略决策、对外承诺或付款 | 无战略专业执行者；AI 总经理的经理 plan/summary 不是战略专业交付 | 新增 `specialist-strategy`；经理/专业执行守卫需允许已确认责任主体 AI 总经理（专项批准） | 新增模型调用（仅执行时）；新增 1 个输出 schema；路由/权限代码变更；测试需覆盖 AI 总经理作为 assigned agent 的路径；既有计数测试更新 |
| `market_research` | 现有主管与市场调研智能体职责不变；不扩展其他部门 | 无（现有匹配） | 无新增角色；无权限变更 | 不新增预算/服务；仅在共享代码/角色清单变化后做回归测试 |
| `content_marketing` | 现有主管与三个专业角色职责不变；按任务选择专业执行者；不自动发布 | 无（现有匹配） | 无新增角色；无权限变更 | 不新增预算/服务；现有 S3 WF01-WF04 不重开；相关回归按影响范围执行 |
| `sales_customer_service` | AI 总经理仅管理；专业智能体产出销售/客服流程与话术草稿；不接触客户、不承诺价格、不处理个人数据、不写 CRM | 无销售/客服专业执行者；文案角色只能部分产出文案 | 新增 `specialist-sales-customer-service`；AI 总经理管理路由的权限调整 | 新增 1 个 schema/模型调用；路由/权限代码变更；新增成功/失败/越权测试；既有计数测试更新 |
| `product_rd` | AI 总经理仅管理；专业智能体产出产品需求/验收标准草稿；不实际研发、部署或采购 | 无产品需求/路线图专业执行；技术方案/自动化属于支撑中心且不等同产品研发 | 新增 `specialist-product-planning`；AI 总经理管理路由的权限调整（若采用备选，则对应责任主体权限调整） | 同上；备选需明确跨中心责任；测试覆盖产品需求 schema 与越权拒绝 |
| `operations` | AI 总经理仅管理；专业智能体产出运营 SOP/监控计划草稿；不实际运行流程或修改外部系统 | 无运营管理专业执行；自动化工程仅设计自动化流程，不等同运营 | 新增 `specialist-operations-management`；AI 总经理管理路由的权限调整 | 同上；新增运营计划 schema、失败与权限测试 |
| `finance` | AI 总经理仅管理；专业智能体产出财务分析草稿；不编造实际财务数据、不执行支付/记账/合同、不提供最终财务法律意见 | 无财务分析专业执行；AI 总经理的模型预算记录不等同财务分析 | 新增 `specialist-finance-analysis`；AI 总经理管理路由的权限调整 | 同上；新增财务 schema 与人工审批边界测试 |
| `hr_admin` | AI 总经理仅管理；专业智能体产出岗位/流程/政策草稿；不处理个人数据、不作法律结论、不执行招聘/解雇 | 无 HR/行政专业执行 | 新增 `specialist-hr-admin`；AI 总经理管理路由的权限调整 | 同上；新增 HR/行政 schema、隐私边界与权限测试 |

## 三、数量与状态影响（推荐方案）

| 项目 | 当前 | 推荐方案实施后（估算） |
|---|---|---|
| 部门数 | 11（8 业务 + 3 支撑中心） | 11（不变） |
| 智能体总数 | 11 | **17**（新增 6 名 specialist；无新增 head） |
| 角色类型构成 | 1 executive + 3 department_head + 6 specialist + 1 reviewer | 1 executive + 3 department_head + **12 specialist** + 1 reviewer |
| 专业角色定义 | 7 | **13**（新增 6 个） |
| 业务部门可规划路由 | 2/8（仅 market_research、content_marketing；另 technology_automation 支撑中心） | **8/8**（另保留 technology_automation 支撑中心） |
| 业务部门有合格专业执行者 | 2/8 | **8/8** |
| 任务执行部门代码集合 `TASK_EXECUTOR_DEPARTMENT_CODES` | 3（market_research、content_marketing、technology_automation） | **9**（8 业务 + technology_automation） |
| 责任主体映射状态 | 3 个已确认身份、5 个未覆盖 | 3 个已确认、5 个**建议 AI 总经理临时管理（待确认）**；专业执行者 6 个新增待批准 |

说明：`TASK_EXECUTOR_DEPARTMENT_CODES` 由 `SPECIALIST_DEFINITIONS` 自动推导；新增六个 specialist 会使其包含六个新增部门。经理规划仍需要新增的责任主体路由逻辑才能覆盖全部八部门（见运行时方案与权限专项申请）。

## 四、备选方案（若创始人不同意推荐管理复用）

| 备选 | 内容 | 新增角色数 | 影响 / 所需批准 |
|---|---|---|---|
| A｜新增 5 名部门主管 | 五个未覆盖部门各新增 1 名 `department_head`；仍新增 6 名专业执行者（含 strategy） | **11**（5 head + 6 specialist） | 管理边界更清晰，但角色数增加；新增角色需专项批准；`strategy` 的 AI 总经理责任主体仍需路由/权限调整；测试/种子计数进一步变化（22 agents、8 heads） |
| B｜product_rd 管理交给 `head-technology-automation` | AI 总经理管理四个部门，技术部主管跨中心负责 `product_rd`；仍新增 6 名 specialist | 6（无新增 head） | 必须由创始人明确确认跨中心管理责任；WBS 明确支撑中心主管不自动等同产品研发；权限映射范围相应变化 |
| C｜仅新增 5 名 specialist、strategy 不新增专业执行者 | 不给 strategy 增专业执行者 | 5 | **不满足 D-S5-03 的八部门均执行真实任务**；仅在工作流中不要求 strategy 专业交付时才可考虑，不建议 |

**Harness 推荐：** 推荐方案（AI 总经理作为五部门临时管理主体 + 6 名新增专业执行者，不新增 head）。原因：满足“优先复用现有角色”，将新增角色限定在确实缺失的专业执行能力，且不把管理责任混同于专业执行。风险是 AI 总经理管理跨度变为 6/8 业务部门；若创始人认为不可接受，可选择备选 A（新增 5 名主管）或 B（product_rd 交给技术部主管，需明确跨中心责任）。

## 五、必须由创始人确认/批准的事项

1. **五部门管理责任：** 是否接受 AI 总经理作为五部门的临时管理责任主体（仅管理，不代表专业执行）；或选择备选 A/B。
2. **六名新增专业执行者：** [新增专业角色专项申请](./AIC001_S5_SPECIAL_APPROVAL_REQUEST_NEW_SPECIALIST_ROLES_20270102.md)；
3. **责任主体路由与分配权限窄化调整：** [专项申请](./AIC001_S5_SPECIAL_APPROVAL_REQUEST_RESPONSIBILITY_ROUTING_20270102.md)；
4. **完整八部门映射：** 确认本方案后形成正式映射记录；在此之前不得按建议映射实施角色/路由。

**本方案未实施、未改变任何权限或角色；S5 仍未验收。**
