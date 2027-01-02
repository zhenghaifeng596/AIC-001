# AIC-001｜S5 专项申请：新增 6 名专业执行智能体

- 申请 ID：`AIC001-S5-SPECIAL-APPROVAL-REQUEST-NEW-SPECIALIST-ROLES-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 性质：**创始人专项审批申请；尚未获批、尚未实施**。
- 依据：D-S5-02（新增角色须单独提交数量、职责、权限、成本与实施影响）、D-S5-03（八业务部门真实任务执行）、D-S5-04（已批准范围内技术自主权）。
- 关联：[五部门能力评估](./AIC001_S5_FIVE_DEPARTMENT_CAPABILITY_ASSESSMENT_20270102.md)、[八部门映射方案](./AIC001_S5_EIGHT_DEPARTMENT_MAPPING_PROPOSAL_20270102.md)、[运行时实现方案](./AIC001_S5_RUNTIME_IMPLEMENTATION_PLAN_20270102.md)。

## 一、申请事项

请创始人批准在 S5 的新增专业执行角色中批准以下 **6 名专业执行智能体**（均为 `agent_type=specialist`；不新增部门主管）：

| 序号 | 建议名称 | 建议 slug | 所属部门 | 输出类型 | 核心职责（待实现） |
|---:|---|---|---|---|---|
| 1 | 战略规划智能体 | `specialist-strategy` | `strategy` | `strategy_brief` | 基于任务输入形成战略备选、权衡、建议、KPI、风险与验证计划 |
| 2 | 销售与客服智能体 | `specialist-sales-customer-service` | `sales_customer_service` | `sales_service_playbook` | 形成销售/客服场景、流程与话术框架、异议与升级路径、指标与人工审批项 |
| 3 | 产品规划智能体 | `specialist-product-planning` | `product_rd` | `product_requirement_brief` | 形成问题陈述、范围/非范围、需求与验收标准、依赖与验证计划 |
| 4 | 运营管理智能体 | `specialist-operations-management` | `operations` | `operations_plan` | 形成运营流程/SOP 草案、角色分工、容量与监控假设、风险与人工审批项 |
| 5 | 财务分析智能体 | `specialist-finance-analysis` | `finance` | `finance_analysis` | 基于任务输入形成假设、成本/收入分析、情景与敏感性、风险与人工审批项 |
| 6 | 行政人事智能体 | `specialist-hr-admin` | `hr_admin` | `hr_admin_plan` | 形成岗位画像、入职/行政流程、政策与合规待确认项、风险与人工审批项 |

**不包含：** 5 名新增部门主管、数据库结构/权限变更、生产部署、既有服务启停、密钥操作。若创始人选择“新增 5 名部门主管”备选方案，将另行提交新增角色申请。

## 二、职责边界与权限

- **能力边界：** 六名角色只产出领域草稿/待审阅交付物；基于任务输入与授权知识上下文；不编造外部数据、客户案例、财务实绩、法律/合规结论或已执行动作。
- **权限：** 与现有专业执行智能体相同的最小权限——在所属部门内由既有 `POST /api/v1/specialists/tasks/{task_id}/run` 执行、经既有模型预算/用量/审计流程产生 Output；不新增 API、不新增用户角色、不授予外部工具、网络浏览、文件写入、邮件/客户联系、CRM、招聘、支付、合同、采购、发布或审批权限。不得自动批准/发布。
- **人工审批：** 所有真实行动（尤其财务、人事、销售/客服对外沟通、产品研发投入、运营执行）必须由人工审批；质量审核 `pass` 只到 `awaiting_approval`，不自动批准/发布。
- **数据：** 不处理真实个人/客户/员工数据；S5 证据使用合成业务场景；如需真实业务数据，另行取得授权与安全评估。
- **技术实现：** 沿用 `SpecialistResultStrict` 严格 JSON schema（Pydantic extra=forbid）、JSON 模式调用、现有模型预算/使用/审计/TaskLog/Output 持久化；新增 6 个 schema、6 条目录定义，种子自动创建 6 个 specialist agent 记录；不新增数据库表/列、不改数据库权限。

## 三、成本与预算

- **无新增付费服务/订阅/供应商**；使用现有 DeepSeek 配置与密钥，不读取/输出/轮换密钥。新增角色无固定费用，仅在执行时产生模型调用费用。
- **S5 真实证据估算：** 8 个部门 × 最多 4 次调用（经理 plan、专业执行、经理 summary、质量审核）= 最多 32 次主链调用；另加失败/重试/权限测试少量余量。按 S3 实测 1763 tokens/`$0.001199` 与保守 5,000 tokens/次估算，32 次主链约 `$0.11`（不含重试），远低于 100 CNY/日政策上限；实际以模型账本为准。
- **预算保护：** 单任务上限 `$0.10`；S5 受控测试日上限 `10.00 CNY`（低于既有 100 CNY/日政策上限）；达到上限即停止并报告。不修改生产预算政策，不新增付费服务。

## 四、实施影响

| 方面 | 影响 |
|---|---|
| 智能体/种子 | 当前 11 个 → 推荐方案 17 个：1 executive + 3 department_head + **12 specialist** + 1 reviewer；部门数保持 11；专业定义 7 → **13** |
| 任务执行部门 | `TASK_EXECUTOR_DEPARTMENT_CODES` 自动由 3 个扩展为 **9 个**（8 个业务部门 + `technology_automation` 支撑中心）；`strategy` 等六部门将首次拥有任务执行专业角色 |
| 路由/权限 | 新增专业角色本身不解决经理规划/责任主体分配；仍需[责任主体路由与权限专项申请](./AIC001_S5_SPECIAL_APPROVAL_REQUEST_RESPONSIBILITY_ROUTING_20270102.md)获批后实施；本申请不授权路由/权限规则变更 |
| 测试 | 需更新 `test_specialists_api::test_specialist_catalog_seed_has_professional_roles`（7→13、kind 集合）；`test_manager_api::test_organization_seed_is_idempotent`、`test_s5_organization_baseline.py`（11→17 等）；新增角色 schema、成功/失败、权限、预算测试；实际改动后按影响重跑相关基线（不重开已验收 S3/S4/WF10） |
| 数据库 | 不新增表/列/迁移；获批后在批准/隔离环境通过既有种子创建 6 条 `agents` 数据；**不修改生产数据库**（若未来需要生产角色配置，另行申请） |
| 服务/部署 | 不部署生产、不启停既有服务；真实调用仅在隔离临时测试环境（如需临时 API/DB，测试后清理） |

## 五、风险与缓解

- 领域输出错误/幻觉：严格 schema、假设/限制/`needs_human_approval` 标注、人工审阅；财务/人事/客户/产品等实际动作不得由智能体执行。
- 新增角色使可用部门/模型调用增加：预算上限、FakeProvider 单元测试、真实调用只用于受控 S5 证据；失败不伪成功。
- 共享代码/测试计数变化：按影响更新测试并定向回归；不重新打开已验收阶段。
- 权限扩大风险：新角色仅沿用既有 specialist 权限，不新增外部访问/审批/发布能力；路由/权限变更由另一专项申请严格白名单控制。

## 六、请求决定

**请创始人批准/拒绝/调整：新增上述 6 名专业执行智能体。** 若批准，Harness 将在映射方案确认且路由/权限专项申请获批后实施；未获批准前不创建/启用这些角色。本申请不构成 S5 验收。

**当前状态：PENDING FOUNDER SPECIAL APPROVAL — 未实施。**
