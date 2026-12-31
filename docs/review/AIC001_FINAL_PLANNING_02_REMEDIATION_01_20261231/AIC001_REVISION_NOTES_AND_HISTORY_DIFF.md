# AIC-001｜修订记录与历史差异（FINAL-PLANNING-02 REMEDIATION-01）

- 修订ID：`AIC001-FINAL-PLANNING-02-REMEDIATION-01`
- 日期：2026-12-31（Asia/Shanghai）
- 性质：文档与治理整改，不是工程实施、不是阶段验收、不是开发任务恢复。
- 当前状态：`REMEDIATION_COMPLETED — PENDING CHATGPT INDEPENDENT REVIEW AND FOUNDER ACCEPTANCE`
- R4 针对性修订：`R4_TARGETED_REVISION_COMPLETED — PENDING CHATGPT INDEPENDENT REVIEW AND FOUNDER ACCEPTANCE`（仅工时情景/引用修订；R1/R2/R3/R5 通过文本未改）。
- 本次依据：ChatGPT 对 `AIC001_FINAL_PLANNING_02_REVIEW_EXPORT_20261231` 的独立审核结论 R1–R5，由创始人于本次会话下达的整改指令整理。

## 一、基线、版本与优先级

1. **审核对象与在库原件一致。** 审核导出包中的九个文件与仓库 `docs/review/AIC001_FINAL_PLANNING_02_20261231/` 中同名的原始文件逐一 SHA256 一致（比较 9/9 匹配）；原始导出包与原件均未修改。
2. **整改基础使用最新 REVISION-02。** 因为仓库已有 REVISION-01/02 的后续规划修订，所以 REMEDIATION-01 在保留这些修订的 9 项范围、23 工作包、D5-7 与阶段编号澄清、S5 八部门映射等已修正内容的基础上进行 R1–R5 整改，避免回退既有的正确修订。
3. **两套工时口径均保留。** R4 所引用的 174.5–341h 与 80–87h 是审核导出（FINAL-PLANNING-02）的原始基线；REVISION-02 已把 S5 从 24–48h 条件性调整为 8–16h，总剩余工时变为 158.5–309h。本整改保留两者及计算依据，并说明 REVISION-02 的 158.5–309h 是本次继续使用的基线。
4. **R1–R5 只作定向修正。** 不改变范围、分母、项目阶段序列、S2–S7/DOC0 的工作包构成，不新增开发、数据库、服务、权限、付费资源或 Git 权限。

## 二、R1｜同步 S3 最新实施状态

### 原状态

- WBS REVISION-02 中 S3 为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，S3-W2 为 `NOT_IMPLEMENTED`；S3 仅有局部历史证据，未系统记录 WF10 V2.2。
- 旧的 14 天计划在 2027-01-02 至 01-09 为 S3 预留条件性窗口，未区分暂缓/未授权和候选容量。

### 本次修订

- 在 WBS 中新增 S3 本地实施证据块，明确：
  - WF10 V2.2 Auditable 在**隔离本地环境**完成实现和测试；
  - Header Auth、认证失败 403、显式上游 404→503、未捕获错误 500、执行日志保留、认证头 `**hidden**`、SQLite 全文本无明文测试 token 的证据已记录；
  - 当前 n8n 已停止，5678/5679 无监听；
  - n8n 持久化部署、备份恢复、限流、完整核心工作流仍未完成；
  - S3-6 正式阶段测试集、独立审查、创始人验收未完成。
- **S3-W2 保持 `NOT_IMPLEMENTED`。** 在 WBS 中增加“S3 顶层局部证据不等于 S3-W2 完成”的说明。
- S3 的 `delivery_axes` 拆分 `IMPLEMENTED`、`TESTED`、`DEPLOYED`、`INDEPENDENTLY_REVIEWED`、`FOUNDER_ACCEPTED`；S3 的 `DEPLOYED` 为 `NO_PERSISTENT_PRODUCTION_DEPLOYMENT`，`FOUNDER_ACCEPTED` 为 `NO`。

### 证据与特殊事实

- 报告：`AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_REPORT_20261231.md`，SHA256 `b78fc35c7c71dd021827e6c328e0514a8cac309dc95f4b2df2af517c57453ff2`。
- 证据：`AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_EVIDENCE_20261231.json`，SHA256 `1e0de7604865cadebc90c7261704c2c36f68724255de732acd40ad21d53eb9fc`。
- S3 最终复核包报告 SHA256 `397969a4034743a7966ba3e10c5f401bea94cc5c48179516846a531435c8f806`，证据索引 SHA256 `469caf815cef9b2ee99e25f9d8de4d84f9b6d6a19b5d7e7d13a9abcda744f86d`。
- **临时凭证边界澄清：** V2.2 报告及 README 记载临时 token 文件、临时凭据导入目录已删除；本次只读核实 `/tmp/aic001-n8n-run/encryption.key` 仍存在（权限 0600、64 字节，未读取内容）。因此只能写“报告范围内的临时 token/凭据导入文件已清理”，不能写“所有临时敏感材料已全部清理”。该残余项列入未解决问题 U06 与创始人决定 FD-05；未执行删除、轮换或读取。

## 三、R2｜同步 S4 最新实施状态

### 原状态

- WBS REVISION-02 中 S4、S4-W3 都是 `NOT_IMPLEMENTED`，注释仍是“仅模型/表存在，无知识库服务/路由/UI”。
- 审查导出中没有模型引用校验、最小前端、文件抽取、持久化审计和正式 S4 验收。

### 本次修订

- S4 和 S4-W3 改为 **`PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`**；不改变正式验收为否。
- 新增 S4 本地实现证据块，记录：
  - 知识文档管理 API、文档权限隔离、关键词检索、结构化脱敏审计；
  - 经理规划、专业智能体执行、经理汇总、质量审核四个调用面接入授权知识上下文；
  - 服务侧引用记录与 TaskLog；
  - 29 项相关测试全部通过；全量 210 passed / 4 failed / 30 subtests passed；
  - 4 项失败都是既有 `/health/ready` 测试/异步 mock 问题；
  - 新接口未部署到运行中的 API。
- 明确列出未完成项：模型知识引用强制校验、最小前端、文件/二进制上传与抽取、持久化审计（数据库迁移需专项授权）、正式测试集、独立审查、创始人验收、live 部署。
- 在 `delivery_axes` 中分别记录 `TESTED`（本地 29 项通过、全量 4 项失败）、`DEPLOYED`（NO）、`INDEPENDENTLY_REVIEWED`（NO）、`FOUNDER_ACCEPTED`（NO），避免把部分实施写成整体验收。

### 证据

- 后端增量报告 `88985923672f9420ee6ac6ec85aab05c48b17fb45def5df6de31da805a9681a6`，证据 `0e54970e733cc564b602ce05a58859546243ab1d9d220d21bdeb0db86d2f01af`。
- 智能体集成报告 `d6b38b7f3d6a1598d6dac83adeb3550aec06385d8cb0770d7828a8976a66816c`，证据 `3c796d95558d5f68023f6c9a68bb00486f69a37d962c7bf721a673b5667af007`。
- 全链路报告 `575a94c2ff01de95858280ab4176801e89bbe62ffe8e730bea85b78de93ffc67`，证据 `8f021ad07b45110075e84e99ca3830f8d872538f800ffa2daee708f6b7df6b7b`。
- 全链路专项测试 29/29、全量 `210 passed / 4 failed`；测试摘要文件分别 `38150238e9b506cb9b0eff2909d0083d16e431c78eddf7294268b40438bc8df3`、`f89746fddc477d21c80158ff12f83352e36cd7a00db948e1449ea7bf04d423bb`。

## 四、R3｜S0 历史验收证据冲突

### 证据两方

| 方向 | 文件 | 关键事实 | SHA256 |
|---|---|---|---|
| 文本称已确认 | `docs/STAGE0_ENVIRONMENT_REPORT.md` | 第 7、144 行称用户已于 2026-12-23 确认；这是后续自编报告，不是独立原始确认件。 | `77bec22fb92dd64d01e30e7f48fc3b8b33ba9b3d1eba811a0fac99617f566d07` |
| 原始记录说未确认 | `logs/stage0/environment_evidence.json` | 第 9 行 `inspection_recorded_awaiting_user_confirmation`；第 10 行 `formal_acceptance=not_yet_confirmed`。 | `1bb1fa0b79806577782d776e903a026bf82d7fb5ad38fc5f6cb15e768f80bfea` |
| 既有治理复核 | `docs/governance/review_evidence/07_HISTORICAL_ACCEPTANCE_EVIDENCE.md` | 将 S0 记为 `FOUND_WITH_CAVEAT`，未找到独立用户确认原始件。 | `437dd9d7f0a3b9755e3605a3d630080601a29bf2cb779a89de146c59908d045e` |

### 本次处理

- WBS 中 S0：`current_status=CONFLICTED / UNVERIFIED`、`formally_accepted=null`、`management_counted=false`；新增双方证据、`founder_decision_required=true`、`counted_as_accepted=false`、`declared_invalid=false`。
- 管理目录参考完成度由 1/9（11.1%）修正为 **0/9（0%）**；官方加权完成率仍为 N/A（权重未批）。
- 未修改阶段0报告、原始 JSON 或既有治理复核；未重跑历史测试；未判定 S0 有效或无效。

## 五、R4｜14 天执行计划、工时与资源复核

### 基线差异

| 口径 | 剩余工时 | Harness 容量 | 结果 |
|---|---:|---:|---|
| 审核导出 FINAL-PLANNING-02 | 174.5–341h | 80–87h | 不足；原始基线保留 |
| 最新 REVISION-02 | 158.5–309h | 原 80–87h | 仍不足；S5 条件性下调，未对 S3/S4 做挣值抵扣 |
| 本次 REMEDIATION-01 | 保留 158.5–309h | 向前名义 80h；当前释放 0h | 不能承诺全部完成；只在恢复开发并选定单一路线时存在 S3-first 或 S4-first 候选 |

### 本次处理

- 保留原审核基线与 REVISION-02 的工时、计算依据和 S5 条件性说明；未通过压缩测试、跳过审核或降低标准来“塞进”14 天。
- 将 12/31 明确为整改日，不把当日剩余时间计入实施容量；1/1–1/10 名义上限 80h（10×8h）；当前实施任务暂停，释放容量 0h。
- 更新资源计划、依赖文件、执行计划、审批清单与 WBS：区分 Harness 自主执行、创始人审批、外部依赖和未建立资源；不假设 Worker、独立工作区、独立测试环境、预算、Git 或服务窗口可用。
- 建立延期/待审批登记；仅允许 **S3-first 或 S4-first 的单一路线**作为容量候选，默认无实施。S3/S4 合计 52–104h，不保证同时容纳在 80h 内，也不得压缩测试与审查。
- S5、S6、D5-2/3/4/6、P2-D（P2D-S1 历史记录除外）、S7-A5-FINAL、S7-DEP、DOC0 等延期到 2027-01-10 之后或另批；D5-5 按单独授权窗口处理。

### R4 针对性修订（2026-12-31）

独立复审指出原“保守 371h”超过基础范围 158.5–309h、也超过历史基础高值 341h，未清楚分列风险缓冲。本次修订**只澄清/拆分情景口径，不改变基础估算、范围或容量**：

- **基础三情景（不含缓冲）：** 乐观 159h（基础低值四舍五入）、基准 234h（基础中值 233.75h 四舍五入）、保守基础 309h（基础高值端点）。
- **风险调整情景（不属于基础范围）：** 309h × 1.20 = 370.8h ≈ **371h**，额外风险缓冲 **61.8h**。未舍入的 370.8h 比基础高值 309h 高 61.8h，正是该缓冲；显示值 371h 是四舍五入结果（显示差 62h 与 61.8h 的 0.2h 差异为舍入）。与历史基础高值 341h 属不同基线与口径，不能直接对比。
- **历史审核基线（保留）：** 基础范围 174.5–341h；基础三情景 175/258/341h；同规则风险调整 341h × 1.20 ≈ **410h**（缓冲 68.2h）。
- **20% 缓冲来源：** FINAL-PLANNING-02 与 REVISION-02 资源计划已把它作为一般返工规划假设；但未找到实测返工/工时记录证明恰好 20%，故其经验依据标 **UNVERIFIED**，仅作单独风险敏感性，**不计入基础工作量**，也不是已批准预算/应急储备。
- 80h 向前名义容量与当前 0h 实际释放容量保持不变；S3/S4 未做挣值抵扣；9 项、23 工作包、22 剩余包不变。

详细公式、历史/当前对照和前后差异见 `AIC001_R4_SCENARIO_CALCULATION_BASIS_20261231.md`、`AIC001_R4_REVISION_REPORT_20261231.md` 与 `AIC001_R4_BEFORE_AFTER_DIFF_20261231.md`。

## 六、R5｜D5-5 排期澄清

- **状态不变：** S7-A5-D5-5 仍为 `NOT_AUTHORIZED_STATUS_CLOSURE`，不因计划窗口而授权/完成/验收。
- **唯一执行窗口：** 2027-01-02；只有 D5-5 单独授权在窗口开始前被明确给出才可执行；内容为只读状态核对和闭环证据，0.5–1h；不执行 0004、不建表、不改数据库。
- **验证复核：** 2027-01-03，只读检查证据与闭环草稿；不新增执行。
- **创始人审批节点：** 2027-01-05；只作创始人决定，不开始新工作；状态只随明确决定改变。
- **无 D5-5 活动：** 2027-01-01、2027-01-04。
- **停止条件：** 未获授权/授权含糊→不开始；发现迁移、表、schema 差异→停止并保留只读证据；任何 DB/迁移/权限/服务/预算操作要求→另行审批；错过窗口→不自动重排、不自动批准。
- 历史 D2 决定（独立心跳文件、不新增 DB 表、不执行 0004）继续作为依据，不等于 D5-5 授权或完成。

## 七、历史文件与修改范围

- 本整改只创建 `docs/review/AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/` 下的新文件；未覆盖任何旧目录。
- 未修改 `docs/STAGE0_ENVIRONMENT_REPORT.md`、`logs/stage0/environment_evidence.json`、治理材料、S1/S2/S3 历史验收、S3/S4 报告与证据、`docs/review/AIC001_FINAL_PLANNING_02_20261231`、`...REVISION_01...`、`...REVISION_02...` 的文件。
- 未修改 WBS 的 9 项/23 包/22 剩余包/范围与历史正式验收；未改变源码、数据库、服务、权限、预算、Git 提交或暂存。
- 所有整改文件互相引用同一 WBS 字段和同一组数字；交叉核对结果见实施报告与统一验证清单。

## 八、未解决事项和决定

未解决问题详见 `AIC001_UNRESOLVED_ISSUES_20261231.md`；需创始人决定详见 `AIC001_FOUNDER_DECISIONS_20261231.md` 与 `AIC001_FOUNDER_APPROVAL_CHECKLIST.md`。重点包括：

1. S0 历史验收冲突由创始人决定；
2. S1 映射、S2 最终验收、S3 独立审查/验收；
3. S4 验收边界：模型引用校验、前端、文件抽取、持久化审计、live 部署；
4. 是否恢复开发任务，以及 S3-first/S4-first/不恢复的选择；
5. 是否需要在 S3/S4 之外新增 Worker/独立工作区/测试环境/预算/Git 授权；
6. n8n 隔离实例 encryption.key 和临时运行目录的处置；
7. D5-5 单独授权窗口、D5-3 数据库目标、D5/P2-D 各节点逐项授权；
8. 最终权重、S5 五部门责任主体和是否新增角色。

## 九、结论

**R1–R5 已完成文档/治理层整改；原始证据来源、估算基线和历史文件已保留。结论为 `REMEDIATION_COMPLETED — PENDING CHATGPT INDEPENDENT REVIEW AND FOUNDER ACCEPTANCE`。本整改不改变任何阶段正式验收，不恢复开发任务，不构成实施授权。**
