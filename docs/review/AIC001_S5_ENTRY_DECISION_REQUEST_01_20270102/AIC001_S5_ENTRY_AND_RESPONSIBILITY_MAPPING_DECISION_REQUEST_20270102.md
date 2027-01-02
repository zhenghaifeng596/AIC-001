# AIC-001｜S5 入口与八部门责任主体映射决策请求

- 请求 ID：`AIC001-S5-ENTRY-AND-RESPONSIBILITY-MAPPING-DECISION-REQUEST-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 性质：**FOUNDER_DECISION_REQUEST_ONLY** —— 仅提交创始人决定；不是验收记录，不代表 S5/S5-W4 已验收，不改变任何阶段状态。
- 当前状态：**S5 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`；S5-W4 `PARTIALLY_IMPLEMENTED`；均 `formally_accepted=false`**
- 依据：创始人 2027-01-02 正式验收 S3 的决定第 8 点（后续按既定路线推进 S5、S6、S7 和 DOC0）及 [S3 正式验收与 S5 进入记录](../AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_01_20270102/AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_RECORD_20270102.md)。
- 规划依据：[R4 WBS](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_FINAL_UNIFIED_WBS.json)、[验收标准 §6 / §6.1](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_ACCEPTANCE_CRITERIA.md)。

> 本请求只整理已核对事实与选项；**五部门责任主体尚无创始人确认，不能视为已覆盖；不默认新增 5 名主管或额外专业角色。** 未确认前不宣称满足 S5 最低组织映射。

## 一、已核对事实（只读，未运行测试/模型/数据库/服务）

### 1.1 S5 范围与门禁

- S5：八部门最小可运行组织；仅一个工作包 S5-W4“八大部门最小可运行组织”；
- S5 依赖：S1；`founder_approval_required=true`、`independent_review_required=true`；
- 验收标准：八业务部门全部存在；S5-W4 八行责任主体映射表 8/8 有真实、可核验责任主体并经创始人确认；任务分配/执行/汇总/质量审核可运行；权限/审计/测试/独立审查/创始人验收；不默认新增 5 名主管或额外专业角色；
- 现状态：S5 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`、S5-W4 `PARTIALLY_IMPLEMENTED`；WBS 映射表状态为 `PLANNING_TEMPLATE_ONLY_NOT_RUNTIME_DB_VERIFIED_NOT_FOUNDER_ACCEPTED`。

### 1.2 当前组织种子（源码只读）

- 11 个部门：8 个业务部门（`strategy`、`market_research`、`content_marketing`、`sales_customer_service`、`product_rd`、`operations`、`finance`、`hr_admin`）+ 3 个支撑中心（`technology_automation`、`data_knowledge`、`security_quality`）。
- 11 个智能体：AI 总经理（executive，归属 `strategy`）、3 位部门主管（`head-market-research`、`head-content-marketing`、`head-technology-automation`）、7 个专业角色。
- 八业务部门对应现有种子主体：

| 部门 | 现有种子主体 | WBS 映射状态 |
|---|---|---|
| `strategy` 战略与管理部 | AI 总经理（`ai-general-manager`，executive，非专门部门主管） | 候选，待创始人确认 |
| `market_research` 市场研究部 | 市场研究部主管 | 候选，待创始人确认 |
| `content_marketing` 内容营销部 | 内容营销部主管 | 候选，待创始人确认 |
| `sales_customer_service` 销售与客服部 | 无直属主体 | 未覆盖，待创始人决定 |
| `product_rd` 产品研发部 | 无直属主体 | 未覆盖，待创始人决定 |
| `operations` 运营管理部 | 无直属主体 | 未覆盖，待创始人决定 |
| `finance` 财务分析部 | 无直属主体 | 未覆盖，待创始人决定 |
| `hr_admin` 行政人事部 | 无直属主体 | 未覆盖，待创始人决定 |

依据：`backend/src/ai_company/services/organization.py`、`backend/src/ai_company/services/specialist_catalog.py`、WBS `department_mapping_table`。**上述仅为源码种子事实，未连接运行时数据库核验。**

> **公共仓库可访问性（本轮核实）：** AIC-001 公开仓库当前 `main`、S3 R2 与 S3 验收提交树均不含 `backend/` 源码（GitHub Contents API 返回 404；R2 树顶层仅 `docs`、`scripts`、`workflows`）。以上源码事实基于**本机源码只读核对**；公开分支只能直接审阅文档、脚本与工作流。若 S5 独立审查需要直接核对源码，须另行决定公开方式或受控审阅渠道。

### 1.3 当前任务路由能力（源码只读）

`backend/src/ai_company/services/manager.py` 的 `_available_departments` 只纳入**同时满足**以下条件的部门：存在 `agent_type="department_head"` 的智能体，且部门代码属于 `TASK_EXECUTOR_DEPARTMENT_CODES`。当前代码常量为 `market_research`、`content_marketing`、`technology_automation`。

- 八业务部门中，当前可被 AI 总经理规划路由的只有 `market_research`、`content_marketing`；
- `technology_automation` 是支撑中心，不属于八业务部门；
- `strategy` 及 `sales_customer_service`、`product_rd`、`operations`、`finance`、`hr_admin` 当前**不能**被经理规划直接分配到部门；
- `summary`（汇总）与 `quality review`（质量审核）路径在代码中存在，历史 S2 证据有记录；本轮未重跑。

### 1.4 S1 依赖

S1 仍为 `MAPPING_PENDING_FOUNDER_CONFIRMATION`、`formally_accepted=false`。创始人已明确 S1 映射可作**本次 S3 验收**的非阻断事项；该决定是否适用于 S5，尚未由创始人明确，本次不得自动沿用。

## 二、请创始人决定

### D-S5-01｜S1 依赖对 S5 的适用方式

| 选项 | 内容 | 对 S5 的含义 |
|---|---|---|
| A | 明确允许 S1 历史映射作为 **S5 正式验收**的非阻断事项（S1 仍不因此成为正式验收） | S5 可继续实施/验收；S1 保持未正式验收 |
| B | S5 正式验收须先完成 S1 正式验收 | S5 在此之前不能正式验收；需先处理 S1 映射/确认 |
| C | 暂缓 S5 验收 | 维持现状；可继续准备但不宣称验收 |

### D-S5-02｜八部门责任主体映射

**三个候选：** 是否确认 `strategy` → AI 总经理、`market_research` → 市场研究部主管、`content_marketing` → 内容营销部主管？其中 AI 总经理为全公司执行角色，非专门部门主管，请确认其是否正式承担 `strategy` 部门责任及边界。

**五个未覆盖部门**，请选择：

| 选项 | 内容 | 说明 |
|---|---|---|
| A | **不新增角色**，由既有主体兼任 | 请确认或修改下方建议映射；任何跨部门/跨中心兼任都需创始人明确确认，不自动生效 |
| B | 批准新增角色（例如 5 个部门主管） | 需创始人单独批准新增数量、职责、权限、模型/预算；WBS 明确 8–16h 条件性估算不含新增角色，须另批并重估 |
| C | 暂缓决定 | 5 个部门保持未覆盖；S5 不满足映射验收 |

**无新增角色建议映射（仅供参考，尚未生效，请确认或修改）：**

| 部门 | 建议责任主体 | 说明 |
|---|---|---|
| `strategy` | AI 总经理（`ai-general-manager`） | 现有归属；需确认正式责任边界 |
| `market_research` | 市场研究部主管 | 现有主管 |
| `content_marketing` | 内容营销部主管 | 现有主管 |
| `sales_customer_service` | AI 总经理**兼任**（临时） | 无直属主体；如不同意可指定其他现有主体或新增 |
| `product_rd` | 技术部主管（`head-technology-automation`）**兼任** | 属支撑中心主管，需明确跨中心兼任；如不允许则另定 |
| `operations` | AI 总经理**兼任**（临时） | 无直属主体 |
| `finance` | AI 总经理**兼任**（临时） | 无直属主体 |
| `hr_admin` | AI 总经理**兼任**（临时） | 无直属主体 |

> 以上建议会让 AI 总经理兼任多个部门责任主体，工作负载/职责边界需创始人判断；WBS 明确“AI 总经理不自动作为缺失部门责任人”，因此只有创始人明确确认后才生效。Harness 不自行创建或改派角色、不修改数据库权限。

### D-S5-03｜S5 运行时范围口径

当前 `plan` 只能路由到 2 个业务部门（+1 个支撑中心）。请确认 S5“任务分配/执行/汇总/质量审核可运行”的口径：

| 选项 | 口径 | 影响 |
|---|---|---|
| A（最小） | 八部门映射 8/8 经确认；任务分配/执行/汇总/质量审核在**现有可执行部门链路上可运行**（例如 `market_research` / `content_marketing`），不要求八部门都能被 `plan` 直接路由 | 基本不改任务路由；以映射确认、最小验证、测试为主 |
| B（全部门可执行） | 要求八业务部门都能被 AI 总经理规划、分配并执行 | 需要额外实现（跨部门路由/责任主体执行/角色或路由规则调整）；可能需新增角色或授权，须重新评估范围、工时与预算 |

### D-S5-04｜后续授权确认

创始人 2027-01-02 已指示按既定路线推进 S5。请确认：在上表决定作出前，Harness 是否可继续做**只读评估、映射材料与测试设计/准备**（不新增角色、不改任务路由、不改数据库权限、不改验收状态）？若需暂停等待决定，请明确。

## 三、建议的最小路径（仅供参考）

1. D-S5-01 选择 A：明确 S1 映射对 S5 同样作为非阻断事项（S1 仍不正式验收）；
2. D-S5-02 选择 A：确认 3 个候选，并按上表或创始人修改后的映射复用现有角色，不新增角色；
3. D-S5-03 选择 A：S5 以“八部门责任映射 8/8 经确认 + 现有任务链可运行 + 权限/审计/测试”为最小验收口径；若要求全部门可执行，转向 B 并另批范围；
4. 之后由 Harness 在授权内实施映射记录/配置与必要测试，完成 S5-6 正式测试集后提交独立审查，再由创始人验收。

## 四、本次未做 / 边界

- 未修改 WBS、组织种子、任务路由、数据库、权限、服务或任何验收状态；
- 未创建部门或智能体，未运行测试、真实模型调用或数据库查询；
- 未将候选写成已确认；未替创始人作任何决定；
- 本材料仅提交创始人决定；S5 仍未验收。

## 五、证据

- [S5 映射决策草稿 JSON](./AIC001_S5_EIGHT_DEPARTMENT_MAPPING_DRAFT_20270102.json)
- [S3 正式验收与 S5 进入记录](../AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_01_20270102/AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_RECORD_20270102.md)
- [R4 WBS](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_FINAL_UNIFIED_WBS.json)
- [验收标准 §6 / §6.1](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_ACCEPTANCE_CRITERIA.md)
