# AIC-001｜五个未覆盖部门责任主体与专业执行能力评估

- 报告 ID：`AIC001-S5-FIVE-DEPARTMENT-CAPABILITY-ASSESSMENT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 范围：`sales_customer_service`、`product_rd`、`operations`、`finance`、`hr_admin`；同时评估与 S5 全八部门执行相关的 `strategy` 专业执行缺口。
- 性质：只读评估与方案依据；**不是正式映射、不是角色批准、不改变任何状态**；建议映射均为待创始人确认。
- 依据：[S5 创始人决策记录](./AIC001_S5_FOUNDER_DECISION_AND_STATUS_RECORD_20270102.md)、[R4 WBS](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_FINAL_UNIFIED_WBS.json)、[验收标准 §6](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_ACCEPTANCE_CRITERIA.md)、当前源码（只读）。
- 方法：只读核对组织种子、专业角色目录、经理规划与专业执行约束、权限守卫及既有测试；**未运行测试、未查询数据库、未调用模型**。

## 一、当前组织事实（源码只读）

- 11 个部门：八个业务部门（`strategy`、`market_research`、`content_marketing`、`sales_customer_service`、`product_rd`、`operations`、`finance`、`hr_admin`）+ 三个支撑中心（`technology_automation`、`data_knowledge`、`security_quality`）。
- 当前智能体共 11 个：1 个 executive（AI 总经理）、3 个 department_head（市场研究部、内容营销部、技术部主管）、6 个 specialist、1 个 reviewer（质量审核）。
- 当前专业执行定义共 7 个：市场调研、内容策划、文案创作、图片视频、技术方案、自动化工程、质量审核。
- 当前经理规划可路由的部门仅 `market_research`、`content_marketing`、`technology_automation`（其中后者是支撑中心，不属于八业务部门）；八业务部门中只有前两个可被规划路由。
- 当前执行守卫：经理规划要求部门存在 `agent_type=department_head` 且部门属于 `TASK_EXECUTOR_DEPARTMENT_CODES`；专业执行要求任务负责人属于任务部门，且类型为 `department_head`、`specialist` 或 `reviewer`。AI 总经理的 `agent_type=executive`，目前**不能**作为任务负责人或经理规划的部门责任人。
- 当前没有通用任务人工审批 API；质量审核 `pass` 只将任务置为 `awaiting_approval`，不自动批准或发布；`Approval` 表与审批状态模型存在，但通用人工审批接口不在当前代码中（与既有 S2 披露一致）。

来源：`backend/src/ai_company/services/organization.py`、`specialist_catalog.py`、`manager.py`（`_available_departments`）、`professional.py`（`run_task` 守卫）、`db/models.py`、`config.py`；本轮未重跑基线测试。

## 二、现有智能体能力与适用性

| 智能体 slug | 类型 / 部门 | 既有能力（源码定义） | 对五个未覆盖部门及 strategy 的评估 |
|---|---|---|---|
| `ai-general-manager` | executive / `strategy` | 任务接收、理解、拆解、分配、汇总（经理 plan/summary）；无领域专业交付物 | **管理责任可复用（需创始人确认）**；不能作为销售/客服、产品、运营、财务、人事或战略的专业执行者 |
| `head-market-research` | department_head / `market_research` | 市场研究部主管；无独立专业输出 API | 管理范围仅限市场研究；不能自动等同其他五部门负责人 |
| `head-content-marketing` | department_head / `content_marketing` | 内容营销部主管；无独立专业输出 API | 管理范围仅限内容营销；不能自动等同销售/客服、产品、运营、财务、人事负责人 |
| `head-technology-automation` | department_head / `technology_automation`（支撑中心） | 技术与自动化中心主管；无独立专业输出 API | 仅可作技术/自动化中心管理；**不自动等同 `product_rd` 责任主体**；如创始人明确确认可作为跨中心兼任候选，但不是既定事实 |
| `specialist-market-research` | specialist / `market_research` | 市场研究问题、客群假设、竞品维度、验证路径；输出 `market_research_report` | 非五部门专业域；不能替代战略、销售/客服、产品、运营、财务、人事执行 |
| `specialist-content-planning` | specialist / `content_marketing` | 内容支柱、渠道假设、主题序列与指标；输出 `content_plan` | 非五部门专业域；不能替代 |
| `specialist-copywriting` | specialist / `content_marketing` | 文案草稿与替换版本；输出 `copywriting_deliverable` | 可产出销售文案/话术草稿，但不覆盖销售流程、客户服务、CRM 或客户互动；**不足以作为销售与客服的专业执行者** |
| `specialist-image-video` | specialist / `content_marketing` | 文本形式视觉概念/提示词/分镜/脚本制作包；不生成真实媒体 | 非五部门专业域；不能替代 |
| `specialist-technology-planning` | specialist / `technology_automation` | 技术方案、数据与工具准备、实施步骤、风险；输出 `technical_plan` | 可产出技术方案，但不覆盖产品需求、产品路线图、用户验证或产品研发执行；且属于支撑中心，非 `product_rd`；**不足以作为产品研发专业执行者** |
| `specialist-automation-engineering` | specialist / `technology_automation` | 自动化流程设计、审批关口、幂等与错误处理；仅设计，不执行 | 可为运营提供自动化设计输入，但不覆盖运营管理/SOP/容量/监控执行；**不足以作为运营管理专业执行者** |
| `specialist-quality-review` | reviewer / `security_quality` | 仅质量审核，不是任务执行者 | 不能作为任何业务部门专业执行者 |

## 三、五部门逐项评估（结论：均无合格现有专业执行者）

### 3.1 `sales_customer_service` 销售与客服部

- **现有直属责任主体/专业执行者：** 无。组织种子仅有部门定义；无直属 head 或 specialist。
- **相邻但不足的复用：** `specialist-copywriting` 可写销售文案草稿；`specialist-content-planning` 可做内容策划。二者都不具备销售流程、客户服务、异议处理、升级路径、CRM/客户接触能力；不能把文案能力等同于销售与客服专业执行能力。
- **能力缺口：** 缺少销售/客服领域的结构化专业执行者；无客户数据、无外部客户/系统访问权限。
- **建议新专业角色（待批准）：** `specialist-sales-customer-service`，输出 `sales_service_playbook`：目标客群/场景假设、销售或客服流程草案、话术框架、异议与升级路径、指标、待人工审批事项。边界：不联系客户、不承诺价格/折扣、不处理个人数据、不写 CRM/外部系统；任何实际对外沟通须人工批准。
- **建议责任主体（待确认）：** AI 总经理作为临时管理责任主体（仅管理协调；不替代专业执行）；备选为新增部门主管（需另案批准）。

### 3.2 `product_rd` 产品研发部

- **现有直属责任主体/专业执行者：** 无。
- **相邻但不足的复用：** `specialist-technology-planning` 输出技术方案和风险，`specialist-automation-engineering` 设计自动化流程；它们属于 `technology_automation` 支撑中心，不自动等同产品研发；能力不覆盖产品需求、范围/验收标准、用户验证、路线图与产品决策。
- **能力缺口：** 缺少产品规划/需求工程能力；无研发实施或技术验证权限。
- **建议新专业角色（待批准）：** `specialist-product-planning`，输出 `product_requirement_brief`：问题陈述、目标用户、范围/非范围、需求清单、验收标准、依赖与风险、验证计划。边界：不实际编码/部署/采购、不编造用户数据或外部事实；真实研发投入须人工批准。
- **建议责任主体（待确认）：** AI 总经理作为临时管理责任主体；**备选：** `head-technology-automation` 跨中心兼任（须创始人明确确认其产品研发管理责任，WBS 明确不能自动等同）。

### 3.3 `operations` 运营管理部

- **现有直属责任主体/专业执行者：** 无。
- **相邻但不足的复用：** `specialist-automation-engineering` 能设计自动化流程，但不具备运营管理、SOP、容量规划、监控与异常升级能力；自动化工程是支撑手段，不等于运营管理专业执行。
- **能力缺口：** 缺少运营管理专业执行者；无真实运营执行/外部系统写入权限。
- **建议新专业角色（待批准）：** `specialist-operations-management`，输出 `operations_plan`：流程/SOP 步骤、角色分工、输入输出、容量假设、监控指标、风险与人工审批关口。边界：不实际运行流程、不修改外部系统、不批准付款/采购；任何真实运营操作须人工批准。
- **建议责任主体（待确认）：** AI 总经理作为临时管理责任主体；备选为新增部门主管。

### 3.4 `finance` 财务分析部

- **现有直属责任主体/专业执行者：** 无。
- **相邻但不足的复用：** AI 总经理的经理服务包含模型预算/用量记录与汇总，但不是财务分析、预算编制、成本/情景分析专业执行者；不能提供领域结构化财务交付物。
- **能力缺口：** 缺少财务分析专业执行者；无财务系统/支付/合同权限。
- **建议新专业角色（待批准）：** `specialist-finance-analysis`，输出 `finance_analysis`：假设、成本/收入构成、情景与敏感性、风险、待核实事项、人工审批项。边界：基于任务输入，不编造实际财务数据，不提供投资/税务/法律最终意见，不执行支付/记账/合同；任何真实财务决策须人工批准。
- **建议责任主体（待确认）：** AI 总经理作为临时管理责任主体；备选为新增部门主管。

### 3.5 `hr_admin` 行政人事部

- **现有直属责任主体/专业执行者：** 无。
- **相邻但不足的复用：** 无现有专业角色覆盖人力/行政；AI 总经理负责组织管理，但不具备 HR/行政专业交付物能力；不能以管理职责替代专业执行。
- **能力缺口：** 缺少 HR/行政专业执行者；无员工/候选人/个人数据处理权限，无雇佣/解雇/法律决定权限。
- **建议新专业角色（待批准）：** `specialist-hr-admin`，输出 `hr_admin_plan`：岗位画像草案、入职/行政流程、政策/合规待确认项、风险、人工审批清单。边界：不处理个人数据、不作法律结论、不执行招聘/解雇/薪酬决定；真实 HR/行政操作须人工批准。
- **建议责任主体（待确认）：** AI 总经理作为临时管理责任主体；备选为新增部门主管。

## 四、`strategy` 专业执行缺口（完整八部门必需）

- 创始人已确认 `strategy` 责任主体为 AI 总经理，但 AI 总经理只有经理 plan/summary 能力，不是领域专业执行者；当前没有任何 `strategy` 部门专业角色。
- **建议新专业角色（待批准）：** `specialist-strategy`，输出 `strategy_brief`：背景/假设、目标、可选路径与权衡、建议、KPI、风险与验证计划。边界：只基于任务输入与授权知识，不编造外部市场/竞争数据，不执行战略动作或对外承诺；重大决策须人工批准。
- 若不新增此角色，D-S5-03 的“八业务部门均能执行真实业务任务”在 `strategy` 部门无法成立；AI 总经理的规划/汇总不能替代专业交付。

## 五、结论与建议

1. **五部门当前均无直属责任主体、均无合格专业执行者。** 现有 7 个专业角色中，没有任何一个能完整承担销售/客服、产品研发、运营、财务、人事任一领域的专业执行；部分复用只能产生相邻内容，不能作为满足 D-S5-03 的依据。
2. **专业执行缺口共 6 个：** 五部门各 1 个 + `strategy` 1 个；建议新增 6 名专业执行智能体（均为普通 specialist，无外部工具/写入/审批权限，输出为待审阅草稿）。详见[新增专业角色专项申请](./AIC001_S5_SPECIAL_APPROVAL_REQUEST_NEW_SPECIALIST_ROLES_20270102.md)。
3. **五部门管理责任建议：** 优先复用现有角色，推荐由 AI 总经理作为五部门临时管理责任主体（**仅管理协调，不代表专业执行能力**）；如创始人认为管理跨度/领域性不可接受，备选为新增 5 名部门主管（需另案批准，角色数量将增加）。`product_rd` 若改由 `head-technology-automation` 兼任，须创始人明确确认跨中心责任；不自动生效。
4. **权限/路由缺口：** 即使新增专业角色，AI 总经理作为已确认 `strategy` 责任主体（executive）以及拟议五部门管理责任主体，当前经理规划和专业执行守卫仍将其排除；需提交[责任主体路由与分配权限窄化调整专项申请](./AIC001_S5_SPECIAL_APPROVAL_REQUEST_RESPONSIBILITY_ROUTING_20270102.md)。
5. **本次未新增任何角色/权限，未运行测试/模型。** 以上建议均为待创始人确认/批准；S5 仍未验收。
