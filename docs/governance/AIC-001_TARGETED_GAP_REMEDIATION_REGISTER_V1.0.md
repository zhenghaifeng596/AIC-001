# AIC-001｜定向缺口整改登记表 V1.0

- 报告ID：`AIC-001-REMEDIATION-REGISTER-V1.0`
- 方案包ID：`AIC001-TARGETED-GAP-REMEDIATION-PLAN-20261231`
- 生成日期：2026-12-31（Asia/Shanghai）
- 执行主体：Harness（只读分析、方案编制；不是ChatGPT独立审查或创始人验收）
- 编制依据：创始人《AIC-001｜定向缺口整改清单编制与整改方案提交》任务、`14_TARGETED_GAP_VERIFICATION.md`、现有治理文件A/B/C及相关历史证据。
- 任务结论：**`REMEDIATION_PLAN_COMPLETED`**
- 整改执行状态：**`NOT_EXECUTED`**
- 最终状态：**`REMEDIATION_PLAN_COMPLETED — PENDING CHATGPT INDEPENDENT REVIEW AND FOUNDER DECISION`**
- 项目根目录：`<project-root>`

**本次新增文件：**
- 四份整改方案主文件：`AIC-001_TARGETED_GAP_REMEDIATION_REGISTER_V1.0.md`、`AIC-001_TARGETED_GAP_REMEDIATION_PLAN_V1.0.md`、`AIC-001_REMEDIATION_IMPACT_ANALYSIS_V1.0.md`、`AIC-001_REMEDIATION_EVIDENCE_MANIFEST_V1.0.md`。
- 一个校验清单辅助文件：`AIC-001_TARGETED_GAP_REMEDIATION_SHA256SUMS.txt`，仅登记四份主文件的实际SHA256和项目相对路径，供外部独立校验；其自身SHA256在交付消息中给出，不在其正文自含。

> 本任务只编制整改清单、方案、影响分析和证据索引；不执行任何整改，不修改源WBS、历史证据、治理草案A/B/C、旧材料包或项目源码，不授权或推进任何项目阶段。所有拟议文件路径、版本和行号均为未来整改设计，除非本文件明确标记为现有只读基线。

> **授权背景更新：** 编制期间已收到创始人《AIC-001｜创始人授权：恢复Harness自主开发与后续阶段推进权》。该授权恢复S2及后续阶段的自主规划、技术决策与授权范围内实施；它不改变S0、P2D-S1、D2的历史证据状态，不把本整改方案视为已执行/已批准，也不删除系统安全、专项审批、历史保护和正式验收边界。本任务仍只完成治理整改方案。

本文件是完整整改缺陷登记表。每个缺陷具有唯一编号，并按任务要求的统一字段记录问题、证据、风险、整改目标、修改建议、影响、依赖、授权、复核、验收、完成与停止条件。

## 一、统计与编号口径

| 项目 | 数量 |
|---|---:|
| 缺陷/整改事项总数 | **30** |
| A：WBS映射结构性缺陷 | 11 |
| B：S0历史验收证据冲突 | 1 |
| C：P2D-S1历史验收证据缺失 | 1 |
| D：D2历史决定来源缺口 | 1 |
| E：治理文件A整改 | 3 |
| F：治理文件C整改 | 2 |
| G：此前审查遗留治理缺陷（含新发现G-11） | 11 |

| 问题分类 | 数量 |
|---|---:|
| 已确认缺陷/设计缺口 | **23** |
| 尚未验证的问题 | **3** |
| 需要创始人作出治理决定的问题 | **4** |
| 不属于本次整改范围的历史事项（见排除清单） | 5项，不计入30 |

| 风险等级 | 数量 |
|---|---:|
| 高风险 | 18 |
| 中风险 | 11 |
| 低风险 | 1 |

| 授权/决策统计 | 数量 |
|---|---:|
| 需要额外创始人决定（除最终批准外） | 16 |
| 不需要额外政策决定，仅需正常最终批准 | 14 |
| 请求技术专项授权的事项 | **0** |

- **编号规则：** A/B/C/D/E/F/G为类别前缀，后接两位序号；每项在全部四份文件及校验清单中保持同一ID。G-01至G-10对应此前审查G1–G10；G-11为本次交叉核对新发现（旧08报告第82行曾提示、QA报告第55–56行仍未纠正）。
- **不计重复：** 32个节点是核对对象，224个类别槽位是受影响槽位，二者都不是30个缺陷中的独立缺陷数量；A类11项覆盖映射结构根因和横切控制，不按节点/槽位重复计为224或32个缺陷。
- **排除项：** 文末EX-01至EX-05为历史/范围排除事项，使用EX前缀且**不进入**30项缺陷统计。
- **状态口径：** `OPEN_CONFIRMED`为已确认但未整改；`UNVERIFIED`为证据未确认；`OPEN_POLICY_DECISION`为待创始人裁定政策。所有状态均未被本任务改为已关闭。
- **证据状态口径：** 本表暂用G-07拟定的六码（`VERIFIED`/`STATIC_CHECKED`/`INFERRED`/`UNVERIFIED`/`NOT_EXECUTED`/`N/A`）标记本次核验，不表示六码制度已经生效；正式化仍须G-07整改及批准。

## 二、问题分类与风险定义

| 代码 | 中文 | 判定说明 |
|---|---|---|
| `CONFIRMED_DEFECT` | 已确认缺陷/设计缺口 | 通过直接读取现有文件、行号或既有机器核验确认：现状与任务要求/一致性要求不符。包括已证实缺失的治理控制机制，不等于已确认系统运行故障。 |
| `UNVERIFIED_ISSUE` | 尚未验证的问题 | 缺少独立原始证据或无法区分事实，既不能确认通过也不能确认否决；保留原证据状态，不补造。 |
| `FOUNDER_DECISION_REQUIRED` | 需要创始人作出治理决定的问题 | 当前文件未给出或不应由Harness单方决定的范围、政策、编号、验收层级或文件身份选择；提出选项与建议，等待创始人决定。 |
| `OUT_OF_SCOPE_HISTORICAL` | 不属于本次整改范围的历史事项 | 未列入本任务必办A–G范围或属于已验收历史/实现操作边界的事项；只保护/说明，不整改、不重开。 |

| 风险 | 定义 |
|---|---|
| `HIGH`（高） | 可能造成错误验收/错误授权、源数据保真失败、关键控制被绕过，或导致无法证明历史与审查边界。 |
| `MEDIUM`（中） | 会实质降低一致性、可追溯性或可执行性，但不立即改变既有验收/授权结论。 |
| `LOW`（低） | 以术语/编辑性不一致为主，有误导风险但无直接授权或数据破坏。 |

## 三、缺陷唯一编号索引

| ID | 类别 | 标题 | 问题分类 | 风险 | 额外创始人决定 | 直接依赖 |
|---|---|---|---|---|---|---|
| `A-01` | A | 父子层级关系未在映射中保留 | `CONFIRMED_DEFECT` | `HIGH` | 否 | A-08、A-09、A-10 |
| `A-02` | A | 依赖关系未在映射中保留 | `CONFIRMED_DEFECT` | `HIGH` | 否 | A-08、A-09、A-10 |
| `A-03` | A | 验收标准缺失且被不同用途的验收类型混淆 | `CONFIRMED_DEFECT` | `HIGH` | 否 | A-08、A-09、A-10 |
| `A-04` | A | 工时/工作量未在映射中保留 | `CONFIRMED_DEFECT` | `MEDIUM` | 否 | A-08、A-09、A-10 |
| `A-05` | A | 当前状态与正式验收标记缺失且被映射状态混淆 | `CONFIRMED_DEFECT` | `HIGH` | 否 | A-08、A-09、A-10 |
| `A-06` | A | 审批属性未在映射中保留 | `CONFIRMED_DEFECT` | `HIGH` | 否 | A-08、A-09、A-10 |
| `A-07` | A | 专项授权要求未结构化保留，暂停条件不能替代 | `CONFIRMED_DEFECT` | `HIGH` | 否 | A-08、A-09、A-10 |
| `A-08` | A | 源值、治理解释和审查状态缺少分层与数据来源 | `CONFIRMED_DEFECT` | `HIGH` | 否 | A-11、F-01、G-07、G-08、G-10 |
| `A-09` | A | 七类字段缺少完整、失败即停的机器校验 | `CONFIRMED_DEFECT` | `HIGH` | 否 | A-08 |
| `A-10` | A | 映射整改缺少可验证的源WBS只读保护与前后哈希控制 | `CONFIRMED_DEFECT` | `HIGH` | 否 | G-07、G-10 |
| `A-11` | A | 源WBS复制范围与可选字段处置未获批准 | `FOUNDER_DECISION_REQUIRED` | `MEDIUM` | 是 | — |
| `B-01` | B | S0确认记载与原始JSON冲突且独立创始人凭证缺失 | `UNVERIFIED_ISSUE` | `HIGH` | 是 | G-07、G-09 |
| `C-01` | C | P2D-S1正式验收记录缺失且后续状态缺少凭证链 | `UNVERIFIED_ISSUE` | `HIGH` | 是 | G-07、G-09 |
| `D-01` | D | D2决定内容有记录但创始人原始来源未独立核实 | `UNVERIFIED_ISSUE` | `HIGH` | 是 | G-07、G-09 |
| `E-01` | E | A第四章正文18处仍使用5.x编号 | `CONFIRMED_DEFECT` | `MEDIUM` | 是 | G-08、G-10 |
| `E-02` | E | A第154行“两文件正文一致”表述在重编号后失效 | `CONFIRMED_DEFECT` | `MEDIUM` | 否 | E-01 |
| `E-03` | E | A第382行错误引用不存在的7.2/7.3/7.4审查用途 | `CONFIRMED_DEFECT` | `MEDIUM` | 否 | E-01 |
| `F-01` | F | C第114–115行仍保留SHA256占位符 | `CONFIRMED_DEFECT` | `MEDIUM` | 否 | G-10 |
| `F-02` | F | C第83行对B第5.7.3节的引用取决于跨文件编号决定 | `FOUNDER_DECISION_REQUIRED` | `MEDIUM` | 是 | E-01、G-10 |
| `G-01` | G | ChatGPT审查结论与交付生命周期之间缺少可执行转换规则 | `CONFIRMED_DEFECT` | `HIGH` | 是 | E-01、E-02、E-03、G-07、G-08、G-10 |
| `G-02` | G | 强制暂停缺少登记、处理、解除和恢复闭环 | `CONFIRMED_DEFECT` | `HIGH` | 是 | E-01、E-02、E-03、G-01、G-10 |
| `G-03` | G | 普通审查节点缺少统一登记机制 | `CONFIRMED_DEFECT` | `MEDIUM` | 是 | E-01、E-02、E-03、G-01、G-07、G-10 |
| `G-04` | G | CONDITIONALLY_ACCEPTED条件跟踪和复核规则不结构化 | `CONFIRMED_DEFECT` | `HIGH` | 是 | E-01、E-02、E-03、G-01、G-07、G-10 |
| `G-05` | G | 普通审查节点发现重大风险时缺少明确升级为强制暂停的机制 | `CONFIRMED_DEFECT` | `HIGH` | 是 | E-01、E-02、E-03、G-01、G-02、G-10 |
| `G-06` | G | 工作包验收与一级管理交付项正式验收关系需创始人裁定 | `FOUNDER_DECISION_REQUIRED` | `HIGH` | 是 | E-01、G-08、G-10 |
| `G-07` | G | 证据状态六码缺少正式定义和与四类描述的映射 | `CONFIRMED_DEFECT` | `MEDIUM` | 是 | E-01、E-02、E-03、G-10 |
| `G-08` | G | “一级管理交付项”“一级阶段”“一级交付项”等术语不统一 | `CONFIRMED_DEFECT` | `LOW` | 是 | G-10 |
| `G-09` | G | 创始人转交证据缺少版本、路径、哈希和可追溯接收规则 | `CONFIRMED_DEFECT` | `HIGH` | 是 | E-01、E-02、E-03、G-10 |
| `G-10` | G | 文件身份、命名、编号、路径和版本关系缺少统一规则 | `FOUNDER_DECISION_REQUIRED` | `MEDIUM` | 是 | — |
| `G-11` | G | 内部质量自检对审查类别的计数与C原文不一致 | `CONFIRMED_DEFECT` | `MEDIUM` | 否 | G-08、G-10 |

## A类｜WBS映射结构性缺陷（11项）

### A-01｜父子层级关系未在映射中保留

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-01` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.2；14号§3.1、§3.3、§3.5.1 |
| 关联WBS ID或治理文件 | 全部32个WBS节点：9个一级管理交付项、23个工作包 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.3、§3.4、§3.5.1（第638–742行）<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 每个节点的wbs_level、children_ids或parent<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第42–75行映射总表无父级/子级列；第24行不改源值声明 |
| 具体问题描述 | 映射表32行只有治理分类和职责字段，没有wbs_level、children_ids或parent；14号逐项结果为32/32 `MISSING_IN_MAPPING`。因此映射本身无法重建任一节点的层级，也无法证明层级值被准确保留。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；32/32节点层级槽位缺失；映射对应源值0/32。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 后续映射版本逐节点保留层级原值，并可由机器证明父子结构一致。 |
| 具体修改建议 | 为每个节点增加独立`source_snapshot`：一级项保留`wbs_level`和完整`children_ids`数组，工作包保留`wbs_level`和`parent`字符串；保留原始顺序、重复项（若有）和空数组，不重排、不推断、不缩写。源快照与治理字段分列，不用职责/验收类型替代。 |
| 涉及文件及行号 | 现C:42–75、24；14:638–742；WBS源文件对应节点。目标载体为C后续版本，本次不改。 |
| 依赖关系 | A-08、A-09、A-10 |
| 是否需要创始人决定 | 否（层级字段和保留方式已由14号字段口径确定；最终版本仍须创始人批准）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核32节点层级快照逐值一致、空children_ids处理正确，以及机器报告32/32通过且无源WBS变更；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 后续C版本及只读校验报告对全部32节点的`wbs_level`及层级键与源WBS逐值相等；一级项children_ids和工作包parent均32/32通过；源WBS前后SHA256不变；ChatGPT复核且创始人批准。 |
| 未完成时停止条件 | 源WBS哈希不符、任一节点层级值不等、需要修改源WBS、发现列表遗漏/重排、目标文件无法保持只读或需未授权新结构时停止。 |

### A-02｜依赖关系未在映射中保留

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-02` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.2；14号§3.3、§3.5.2 |
| 关联WBS ID或治理文件 | 全部32个WBS节点的dependencies数组 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.3、§3.5.2（第638–699、744–782行）<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 32个节点的dependencies原始数组<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第42–75行无依赖列 |
| 具体问题描述 | 映射没有依赖字段，32/32节点依赖槽位缺失。依赖是执行顺序与门禁的源事实；缺失时映射无法证明跨节点依赖未被改变。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；映射依赖槽位0/32。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 逐节点保留完整依赖数组，保留空数组语义，并由机器比对。 |
| 具体修改建议 | 在`source_snapshot`中逐节点保留`dependencies`的原始数组、元素顺序和重复项（若有），不得依据治理暂停条件或前后阶段推断。`dependencies: []`是合法值，必须保留为空数组，不得改写为null或缺失。 |
| 涉及文件及行号 | 现C:42–75；14依赖表；WBS各节点dependencies。目标C后续版本。 |
| 依赖关系 | A-08、A-09、A-10 |
| 是否需要创始人决定 | 否（依赖源值和保留规则已明确；最终版本仍须创始人批准）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核全部32个依赖数组逐值一致，重点核对7个空数组节点和跨阶段依赖；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 32/32节点dependencies逐值相等，空数组仍为空数组；依赖ID集与源WBS一致；源WBS哈希不变；ChatGPT复核和创始人批准完成。 |
| 未完成时停止条件 | 发现依赖ID/顺序/重复项/空数组被改写、无法取得完整源值、任何试图以治理文字替代依赖、或源WBS变化时停止。 |

### A-03｜验收标准缺失且被不同用途的验收类型混淆

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-03` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.3；14号§3.3、§3.5.3 |
| 关联WBS ID或治理文件 | 全部32个WBS节点acceptance_criteria；C的验收类型列 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.3、§3.5.3（第783–820行）<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 32个acceptance_criteria原文<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第42–75行验收类型为治理分类；第38行注明不是新增WBS字段 |
| 具体问题描述 | 映射没有`acceptance_criteria`，32/32节点该槽位为`MISSING_SOURCE_VALUE`。映射“验收类型”是治理审查分类，不能替代源验收标准；以类型代替会丢失验收内容。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；32/32验收标准槽位缺失；映射验收类型与源标准不等价。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 完整保留每节点验收标准原文，并与治理验收类型分离。 |
| 具体修改建议 | 在`source_snapshot.acceptance_criteria`逐字保留源字符串（包括空格、标点、全半角、换行和长度），不作摘要、翻译、合并或类型化改写；另存治理字段`acceptance_type`，禁止其覆盖源标准。 |
| 涉及文件及行号 | 现C:38、42–75；14验收标准表；WBS acceptance_criteria。目标C后续版本。 |
| 依赖关系 | A-08、A-09、A-10 |
| 是否需要创始人决定 | 否（验收标准必须逐字保留；类型列已明确仅为治理用途）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核逐节点验收标准原文、哈希和治理验收类型分栏，确认没有文本删改或替代；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 32/32 acceptance_criteria与源字符串完全相等；原文哈希对应；治理验收类型仍独立且未写入源标准；机器校验通过；ChatGPT复核、创始人批准。 |
| 未完成时停止条件 | 原文截断、字符/空白变化、用摘要或验收类型替代、源WBS哈希变化时停止。 |

### A-04｜工时/工作量未在映射中保留

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-04` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.3；14号§3.3、§3.5.4 |
| 关联WBS ID或治理文件 | 全部32个WBS节点estimated_net_hours |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.3、§3.5.4（第822–860行）<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 32个estimated_net_hours数组<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第42–75行无工时列 |
| 具体问题描述 | 映射没有estimated_net_hours，32/32工时槽位缺失；无法核对整改、排期和成本估算源值。工时的零区间也是合法值。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；映射工时槽位0/32。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 逐节点原样保留工时数组和数值，不重算、不圆整。 |
| 具体修改建议 | 在source_snapshot中保留`estimated_net_hours`原始JSON数组和数值类型；不引入单位换算、四舍五入、范围合并或估算推断。保留0、0.5、48.5等原值；治理工作量说明不得覆盖源工时。 |
| 涉及文件及行号 | 现C:42–75；14工时表；WBS estimated_net_hours。目标C后续版本。 |
| 依赖关系 | A-08、A-09、A-10 |
| 是否需要创始人决定 | 否（源工时须原样保留，不涉及重估政策）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核32组工时逐值相等、数字类型和0值未丢失；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 32/32 estimated_net_hours与源WBS逐值、逐类型相等；零值/小数值保留；源WBS哈希不变；ChatGPT复核和创始人批准完成。 |
| 未完成时停止条件 | 工时被取整、换算、合并、丢失0或类型变化；源数据不可读；需要改动源WBS时停止。 |

### A-05｜当前状态与正式验收标记缺失且被映射状态混淆

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-05` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.3；14号§3.3、§3.5.5 |
| 关联WBS ID或治理文件 | 全部32个WBS节点current_status、formally_accepted；C映射状态列 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.3、§3.5.5（第861–899行）<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 32个current_status与formally_accepted<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 所有映射行统一PROVISIONAL映射状态；无源状态字段 |
| 具体问题描述 | 映射没有current_status/formally_accepted，32/32当前状态槽位为`MISSING_SOURCE_VALUE`；统一`PROVISIONAL`映射状态是当时映射自身的审查状态，与节点历史状态/正式验收不同维度。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；32/32状态槽位缺失；映射状态32行均为PROVISIONAL。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 保留源状态两字段并区分映射审查状态、历史状态声称和独立验收证据。 |
| 具体修改建议 | source_snapshot逐节点保留current_status字符串和formally_accepted布尔值；另以review_status保存映射文件的PROVISIONAL/审查进度。不得因映射整体PROVISIONAL覆盖源状态，也不得把WBS的ACCEPTED/formally_accepted当作已核实验收记录；后者只能按G-09/C-01证据规则追溯。 |
| 涉及文件及行号 | 现C:15、24、42–75；14状态表；WBS状态字段；WBS P2D-S1/S0等相关历史声明的证据缺口见14§4–6。目标C后续版本。 |
| 依赖关系 | A-08、A-09、A-10 |
| 是否需要创始人决定 | 否（保留源状态和分离审查状态是既定要求；历史证据不足另见B/C/D）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核源状态逐值相等、映射状态另存、未将统一PROVISIONAL回写为节点状态；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 32/32 current_status和formally_accepted与源WBS相等；review_status独立；无需也不得把历史未验证状态改成已验证；机器报告和人工复核通过后由创始人批准。 |
| 未完成时停止条件 | 源状态被映射状态覆盖、历史证据被推定、formally_accepted类型/值变化、或将WBS声称当成正式验收凭证时停止。 |

### A-06｜审批属性未在映射中保留

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-06` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.3；14号§3.3、§3.5.6 |
| 关联WBS ID或治理文件 | 全部32个WBS节点approved_scope、independent_review_required、founder_approval_required |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.3、§3.5.6（第900–938行）<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 32个审批属性原值<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第42–75行无对应审批属性列 |
| 具体问题描述 | 映射没有approved_scope、independent_review_required、founder_approval_required，32/32审批属性槽位缺失；映射中的职责安排不是源结构化审批标志。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；审批属性槽位0/32。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 保留三个源审批键的原始值与类型，不将治理职责文字等同于审批标志。 |
| 具体修改建议 | source_snapshot逐节点保存approved_scope、independent_review_required、founder_approval_required三个原始JSON值；founder_approval_required原文件存在bool与string两种类型，必须保留类型且不得把"已验收历史"等字符串强制转成true。治理角色说明另存。 |
| 涉及文件及行号 | 现C:42–75；14审批属性表；WBS三个字段。目标C后续版本。 |
| 依赖关系 | A-08、A-09、A-10 |
| 是否需要创始人决定 | 否（源审批字段原样保留；不以治理职责替代）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核三个审批键逐值、逐类型一致，特别核对founder_approval_required的布尔/字符串差异；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 32/32节点三个审批键全部保留且等于源值，类型不变；机器校验0缺失、0类型错误；ChatGPT复核和创始人批准。 |
| 未完成时停止条件 | 审批字段缺失、布尔与字符串类型被统一、职责叙述覆盖源标志或源WBS变化时停止。 |

### A-07｜专项授权要求未结构化保留，暂停条件不能替代

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-07` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.3/A.4；14号§3.3、§3.5.7 |
| 关联WBS ID或治理文件 | 全部32个WBS节点permissions_required、founder_approval_required；可选founder_gate、external_prerequisites |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.1、§3.3、§3.5.7（第939–976行）<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— permissions_required、founder_approval_required及可选源字段<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第57–60行等暂停条件为文字性治理分类 |
| 具体问题描述 | 映射没有permissions_required的核心值及结构化founder_gate/external_prerequisites；32/32专项授权槽位为`NARRATIVE_ONLY_NOT_EQUIVALENT`。文字性“暂停条件”不能替代权限范围、创始人审批条件和外部前置。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；专项授权槽位32/32不具等价源值。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 逐节点保留权限范围、创始人审批条件及可选前置，全部与治理暂停条件分离。 |
| 具体修改建议 | source_snapshot逐节点保留permissions_required数组、founder_approval_required原值；对存在founder_gate（8节点）和external_prerequisites（6节点）的节点按源原样保存对象/数组；不得把pauses、职责、验收类型当授权。founder_approval_required只存一份、由第6和第7类共同引用，避免漂移。scope_decision另按A-11决定，不混入224项基线。 |
| 涉及文件及行号 | 现C:42–75、57–60；14专项授权表；WBS permissions_required等。目标C后续版本。 |
| 依赖关系 | A-08、A-09、A-10 |
| 是否需要创始人决定 | 否（源授权字段原样保留；scope_decision范围归A-11决定）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核逐节点权限、founder_approval_required及8/6个可选字段的原值、存在性和类型；确认暂停条件未被复制为结构化授权；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 32/32专项授权槽位由源结构化字段完整保留；founder_gate 8节点、external_prerequisites 6节点按源存在性一致；文字暂停条件不进入源授权字段；机器和人工复核通过后由创始人批准。 |
| 未完成时停止条件 | 任一权限/审批条件被改写或推断、暂停条件被当授权、可选字段被无故删改、founder_approval_required被重复存储导致漂移或源WBS变化时停止。 |

### A-08｜源值、治理解释和审查状态缺少分层与数据来源

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-08` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.5；14号§3.1/§3.5；G-09证据溯源要求 |
| 关联WBS ID或治理文件 | C现有9列映射表及全部32节点；A类七类字段 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.1字段口径、§3.5七类对照<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第24、32、35–75行；治理分类、职责、证据、暂停条件、映射状态同表<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 64种节点键；七类字段涉及14个唯一键 |
| 具体问题描述 | 现有映射把治理分类/职责/证据/暂停条件/映射状态放在同一表中，却没有保存源值，也没有独立来源层或逐字段溯源；使用人容易把治理类型、暂停条件、映射状态误当作WBS源值。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；无source_snapshot/provenance分区，无法机器证明“源值完整保留”。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 建立源值原文层、治理映射层、审查状态层、来源层四层结构，保证语义不混用、来源可追溯。 |
| 具体修改建议 | 后续C版本采用四层：①`source_snapshot`只存源WBS原文；②`governance_mapping`保留验收类型、职责、证据要求、暂停条件；③`review_status`保存PROVISIONAL/验证状态；④`provenance`记录源路径、WBS版本/schema、源文件SHA256、字段路径、快照版本和验证报告标识。字段使用命名空间；单源键`founder_approval_required`只存一次，类别6/7引用同一节点。任何治理字段不得写回源快照。 |
| 涉及文件及行号 | 现C:3–6、8、15、24、32、42–75、110–118；14§3.1；拟新增于C后续版本，本次不改。 |
| 依赖关系 | A-11、F-01、G-07、G-08、G-10 |
| 是否需要创始人决定 | 否（分层和溯源为技术性整改设计；源快照版本/文件命名由G-10决定，字段范围由A-11决定）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核四层结构、字段命名空间、来源字段完整性以及不存在用治理值覆盖源值的路径；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 后续C版本具有四层结构和完整provenance；source_snapshot只含源值；治理/审查字段无法混入；快照源SHA、字段路径、版本可解析；独立审查和创始人批准完成。 |
| 未完成时停止条件 | 无法区分源值与治理值、来源字段缺失、同一源键多处存储导致漂移、需要改变源WBS schema或无法保持只读时停止。 |

### A-09｜七类字段缺少完整、失败即停的机器校验

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-09` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.6；14号§3.2–3.5；旧08第41–67行 |
| 关联WBS ID或治理文件 | A-01至A-07；C现有verify工具边界；32×7=224个类别槽位 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.2机器结果、§3.4矩阵、§3.5七类对照<br>- `docs/governance/review_evidence/08_WBS_MAPPING_MACHINE_VERIFICATION.md`（EV-15；SHA256 `ef8fc1b5ae864e1e206e2aea77239ed5fa5adc7efdece3356226cd2c804227d1`）— 第41–67行旧核验仅ID/名称；七类NOT_EXECUTED<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 32节点七类源值 |
| 具体问题描述 | 旧机器工具只证明32个ID/名称匹配，七类字段未执行；目前没有针对224个类别槽位的完整validator、类型比对、负例测试和失败退出机制。不能用“未执行”或“ID/名称匹配”冒充源值完整。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；旧工具七类字段未执行；所需新validator及负例测试未交付。 |
| 当前证据状态 | STATIC_CHECKED；新validator实现和验证NOT_EXECUTED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 建立只读、逐节点、逐字段、失败即停并带负例证明的机器校验。 |
| 具体修改建议 | 未来新增独立validator：读取源WBS和后续C版本，不写源WBS；核对32 ID/名称及14个唯一源键，展开为32×7=224类别槽位；逐值比较类型、数组顺序、空数组、字符串原文、founder_approval_required bool/string以及可选8/6节点；检查治理值未被混入。任何缺失、额外、重复、类型错误、哈希不符、占位符、not-executed均非零退出。用临时副本对每个缺陷类别做负例测试，原文件不得作为负例写入目标。 |
| 涉及文件及行号 | 旧包`tools/verify_wbs_mapping.py`及08报告只读不改；新validator及报告为未来新文件，路径由G-10授权后确定；14§3.2–3.5为目标断言。 |
| 依赖关系 | A-08 |
| 是否需要创始人决定 | 否（验证边界已确定；具体实现不得触碰源数据）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核validator源码边界、运行命令、正例224/224结果、至少每类负例的失败证据和源WBS前后哈希；未复核不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 后续版本提供可复现只读命令；精确节点/类别槽位统计，七类字段全部32/32匹配；所有指定负例均非零退出；源WBS/清单哈希前后不变；ChatGPT复核和创始人批准。 |
| 未完成时停止条件 | validator需要写源文件、结果不能逐节点定位、负例未覆盖任一类、使用旧“NOT_EXECUTED”掩盖、哈希变化或需要新工具高权限时停止。 |

### A-10｜映射整改缺少可验证的源WBS只读保护与前后哈希控制

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-10` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.7；14号§3.6、§11.3 |
| 关联WBS ID或治理文件 | 源WBS、WBS原始清单、C后续版本、整改过程 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.6源WBS完整性、§11.3保护声明<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第24、108、118行禁止改变源WBS的文字<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 当前源WBS SHA256基线 |
| 具体问题描述 | 现有文字明确不得改变源WBS，但整改流程尚无可执行的基线冻结、只读访问、前后哈希断言和越界即停机制；只有声明不足以证明整改没有改源文件。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；保护规则有文本，整改护栏未定义/未执行。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 在不改变源WBS及原始清单的前提下修复映射，并用机器证据证明。 |
| 具体修改建议 | 整改实施前记录源WBS、原始清单、当前C及治理清单的SHA256；源WBS只读访问，任何写入工具禁用/不调用；仅生成后继映射文件。每阶段结束重新计算并对比，任何源哈希变化即停止并报告。校验结果写入整改报告，但不得改写历史来源文件。 |
| 涉及文件及行号 | 现C:24、108、118；14§3.6、§11–12；WBS及其清单；未来整改日志。目标仅C后续版本，源WBS不改。 |
| 依赖关系 | G-07、G-10 |
| 是否需要创始人决定 | 否（只读保护为既定边界；文件版本政策由G-10决定）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核基线/终点SHA、只读路径、工具权限、运行日志和任何差异仅落在后继C/证据文件；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 整改前后源WBS和原始清单哈希完全一致；无写入源WBS的记录；C修改以diff可核；源完整性校验退出0；ChatGPT复核+创始人批准。 |
| 未完成时停止条件 | 任一源哈希变化、文件被改写/移动/重命名、工具需要写源WBS、权限提升、或无法证明读路径隔离时立即停止。 |

### A-11｜源WBS复制范围与可选字段处置未获批准

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `A-11` |
| 所属类别 | A类｜WBS映射结构性缺陷 |
| 来源要求 | 任务A.1/A.4；14号§3.1、§3.6；本轮交叉核对 |
| 关联WBS ID或治理文件 | 全部32个节点；七类字段的14个唯一源键；scope_decision等额外源字段 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §3.1七类源键与可选字段；§3.6 8/6/15计数<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 64种节点键、14个七类唯一键、scope_decision出现于15节点<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第24行不改源值；第42–75行现有治理字段 |
| 具体问题描述 | 14号已明确七类字段及224项口径，但尚未得到治理确认：后续映射是否只要求这14个唯一键（founder_approval_required跨类引用），以及scope_decision（15节点）等额外源字段是否、如何保留。范围未定会导致漏抄或把未批准的字段扩张误报为完成。 |
| 问题分类判定 | `FOUNDER_DECISION_REQUIRED`｜需要创始人作出治理决定的问题 |
| 当前状态 | OPEN_POLICY_DECISION；七类224项口径可执行，但复制范围和scope_decision处置未获正式确认。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 由创始人确定源快照的最小必保留集、可选字段策略和scope_decision处置，既不漏七类，也不悄悄扩大。 |
| 具体修改建议 | 建议批准的最小范围：七类字段对应的14个唯一源键；一级项/工作包按层级分别必须带children_ids或parent；founder_gate、external_prerequisites在存在时原样保留；founder_approval_required只存一次，由审批属性/专项授权两类引用；224项为类别槽位统计。scope_decision先不纳入224，如需保留则作为独立`additional_source_context`逐字保存并单列，不影响七类验收计数。其他WBS元数据仍以源WBS为唯一出处。 |
| 涉及文件及行号 | 14:§3.1/§3.6；WBS全部节点；现C整个结构；后续C版本设计。 |
| 依赖关系 | 无（起点或政策决定项） |
| 是否需要创始人决定 | 是；需创始人确认复制范围、可选字段策略及scope_decision是否保留/如何计数。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核范围决策与14号224项口径一致、未漏字段/未重复统计，并复核scope_decision附加字段不污染七类验证。复核不影响必要治理决定。 |
| 创始人最终验收要求 | 是；由创始人明确决定范围与附加字段处置，再批准包含该决策的整改版本。 |
| 完成判定标准 | 有创始人签署的范围决定：14个唯一键的最小集合、可选字段规则、scope_decision处置和计数规则明确；后续C版本严格按决定设计，无未声明字段漏/扩。 |
| 未完成时停止条件 | 创始人未决定、范围与源字段实际不符、把额外字段计入224或遗漏必需键时停止；不得自行扩为“全部WBS字段已保留”。 |

## B类｜S0历史验收证据冲突（1项）

### B-01｜S0确认记载与原始JSON冲突且独立创始人凭证缺失

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `B-01` |
| 所属类别 | B类｜S0历史验收证据冲突 |
| 来源要求 | 任务B；14号§4 |
| 关联WBS ID或治理文件 | S0；docs/STAGE0_ENVIRONMENT_REPORT.md；logs/stage0/environment_evidence.json |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §4（第993–1058行）<br>- `docs/STAGE0_ENVIRONMENT_REPORT.md`（EV-07；SHA256 `77bec22fb92dd64d01e30e7f48fc3b8b33ba9b3d1eba811a0fac99617f566d07`）— 第7、144行；当前Git历史四版本<br>- `logs/stage0/environment_evidence.json`（EV-08；SHA256 `1bb1fa0b79806577782d776e903a026bf82d7fb5ad38fc5f6cb15e768f80bfea`）— 第8–10行；四相关提交中内容哈希恒定 |
| 具体问题描述 | 当前S0报告第7行记载用户于2026-12-23确认，原始环境JSON第10行仍为not_yet_confirmed，且JSON内容在初始及后续提交中哈希不变；未找到独立创始人原话/签名/确认记录。报告与原始记录冲突，独立确认未验证。 |
| 问题分类判定 | `UNVERIFIED_ISSUE`｜尚未验证的问题 |
| 当前状态 | CONFLICTED；独立创始人确认UNVERIFIED；历史文件保留只读。 |
| 当前证据状态 | UNVERIFIED（独立确认）；VERIFIED（文件存在、哈希与历史一致性） |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 以可追溯的创始人原始凭证补充证据链，同时完整保留原报告、原JSON和冲突记录，不擅自改判。 |
| 具体修改建议 | 禁止修改S0原报告与JSON。需要创始人提供：原始确认消息/签名或独立记录（作者、日期时间、渠道/记录ID、被确认对象S0及范围、验收意见、是否仅是后来回顾）；如没有同期原件，只能提交明确标注为回溯说明的签署声明，说明能证明和不能证明的内容，不得写成2026-12-23原文。按G-09建立收件、路径、版本、SHA256、完整性、独立复核记录；由ChatGPT审查证据链，创始人最终决定证据是否足以闭合冲突。若不足，保留CONFLICTED/UNVERIFIED并在后续治理版本记录为未解决限制，不得改历史结论。 |
| 涉及文件及行号 | S0报告7、144；S0 JSON8–10；14§4；原文件不得改；补证记录拟为后续独立文件，未创建。 |
| 依赖关系 | G-07、G-09 |
| 是否需要创始人决定 | 是；创始人提供证据/决定是否接受无法闭合的限制；任何状态改写均需创始人明确决定。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT独立审查证据来源、日期/作者/渠道、完整性、与报告/JSON/ Git时间线的一致性及补证记录；可判证据是否充分，不代替创始人验收。 |
| 创始人最终验收要求 | 是；创始人决定证据是否充分及如何记录历史状态；不得反写或覆盖原记录。 |
| 完成判定标准 | 证据链（或创始人明确限制决定）经ChatGPT审查、创始人最终确认；原报告/JSON哈希不变；新增记录明确保留历史冲突及结论依据；无擅自改判。 |
| 未完成时停止条件 | 无原始凭证且创始人未作限制决定；证据日期/作者/对象/范围不清；要求修改或覆盖原报告/JSON；需要伪装成同期确认；发现哈希变化时停止。 |

## C类｜P2D-S1历史验收证据缺失（1项）

### C-01｜P2D-S1正式验收记录缺失且后续状态缺少凭证链

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `C-01` |
| 所属类别 | C类｜P2D-S1历史验收证据缺失 |
| 来源要求 | 任务C；14号§5 |
| 关联WBS ID或治理文件 | P2D-S1；S1实施报告/验证JSON；S2-A引用；WBS历史状态字段 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §5（第1060–1094行）及检索范围<br>- `docs/review/AIC001_A5_D5_7_S1_ROLE_IMPLEMENTATION_01_20261230/AIC001_A5_D5_7_S1_IMPLEMENTATION_REPORT_20261230.md`（EV-09；SHA256 `acf2fca9f5f3c58becb3528ed3cf4ea1621683cd589bbee276742284451907f1`）— 第3、8、102行<br>- `docs/review/AIC001_A5_D5_7_S1_ROLE_IMPLEMENTATION_01_20261230/AIC001_A5_D5_7_S1_VERIFICATION_20261230.json`（EV-10；SHA256 `640c58bcaddd5b282a018c6afc74c83c2f5fb922cfe9872536c26b0ac50277a0`）— 第2行<br>- `docs/review/AIC001_A5_D5_7_S2_A_DATABASE_PERMISSION_ISOLATION_PREFLIGHT_01_20261230/AIC001_A5_D5_7_S2_A_STATE_DRIFT_VERIFICATION_20261230.md`（EV-11；SHA256 `70ba971a8ef91082279410e0d206dc52baa0f1adf591cb59452c5a9d102e9742`）— 第6、11行<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 第1180、1188、1189、1214行 |
| 具体问题描述 | P2D-S1实施报告与验证JSON均明确S1_IMPLEMENTED — PENDING FOUNDER ACCEPTANCE；未找到正式验收记录编号/文件/创始人原文。S2-A后续引用和WBS“历史已验收”字段无验收凭证指针，不能作为正式记录。 |
| 问题分类判定 | `UNVERIFIED_ISSUE`｜尚未验证的问题 |
| 当前状态 | UNVERIFIED；正式验收记录编号/文件/创始人原文NOT_FOUND；实施状态已确认。 |
| 当前证据状态 | UNVERIFIED（正式验收）；VERIFIED（实施报告/JSON状态文本） |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 系统检索并补充可追溯正式验收记录，严格区分实施完成与正式验收；在无记录时保持未验证及真实状态。 |
| 具体修改建议 | 保留S1实施报告/JSON只读，检索全部相关文件、日志、Git历史和正式验收目录并登记检索范围/方法/结果；正式记录须具有记录ID、日期、验收对象P2D-S1、范围、创始人身份/原始确认、验收意见和完整性哈希。不得用S1_IMPLEMENTED、S2-A概述、WBS当前状态或旧V1阶段1报告替代。若找到，按G-09摄入并独立复核、记录补证，不覆盖旧文件；若找不到，保持UNVERIFIED，并建立状态字段证据追溯规则：任何WBS当前状态/历史验收声明必须能指向记录ID/路径/SHA，否则在治理/审查版本中标记为证据缺口；不得改源WBS。创始人若要新验收历史实施，只能作出明确日期的新决定，不能写成找到原历史记录。 |
| 涉及文件及行号 | S1报告3、8、102；S1 JSON2；S2-A6、11；WBS 1180、1188、1189、1214；14§5；旧记录不得改。 |
| 依赖关系 | G-07、G-09 |
| 是否需要创始人决定 | 是；创始人决定是否提供/确认验收记录，或在无原件时另作新的验收/限制决定。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT独立审查检索覆盖、正式记录要素、与实施报告/WBS/后续引用的证据链；复核其是否足以证明正式验收，不替代创始人权限。 |
| 创始人最终验收要求 | 是；只有创始人能正式验收或作出新决定；本项不将S1_IMPLEMENTED改写成验收完成。 |
| 完成判定标准 | 要么有可追溯正式记录并被独立复核/创始人确认，补证记录明确；要么无记录结论及限制经创始人决定并记录，治理/审查版本明确标注WBS状态声明为证据缺口；原实施/JSON及S1历史证据哈希不变。 |
| 未完成时停止条件 | 发现新原始记录但来源/完整性不可验；需要DB/角色/service验证才可继续（本任务未授权）；要求修改WBS或旧报告；将后续概括/状态字段当验收记录时停止。 |

## D类｜D2历史决定来源缺口（1项）

### D-01｜D2决定内容有记录但创始人原始来源未独立核实

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `D-01` |
| 所属类别 | D类｜D2历史决定来源缺口 |
| 来源要求 | 任务D；14号§6 |
| 关联WBS ID或治理文件 | D2；S7-A5-D5-5；A5最终方案/决策记录；D5状态表；WBS D2引用 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §6（第1096–1128行）<br>- `docs/review/AIC001_A5_BASIC_LOGGING_HEALTH_PLAN_02_20261229/AIC001_A5_FINAL_PLAN_AND_FOUNDER_DECISION_RECORD_20261229.md`（EV-12；SHA256 `505706dd5fa9b0cc9a378a4634393f1056cd3b305311f6e90423d63460357dc7`）— 第4–6、64、66、72、102、108、117行<br>- `docs/review/AIC001_A5_BASIC_LOGGING_HEALTH_PLAN_02_20261229/AIC001_A5_D5_PACKAGE_STATUS_20261229.md`（EV-13；SHA256 `c3d1debdaaf327f0c73d01e7853fe308995de53265dc7cc6541c7e21df1707fd`）— 第4–5、15、19、23行<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 第1051–1052、1094–1102、1121、1946、2223–2228行 |
| 具体问题描述 | D2内容明确形成并记录：采用独立心跳文件、不新增DB表、不执行0004；文件第6行记载创始人正式决定D1–D4，但无独立创始人原始消息/签名，来源未独立核实。D5-5实施授权仍为NOT_AUTHORIZED、formally_accepted=false，顶层implementation_authorization=NOT_AUTHORIZED。 |
| 问题分类判定 | `UNVERIFIED_ISSUE`｜尚未验证的问题 |
| 当前状态 | 决定内容VERIFIED；创始人原始来源UNVERIFIED；D5-5实施授权NOT_GRANTED；历史不新增表/不执行0004保持保护。 |
| 当前证据状态 | UNVERIFIED（独立来源）；VERIFIED（D2记录内容与授权状态文本） |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 补齐D2创始人原始来源证据并固定“决定内容/文件记载/原始来源/实施授权”四层，防止把决定记录当实施授权。 |
| 具体修改建议 | 保留D2记录、D5状态表、WBS及历史决定不变。如需原始来源，由创始人提供原始决策消息/签名或标明回溯性质的签署说明，记录日期、范围D1–D4、D2及限制；按G-09固定路径、版本、SHA256和完整性。ChatGPT独立复核来源及与D2文本一致性；创始人决定来源是否闭合。若不足，保持来源UNVERIFIED，但D2内容仍按记录呈现。任何情况下不改变D5-5实施授权状态，不允许以本整改为由新增数据库表、执行0004、运行DB检查或改变schema；这些需要创始人另行专项授权。 |
| 涉及文件及行号 | D2记录4–6、64、66、72、102、108、117；D5状态4–5、15、19、23；WBS1051–1052、1094–1102、1121、1946、2223–2228；14§6。 |
| 依赖关系 | G-07、G-09 |
| 是否需要创始人决定 | 是；创始人提供原始来源或决定保留“来源未独立核实”的限制；不得以此授权D5-5。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核原始来源、四层区分、D2内容与D5-5未授权状态不混同；可核对记录，不代替创始人专项授权。 |
| 创始人最终验收要求 | 是；创始人确认来源及记录处置；如需改变D2或D5-5授权必须另行、明确、独立作出。 |
| 完成判定标准 | 要么原始来源经G-09登记并由ChatGPT独立复核、创始人确认；要么维持UNVERIFIED并记录来源缺口和限制；文件/JSON/WBS及授权状态哈希不变；D5-5仍未授权、无DB/0004操作。 |
| 未完成时停止条件 | 要求把D2记录等同D5-5授权；需要DB/schema/0004验证而没有新专项授权；来源信息不全或疑似伪造；要求修改历史记录、WBS状态或新增表时停止。 |

## E类｜治理文件A整改（3项）

### E-01｜A第四章正文18处仍使用5.x编号

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `E-01` |
| 所属类别 | E类｜治理文件A整改 |
| 来源要求 | 任务E.1/E.4；14号§7.1 |
| 关联WBS ID或治理文件 | A文件；B文件（独立机制） |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §7.1及18项标题表<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第152、156–358、367行<br>- `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第16–218行独立机制使用5.x |
| 具体问题描述 | A第152行为第四章标题，正文第156–358行却出现5.1–5.8及其子标题共18处；第367行随后进入第五章。编号与章结构冲突，容易引用错误。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；18处5.x标题位于第四章正文。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 采用最小内容修改的A1：仅将A第四章正文18个标题由5.x改为4.x，保持章序/正文结构。 |
| 具体修改建议 | 若创始人选择A1，保留第四/第五章标题及段落结构，逐行将18个标题前缀由5换为4（4.1–4.8及子标题）；不改B的5.x体系，不移动章节。先完成G-08术语与G-10版本规则的对应修改；以新版本/授权修改产生diff。对全A/B/C交叉引用做扫描并同步E-02/E-03/F-02。 |
| 涉及文件及行号 | A:152、156、158、171、183、193、205、227、229、241、252、259、277、304、306、314、332、354、358、367；B对应章节保持；后续A版本。 |
| 依赖关系 | G-08、G-10 |
| 是否需要创始人决定 | 是；创始人需在A1（重编号4.x，推荐）与A2（移为独立第五章、后续章后移）间选择。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核18处目标、未改动其他章号/正文、B仍5.x的章间映射、全部交叉引用更新且无孤立5.x章节引用。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 按批准的A1或A2完成A后续版本：A1下18处均为4.x且152–366区间无错误的5.x标题；章节结构、B文件保持5.x；E-02/E-03/F-02相应闭合；diff/校验记录可复核；独立审查和创始人批准。 |
| 未完成时停止条件 | 发现遗漏/新增的5.x标题、误改B、移动章节超出A1、与E-02/E-03/F-02冲突、源文件哈希变化或创始人未选方案时停止。 |

### E-02｜A第154行“两文件正文一致”表述在重编号后失效

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `E-02` |
| 所属类别 | E类｜治理文件A整改 |
| 来源要求 | 任务E.2；14号§7.1/§7.2 |
| 关联WBS ID或治理文件 | A第154行；B独立机制文件 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §7.1第154行建议<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第154行<br>- `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第3–11、16–223行 |
| 具体问题描述 | A第154行称其第四章完整整合B草案正文且内容与独立文件一致。若A采用A1改成4.x而B保持5.x，标题编号不再逐字一致，原表述会误导同步要求。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；与E-01关联，A1后“正文一致”表述不准确。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 保留“实质内容同源、后续同步”的含义，同时准确说明A/B编号不同及对应关系。 |
| 具体修改建议 | 在E-01完成后，将A第154行改为：实质内容整合自B；A按章号使用4.x，B保留5.x，编号不同但内容对应；后续修订须同步两个载体。不得删除同步要求，也不得声称标题/编号逐字一致。若A2采用，则按实际结构改写并重新映射。 |
| 涉及文件及行号 | A:154；B:16–223；A:15、468相关文件关系需随版本/链接同步。 |
| 依赖关系 | E-01 |
| 是否需要创始人决定 | 否（跟随E-01方案；最终版本需创始人批准）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核新表述与A1/B编号事实一致，未丢失同步义务、未声称不存在的逐字一致；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | A后续版本第154行准确区分实质内容同源与标题编号差异；与E-01选择一致；相关文件关系引用同步；独立审查和创始人批准。 |
| 未完成时停止条件 | 仍声称逐字一致、删除同步义务、A/B编号关系未经核实或与E-01方案冲突时停止。 |

### E-03｜A第382行错误引用不存在的7.2/7.3/7.4审查用途

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `E-03` |
| 所属类别 | E类｜治理文件A整改 |
| 来源要求 | 任务E.3；14号§7.2 |
| 关联WBS ID或治理文件 | A第382行；A第314、332、418–428行 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §7.2<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第382行；第314、332、418、420、424、428行 |
| 具体问题描述 | A第382行要求“阶段开始前完成7.2前置条件审查；按7.3关键节点及7.4风险节点”，但第七章第418–428行7.1/7.2/7.3是报告/证据管理，无7.4；审查节点/暂停规则实际在5.7.2/5.7.3（A1后4.7.2/4.7.3）。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；引用章节/用途均不匹配。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 把阶段前/中/末审查引用改为实际审查节点和暂停规则，并保持可执行。 |
| 具体修改建议 | 在E-01采用A1后，将A第382行改为单行建议文本：阶段开始前按4.7.3第1–2项及适用前置门禁提交独立审查；阶段内继续按4.7.3所列关键节点主动提交；触发4.7.2强制暂停情形时暂停并提交创始人/专项授权；阶段结束提交最终交付审查。若A2则按移位后编号重新核定。不得引用第七章7.2/7.3/7.4作为审查触发规则。 |
| 涉及文件及行号 | A:382；实际规则A:314、332（A1后4.7.2/4.7.3）；错误目标A:418–428；相关C:83按F-02处理。 |
| 依赖关系 | E-01 |
| 是否需要创始人决定 | 否（跟随E-01方案；如A2则编号重算）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核新引用逐项可解析、与4.7.2/4.7.3或A2等价章节一致、不再引用错误的第七章用途；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | A后续版本第382行只引用实际存在的审查/强制暂停章节；阶段前/中/末要求与规则内容一致；替代单行文本通过审查；独立审查和创始人批准。 |
| 未完成时停止条件 | 引用仍不存在或指向错误用途、A1/A2未定、编号与E-01不同步、或其他规则冲突时停止。 |

## F类｜治理文件C整改（2项）

### F-01｜C第114–115行仍保留SHA256占位符

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `F-01` |
| 所属类别 | F类｜治理文件C整改 |
| 来源要求 | 任务F.1/F.2；14号§7.3 |
| 关联WBS ID或治理文件 | C第18–19、114–115、118行；源WBS与原始清单 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §7.3及正确哈希<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第18–19、114–115、118行<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_UNIFIED_WBS.json`（EV-02；SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`）— 源WBS SHA已核验<br>- `docs/review/AIC001_FINAL_PLANNING_02_REVISION_02_20261231/AIC001_FINAL_PLANNING_02_REVISION_SHA256SUMS.txt`（EV-03；SHA256 `e29375c680dce7ef34b0c0ce7d9fb74da750174283436fde53b5bf22b8b883e1`）— 源清单SHA已核验 |
| 具体问题描述 | C顶部第18–19行已写正确源哈希，而第114–115行仍是`{wbs_sha}`、`{man_sha}`字面占位符；同一文件两处来源值不一致，降低完整性。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；2处占位符；顶部已有正确哈希。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 在所有后续有效C版本中统一源WBS与源清单SHA256，清除占位符且不改变PROVISIONAL状态。 |
| 具体修改建议 | 按14号和当前实测，将第114行替换为源WBS SHA256 `ed33382596ce109cb665eacf7ac6d58803869894181b12987f90f35a7de6d5fe`，第115行替换为原始清单SHA256 `e29375c680dce7ef34b0c0ce7d9fb74da750174283436fde53b5bf22b8b883e1`；核对顶部18–19与底部一致。任何后续映射版本仍必须保留头部PROVISIONAL/NOT AN APPROVED PROJECT BASELINE声明，不能因填哈希变成正式基线。 |
| 涉及文件及行号 | C:18–19、114–115、118；14§7.3；目标C后续版本当前行号需按G-10重定位。 |
| 依赖关系 | G-10 |
| 是否需要创始人决定 | 否（哈希为可复算事实；后续文件版本政策由G-10决定）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核两处占位符不再存在、顶部/底部哈希与源文件/清单一致、PROVISIONAL声明保留；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | 后续C版本无`{wbs_sha}`/`{man_sha}`占位符；顶部、底部及正文引用的源WBS/清单哈希一致且等于实测；PROVISIONAL/未批准状态保留；独立审查和创始人批准。 |
| 未完成时停止条件 | 哈希不匹配、占位符仍存在或新增、误改C为正式基线、源文件变化、需要改源WBS/清单时停止。 |

### F-02｜C第83行对B第5.7.3节的引用取决于跨文件编号决定

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `F-02` |
| 所属类别 | F类｜治理文件C整改 |
| 来源要求 | 任务F.3；14号§7.3联动提示 |
| 关联WBS ID或治理文件 | C第83行；B第192–212行；E-01/A1与潜在B重编号 |
| 原始证据路径及SHA256 | - `docs/governance/review_evidence/14_TARGETED_GAP_VERIFICATION.md`（EV-01；SHA256 `ac9c24b5354cb84f02542c1c4a0ba5c33a1384bb6d159873cdcf8e72a64e1434`）— §7.3联动提示<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第83行“交叉验收制度第5.7.3节”<br>- `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第192–212行第5.7.3节；第16–218行5.x体系 |
| 具体问题描述 | C第83行引用独立治理机制文件B第5.7.3节；A1只重编号A为4.x时该引用仍正确，但若治理方也重编号B，该引用将失效。现有制度未把该耦合登记为受控影响。 |
| 问题分类判定 | `FOUNDER_DECISION_REQUIRED`｜需要创始人作出治理决定的问题 |
| 当前状态 | OPEN_CONDITIONAL_IMPACT；引用目前指向B 5.7.3；A1下无需改，B重编号时须改。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 由创始人/治理明确B是否重编号，并使C引用指向批准版本的准确节号。 |
| 具体修改建议 | 建议维持B的5.x体系（与A1配套），C第83行保留对B 5.7.3的引用；若选择重编号B，则在C后续版本将同一引用更新到B新节号并记录版本映射。不得因A改4.x就把C对B的引用误改为A的4.7.3，除非治理明确引用对象改为A。该项不修改C现有文本，待决定后随授权版本处理。 |
| 涉及文件及行号 | C:83；B:192–212、218–223；A对应机制副本受影响于E-01；后续版本需重定位。 |
| 依赖关系 | E-01、G-10 |
| 是否需要创始人决定 | 是；明确B是否重编号；若重编号，指定新的目标节号。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核C引用目标存在、引用对象为B或经明确变更的载体、A/B编号映射一致且无悬空引用；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；创始人决定B编号政策并批准最终跨文件引用关系。 |
| 完成判定标准 | B编号政策有明确记录；C后续版本引用解析到批准版本的唯一目标节；若B未变，C:83正确保持5.7.3；若变，引用已同步；独立审查和创始人批准。 |
| 未完成时停止条件 | B编号未决定、引用悬空或指向错误文件/节、A1/E-01未闭合、或要求擅自改B编号时停止。 |

## G类｜此前审查遗留治理缺陷（11项）

### G-01｜ChatGPT审查结论与交付生命周期之间缺少可执行转换规则

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-01` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G1 |
| 关联WBS ID或治理文件 | B第5.4节；A第5.4节（A1后4.4） |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第89–117行五种审查结论/六种交付状态；第218–223行复核边界<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第231–258、360–363行镜像内容 |
| 具体问题描述 | B/A定义了五种审查结论和六种交付状态，也禁止自动等同；但没有列出谁在什么事件下允许改变delivery_state、REVIEW_PASSED由谁设置、REVISE/BLOCKED/NOT_ACCEPTED/CONDITIONALLY_ACCEPTED如何影响状态机、如何回退或无自动推进。仅靠箭头链不足以审计。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；状态名称有定义，转换事件/主体/凭证/禁止自动映射的矩阵缺失。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 把“ChatGPT结论”和“授权/交付状态”建成独立字段并加可审计的转换矩阵，防止把审查结论当验收。 |
| 具体修改建议 | 建议新增转换表，至少规定：chatgpt_review_verdict仅ChatGPT可作、Harness如实转录、PENDING不等于通过；任何人不得从verdict自动推delivery_state/founder_formal_acceptance；delivery_state转换需明确事件、授权依据、执行/记录主体、凭证和时间；只有创始人可授权AUTHORIZED或ACCEPTED_BY_FOUNDER；REVIEW_PASSED须有PASS/条件关闭、独立复核记录及创始人认可；REVISE/BLOCKED/NOT_ACCEPTED不产生验收，CONDITIONALLY_ACCEPTED在条件关闭并复核前不进入REVIEW_PASSED/ACCEPTED；回退/重开需留痕并关联原授权/新授权。具体由创始人批准的文本生效。 |
| 涉及文件及行号 | B:89–117、218–223；A:231–258、360–363（A1后4.4/4.8）；拟在B后续版本5.4.2/5.4.3增加转换矩阵并在A对应章节同步。 |
| 依赖关系 | E-01、E-02、E-03、G-07、G-08、G-10 |
| 是否需要创始人决定 | 是；批准状态转换主体、REVIEW_PASSED设置条件、重开/回退与条件接受规则。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核声明/转换矩阵覆盖所有五审查结论和六交付状态、无自动验收路径、每个转换有主体/证据/前提；复核不代替创始人验收。 |
| 创始人最终验收要求 | 是；创始人批准规则文本；不据此改变任何现有节点状态。 |
| 完成判定标准 | B/A后续版本包含完整转换表、字段说明、执行/记录主体与禁止自动映射；所有状态组合有唯一允许处理；无现有验收/授权被改写；ChatGPT复核与创始人批准。 |
| 未完成时停止条件 | 转换规则仍无法判定、允许verdict自动标验收、需改历史状态、缺少主体/证据或与G-04/G-06/G-07冲突时停止。 |

### G-02｜强制暂停缺少登记、处理、解除和恢复闭环

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-02` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G2 |
| 关联WBS ID或治理文件 | B第5.7.2节；A第5.7.2节（A1后4.7.2） |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第174–190行暂停触发和等待义务<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第314–330行镜像内容 |
| 具体问题描述 | 现有文本列出必须暂停的事项和等待批准要求，但没有暂停登记编号、范围、负责人、状态、处理时限、审查与创始人决定记录、解除批准与恢复验证、关闭条件；存在无法追踪何时恢复的风险。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；强制暂停触发已定义，登记/解除/恢复记录闭环缺失。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 建立不可绕过的暂停登记与解除/恢复闭环，确保只有明确授权和验证后才能恢复受影响工作。 |
| 具体修改建议 | 建议在B后续版本新增暂停登记模板，字段至少：pause_id、trigger_id/类型、来源、发现时间、WBS/范围、受影响操作、立即停止范围、证据、负责人、ChatGPT审查状态、创始人/专项决定ID、状态（REGISTERED/UNDER_REVIEW/DECISION_PENDING/RELEASED/RESUMED/CLOSED等，具体集由创始人确认）、解除条件、恢复前检查、实际恢复时间/范围、关闭证据。流程：发现即登记并暂停受影响范围→保存证据/评估→按需独立审查/创始人决定→记录解除批准→恢复前验证并记录→关闭复核。未经批准不得自动解除或扩大恢复范围；ChatGPT PASS不代替专项授权。 |
| 涉及文件及行号 | B:174–190；A:314–330；新增登记/状态表位置建议为B 5.7下追加节或附录，避免重排既有编号，具体由G-10/E-01决定；A同步。 |
| 依赖关系 | E-01、E-02、E-03、G-01、G-10 |
| 是否需要创始人决定 | 是；批准暂停状态集、解除/恢复主体、谁可记录解除和关闭条件。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核流程覆盖发现→登记→处理→决定→解除→恢复→关闭，无自动解除路径，PASS/自检不能替代专项授权，字段可审计。 |
| 创始人最终验收要求 | 是；创始人批准暂停治理规则及自己的解除/恢复决定权限；本项不触发任何现有暂停。 |
| 完成判定标准 | B/A后续版本有完整pause登记模板/状态机/角色和恢复前置；至少一个模拟案例（仅文档推演，不执行系统操作）可闭环；所有强制暂停触发映射到登记；ChatGPT复核+创始人批准。 |
| 未完成时停止条件 | 任何自动恢复/绕过专项授权路径、暂停范围不可界定、要求实际服务/DB暂停操作、与G-01冲突或缺登记字段时停止。 |

### G-03｜普通审查节点缺少统一登记机制

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-03` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G3 |
| 关联WBS ID或治理文件 | B第5.7.1节；A第5.7.1节；C审查类别表 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第166–172行普通审查义务<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第306–312行镜像 |
| 具体问题描述 | 普通审查节点允许其他独立工作继续，但现有文本没有统一review_id登记、触发依据、报告/证据入口、提交与审查时间、结论、条件、创始人决定、状态和与暂停登记关联，无法确认哪些节点在何时被审查/关闭。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；普通审查规则有，统一节点登记缺失。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 为普通审查节点建立唯一登记与可追溯状态，区分审查意见、交付状态和正式验收。 |
| 具体修改建议 | 建议增加普通审查登记（可与强制暂停登记分表，通过trigger/pause_id关联）：review_id、WBS/审查节点、触发类别（G-05/5.7.2）、发现/提交/转交日期、报告路径/版本/SHA256、证据清单、chatgpt_review_verdict、条件/复核、founder决定、delivery_state、关联pause_id、关闭依据。未登记不得声称已提交/已审查/已通过；登记不自动授权或验收。 |
| 涉及文件及行号 | B:166–172；A:306–312；C:80–95类别引用；新增模板位置/编号按G-10确定。 |
| 依赖关系 | E-01、E-02、E-03、G-01、G-07、G-10 |
| 是否需要创始人决定 | 是；批准普通审查登记状态、责任人及与审查/验收的边界。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核登记字段覆盖提交→审查→条件/复核→关闭，区分chatgpt verdict/delivery/founder，且未登记不得标通过；复核不代替验收。 |
| 创始人最终验收要求 | 是；创始人批准登记制度和仅用于记录的非授权效力。 |
| 完成判定标准 | B/A后续版本定义普通节点统一登记及字段、状态、关联；全部现有审查节点类别有引用规则；无任何“已通过/已验收”由登记自动产生；ChatGPT复核+创始人批准。 |
| 未完成时停止条件 | 登记与审查/验收混同、把登记本身当授权、遗漏普通/强制类型或无法与G-01/G-05映射时停止。 |

### G-04｜CONDITIONALLY_ACCEPTED条件跟踪和复核规则不结构化

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-04` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G4 |
| 关联WBS ID或治理文件 | B第5.4.1/5.8节；A对应章节 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第95–99、221行条件接受须列条件/限制/复核/到期解除<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第235–240、361行 |
| 具体问题描述 | CONDITIONALLY_ACCEPTED要求列明条件、限制、复核要求和到期/解除条件，但无条件ID、负责人、到期日、验证方法、复核证据、状态机、过期后果；无法保证条件被逐条关闭或过期触发暂停。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；条件接受原则有，条件台账和复核闭环缺失。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 建立条件接受台账和复核关卡，使条件未闭环前不会被视为无条件通过或进入验收。 |
| 具体修改建议 | 建议为每项条件分配condition_id，记录source review/条件原文、限制、验证标准、负责人、到期/触发条件、证据路径/SHA、状态（OPEN/EVIDENCE_SUBMITTED/VERIFIED/EXPIRED/CLOSED等待批）、复核人/日期、对delivery_state的影响、关联pause/review。所有条件必须逐条验证并复核后由创始人决定；条件未完成不进入REVIEW_PASSED/ACCEPTED_BY_FOUNDER；到期自动触发强制暂停登记（G-02）而非自动解除；不得用口头/隐含条件。 |
| 涉及文件及行号 | B:95–99、221；A:235–240、361；B 5.4/5.8、A对应4.4/4.8后续版本。 |
| 依赖关系 | E-01、E-02、E-03、G-01、G-07、G-10 |
| 是否需要创始人决定 | 是；批准条件状态集、到期/解除后果、复核及关闭权限。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核每条条件的可验证性、责任人/到期、独立复核证据、未闭环不得通过的规则及过期升级；复核不替代创始人验收。 |
| 创始人最终验收要求 | 是；创始人批准条件台账规则，并在条件闭环后作出正式验收决定。 |
| 完成判定标准 | B/A后续版本有逐条条件台账模板、状态转换、复核与到期联动；案例证明未完成条件不能被标记通过；无条件接受视为需整改，不进入验收；ChatGPT复核+创始人批准。 |
| 未完成时停止条件 | 条件无验证标准/负责人/期限、允许自动关闭或无依据视为通过、过期不处理、要求系统执行而未授权时停止。 |

### G-05｜普通审查节点发现重大风险时缺少明确升级为强制暂停的机制

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-05` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G5 |
| 关联WBS ID或治理文件 | B 5.7.1/5.7.2；A对应章节；C第40行A/B默认规则 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第166–190行普通/强制暂停区分<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第306–330行<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第40行“若触及专项/重大风险，按B处理” |
| 具体问题描述 | B 5.7.1普通节点允许继续不受影响的其他工作，但未规定发现DB/权限/生产/不可逆/重大安全/重大架构/关键依赖/范围外/预算等风险时如何立即升级、谁决定、如何衔接G-02登记。C第40行有临时A/B提示，但不是B的完整可执行升级流程。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；C有原则提示，B/A缺少从普通节点到强制暂停的升级步骤。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 让任一参与者在普通审查节点发现重大风险时可立即暂停受影响范围并登记升级，无需等待原普通节点流程结束。 |
| 具体修改建议 | 建议在B 5.7.1/5.7.2加入升级触发：出现B 5.7.2任一项/重大风险迹象时，立即按G-02登记pause、暂停受影响工作、保留证据并通知创始人/ChatGPT；由创始人/专项授权决定后续，不受“普通节点可继续其他工作”保护；初判A/B不一致时从高（B）处理；普通节点review记录转关联pause_id并可重分类，未经批准不得降级/恢复；不影响范围外独立工作但需记录隔离。 |
| 涉及文件及行号 | B:166–190；A:306–330；C:40（C为临时规则，未来同步）；B/A 5.7后续版本。 |
| 依赖关系 | E-01、E-02、E-03、G-01、G-02、G-10 |
| 是否需要创始人决定 | 是；批准升级触发、从高处理、降级/恢复权限及通知时限。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核触发映射覆盖5.7.2所有风险、普通节点不能绕过高风险、升级登记/通知/恢复与G-02闭环一致；复核不替代专项授权。 |
| 创始人最终验收要求 | 是；创始人批准升级机制，保留专项/重大风险决定权。 |
| 完成判定标准 | B/A后续版本有明确触发清单/立即动作/登记关联/通知与不得降级规则；C第40原则与升级规则一致（C按F/G10同步）；案例覆盖普通→暂停和误判从高；独立审查和创始人批准。 |
| 未完成时停止条件 | 重大风险仍可按普通流程继续受影响工作、升级无登记/无通知、Harness自行降级解除、与G-02冲突时停止。 |

### G-06｜工作包验收与一级管理交付项正式验收关系需创始人裁定

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-06` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G6；术语证据A/B/C |
| 关联WBS ID或治理文件 | B 5.4.2；A 5.4.2；C第84行“子包按其原父级验收”；WBS 9个一级项/23个工作包 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第107–110行仅述一级交付项创始人验收<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第247、250行<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第28–29、84行；第84行子包按原父级验收 |
| 具体问题描述 | 现有文本明确只有创始人能正式验收“一级交付项”，但未明确工作包能否被单独正式验收、由谁作出、是否可计入进度、与父级正式验收的聚合/例外关系。C“子包按其原父级验收”是临时映射规则，不是完整验收权限制度。 |
| 问题分类判定 | `FOUNDER_DECISION_REQUIRED`｜需要创始人作出治理决定的问题 |
| 当前状态 | OPEN_POLICY_DECISION；工作包层级/验收权限/聚合关系未获正式制度确认。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 由创始人明确验收层级：正式进度只按一级管理交付项计算，并说明工作包验收的权限、记录和证据关系。 |
| 具体修改建议 | 建议方案：正式完成进度仅以9个一级管理交付项中创始人正式验收者为口径；工作包可记录实施完成/独立审查结论/创始人专项验收（如创始人明确授予），但不自动等于父级正式验收、不单独增加正式进度百分比；父级正式验收须按源WBS验收标准核齐适用工作包证据，例外/未完成项由创始人明确列出并决定。任何工作包正式验收须单独可追溯，不改变历史已验证状态。最终规则由创始人决定。 |
| 涉及文件及行号 | B:101–110；A:241–250；C:28–29、84；WBS 32节点结构；建议写入B 5.4.2/A对应章节。 |
| 依赖关系 | E-01、G-08、G-10 |
| 是否需要创始人决定 | 是；需创始人决定工作包验收主体/形式、是否单列、父级聚合条件和进度计数。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核分层口径符合源WBS、仅创始人正式验收、工作包不自动滚升父项、例外/未验证项透明；复核不代替创始人决定。 |
| 创始人最终验收要求 | 是；创始人作出层级验收政策决定并批准规则文本；不改变既有验收。 |
| 完成判定标准 | 创始人明确工作包/一级项验收关系；B/A文本可操作，进度计算只计创始人正式验收的一级项，工作包记录不被误读为父级通过，历史状态不变；ChatGPT复核+创始人批准。 |
| 未完成时停止条件 | 工作包记录自动触发父级验收/进度、混淆审查与验收、无创始人决定、或需要改写历史验收时停止。 |

### G-07｜证据状态六码缺少正式定义和与四类描述的映射

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-07` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G7 |
| 关联WBS ID或治理文件 | B 5.6；A 5.6及7.2 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第156–160行四类证据描述<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第296–300、424–426行两处四类描述 |
| 具体问题描述 | B/A目前使用“实际执行并验证/静态检查/推断/尚未验证”四类描述，未定义要求的VERIFIED、STATIC_CHECKED、INFERRED、UNVERIFIED、NOT_EXECUTED、N/A六码及适用边界；UNVERIFIED（证据不足）与NOT_EXECUTED（未做）易混，N/A无规则。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；六码未定义，四类描述不能覆盖UNVERIFIED/NOT_EXECUTED/N/A区分。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 正式定义六种证据状态，逐条声明适用条件、禁止用法和与PASS/FAIL/验收的分离。 |
| 具体修改建议 | 建议定义：VERIFIED=对可直接观察的文件/记录字段或已执行测试有可复现方法与实际输出；STATIC_CHECKED=只做文件/结构静态阅读，不外推运行行为；INFERRED=由证据推理且必须写假设/不确定项；UNVERIFIED=证据不足无法确认或否认，不等于假；NOT_EXECUTED=应做的验证尚未做，不等于失败/通过；N/A=确实不适用且须写理由/依据。每条重要主张只给一个主要证据状态；PASS/FAIL是测试结果而非证据状态；任何证据状态不替代ChatGPT意见/创始人验收。将旧四类按规则映射，保留历史报告原词不追溯改写。 |
| 涉及文件及行号 | B:156–160；A:296–300、424–426；建议B 5.6和A第四章/7.2同步，历史报告不改。 |
| 依赖关系 | E-01、E-02、E-03、G-10 |
| 是否需要创始人决定 | 是；批准六码定义、旧四类映射和新报告适用时点。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核六码定义互斥/可操作、UNVERIFIED与NOT_EXECUTED不混、N/A不被滥用、与PASS/FAIL/验收分离及旧文映射合理。 |
| 创始人最终验收要求 | 是；创始人批准术语和适用规则；历史标签保留。 |
| 完成判定标准 | B/A后续版本含六码定义、条件/示例/禁用规则及旧四类映射；历史报告不改；新报告按批准版本使用；ChatGPT复核和创始人批准。 |
| 未完成时停止条件 | 把UNVERIFIED当false、把NOT_EXECUTED当PASS、用N/A掩盖缺口、把证据状态当验收、或与G-01/G-04冲突时停止。 |

### G-08｜“一级管理交付项”“一级阶段”“一级交付项”等术语不统一

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-08` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G8；术语交叉核对 |
| 关联WBS ID或治理文件 | A、B、C；9个一级管理交付项和S0–S7阶段、DOC0 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第41、47、92、95、247、250、337、422行<br>- `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第107、110、197行<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第28、82行 |
| 具体问题描述 | A第41/92/95行、C第28行使用“一级管理交付项”，B第107/110行和A第247/250行使用未限定的“一级交付项”；B第197、A第337、C第82行称“每个一级阶段”却把DOC0列入，DOC0不是S0–S7意义上的阶段。术语不统一会误导验收对象、进度和审查范围。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；标准词/阶段词/工作包词混用；C第82行与DOC0范围不一致。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `LOW`（低） |
| 整改目标 | 建立并应用统一术语：一级管理交付项=9个（S0–S7+DOC0）；阶段仅指S0–S7中的阶段；工作包=23个子节点。 |
| 具体修改建议 | 建议在B/A增加定义表，统一使用“一级管理交付项”（S0–S7、DOC0），不再用无限定“一级交付项”；涉及9项的审查/报告/进度表述统一；将B197/A337/C82等“每个一级阶段”在包含DOC0时改为“每个一级管理交付项”；A47/A422按页面语义改为“一级管理交付项/阶段/工作包”。历史报告与旧归档不改，未来版本用统一表和新词并保留旧词映射。 |
| 涉及文件及行号 | A:41、47、92、95、247、250、337、422；B:107、110、197；C:28、82；建议A/B/C后续版本及新文件。 |
| 依赖关系 | G-10 |
| 是否需要创始人决定 | 是；创始人确认“一级管理交付项”为标准术语及阶段/工作包定义。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核术语定义、9项/32节点计数、S0–S7+DOC0分类、旧词替换清单与历史文本保留；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；创始人批准标准术语。 |
| 完成判定标准 | A/B/C后续版本采用统一术语及定义表；所有已列位置核对；不再把DOC0称一级阶段；9/23/32计数一致；历史记录不改；ChatGPT复核和创始人批准。 |
| 未完成时停止条件 | 新词与WBS结构/节点计数冲突、DOC0被降级或增成阶段、历史被改写、或在G-06验收政策前擅定层级时停止。 |

### G-09｜创始人转交证据缺少版本、路径、哈希和可追溯接收规则

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-09` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G9 |
| 关联WBS ID或治理文件 | B 5.2第六条、5.3第三步；A对应条款；证据输入流程 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第60、75–77行创始人转交证据<br>- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第200、215–217行；第432–434行留存要求 |
| 具体问题描述 | 现有文本说ChatGPT不能直接访问环境时由创始人转交报告/代码/日志/测试证据，但未规定转交清单、版本/路径/SHA256、原始/复制区别、渠道与消息引用、接收人/时间、完整性校验、保管位置、保密/脱敏及缺失元数据处理，导致证据可追溯性不足。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED；转交职责有，证据接收/版本/哈希/追溯标准缺失。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `HIGH`（高） |
| 整改目标 | 建立创始人转交证据的收件、标识、完整性、版本和访问边界规则，使独立审查可重现其所见内容。 |
| 具体修改建议 | 建议新增transfer manifest：transfer_id、提交方/接收方、渠道及消息引用、时间、原文件/版本/commit、路径、字节/行数/SHA256、证据类别与状态（G-07）、是否原始/派生/脱敏/截图、范围、缺失项、验证命令/结果、保管位置、关联review_id。证据副本字节保存并只读，若脱敏/转换须保留原件哈希、转换方法及限制；不允许静默修改/覆盖，版本新增；缺失来源/版本/哈希标UNVERIFIED或NOT_EXECUTED。创始人转交不自动使证据为真或通过，ChatGPT不得声称访问未访问环境。 |
| 涉及文件及行号 | B:60、75–77；A:200、215–217、432–434；建议B 5.2/5.3/5.6与A对应章节新增附录或条款。 |
| 依赖关系 | E-01、E-02、E-03、G-10 |
| 是否需要创始人决定 | 是；批准接收字段、谁保存、证据副本/脱敏与消息引用规则。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核转交清单包含来源/版本/路径/SHA/时间/范围/转换限制，独立审查可复现提交物；复核不将被转交材料自动视为已证实。 |
| 创始人最终验收要求 | 是；创始人批准证据转交治理规则；不改变历史验收或独立审查权限。 |
| 完成判定标准 | B/A后续版本有transfer manifest字段/流程/样例；每个转交证据可定位、校验和版本化；转换/脱敏/缺失有说明；ChatGPT复核+创始人批准。 |
| 未完成时停止条件 | 来源/版本/哈希不可追踪、允许静默覆盖证据、需要读取未授权敏感数据/环境、或把转交/哈希当真实性/验收证明时停止。 |

### G-10｜文件身份、命名、编号、路径和版本关系缺少统一规则

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-10` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 此前审查G10 |
| 关联WBS ID或治理文件 | A/B/C及既有治理目录；未来后继版本与证据文件 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.0.md`（EV-04；SHA256 `e495581da60f1f2890a309207a82acc215dadc680b05a01d421d8edd6d943194`）— 第3–15、462–470行文档ID/版本/关系<br>- `docs/governance/AIC-001_INDEPENDENT_CROSS_REVIEW_AND_TRI_PARTY_QUALITY_GOVERNANCE_V1.0.md`（EV-05；SHA256 `95c5433db2335c05298317b903f401d9c640871ef407913fcb303252349f15f5`）— 第3–11行<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第8–15行<br>- `docs/PROJECT_MASTER_PLAN.md`（EV-24；SHA256 `75c298372bd17e16b037f035c1b00f64e3bab048abef10e053c7c41ca1fbc7bc`）— 旧V2.0与当前版本关系 |
| 具体问题描述 | A文档ID为`AIC-001-PROJECT-DEVELOPMENT-MASTER-PLAN-DRAFT-V1.0`、B为`AIC-001-CROSS-REVIEW-GOV-DRAFT-V1.0`、C为`AIC-001-CROSS-REVIEW-WBS-MAPPING-PROVISIONAL-V1.0`；文件名带版本/状态但缺统一规则，未明确稳定series ID、exact document_id、版本递增、后继文件路径、状态与文件名关系、旧版保留/替代和引用方式。未来整改/新增文件可能产生同名不同版或无法追踪。 |
| 问题分类判定 | `FOUNDER_DECISION_REQUIRED`｜需要创始人作出治理决定的问题 |
| 当前状态 | OPEN_POLICY_DECISION；当前身份字段存在，但跨文件统一命名/版本/替代规则及后继路径未确定。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 确立文档身份和版本治理规则，使未来整改可追溯、不覆盖历史、引用稳定。 |
| 具体修改建议 | 建议规则：文档series_id稳定；每个内容版本有唯一document_id、文件名、路径、版本、状态、前置版本与后继、日期、批准/生效信息；后继默认新建版本文件并保留旧版，不用同名覆盖历史；文件名/标题/元数据/状态一致；一个版本只对应一个哈希；引用至少用series_id+version+section，行号仅辅助；被替代关系明确、不得复用ID/路径/版本；历史文件不改名。对A/B/C后续文件建议分别新建V1.1后继（候选路径），但最终由创始人批准；G-10决定前不创建。 |
| 涉及文件及行号 | A:3–15、462–470；B:3–11；C:8–15；整个治理目录/后续证据与工具文件。 |
| 依赖关系 | 无（起点或政策决定项） |
| 是否需要创始人决定 | 是；批准文件命名、版本/状态、是否以新版本文件继承、稳定ID与路径规则。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核规则可唯一标识每个版本、保留历史、防止命名/状态冲突，且不回溯改名；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；创始人批准文件身份/命名/版本政策及后继路径。 |
| 完成判定标准 | B/A后续版本含身份/版本规则和映射表（或可审查附件）；现A/B/C及旧V2.0历史身份有登记；未来版本命名/引用一致且无覆盖；ChatGPT复核+创始人批准。 |
| 未完成时停止条件 | 规则允许覆盖历史、版本/状态矛盾、路径/ID复用、要求改名既有文件、或与G-11/E/F冲突未解时停止。 |

### G-11｜内部质量自检对审查类别的计数与C原文不一致

| 统一字段 | 内容 |
|---|---|
| 唯一缺陷编号 | `G-11` |
| 所属类别 | G类｜此前审查遗留治理缺陷 |
| 来源要求 | 本轮交叉核对新发现；旧08第82行曾提示口径需复核 |
| 关联WBS ID或治理文件 | 治理质量自检报告Q；C第81–95行；旧08第82行 |
| 原始证据路径及SHA256 | - `docs/governance/AIC-001_CROSS_REVIEW_GOVERNANCE_QUALITY_CHECK_REPORT_V1.0.md`（EV-16；SHA256 `3a2c865b3886eb51801e87829a40fa5506a5a29e937b04e7a96393a2a72788e7`）— 第34–35、55–56行（14个有独立WBS节点、1个无）<br>- `docs/governance/review_evidence/08_WBS_MAPPING_MACHINE_VERIFICATION.md`（EV-15；SHA256 `ef8fc1b5ae864e1e206e2aea77239ed5fa5adc7efdece3356226cd2c804227d1`）— 第82行提示分类计数口径需复核<br>- `docs/governance/AIC-001_CROSS_REVIEW_WBS_MAPPING_PROVISIONAL_V1.0.md`（EV-06；SHA256 `d5ef45f7af18d57565f2742fec5c0d13f1bd1e098ac1da037403c506d63d4035`）— 第81、95行：类别1明确非WBS、类别15明确非独立节点 |
| 具体问题描述 | Q报告第55–56行称“有独立WBS节点的类别14、无独立1”，但未定义“有独立节点”的计数规则：C第81行类别1自称非WBS节点，第95行类别15称非独立/跨节点；类别2–14共13类各引用至少一个真实WBS节点，类别15虽含范围ID字面串但无专用节点。旧08第82行已记录“含至少一个源ID字面串的类别行14（2–15）”并明确提示这不等于14类各有独立/专用节点。Q把不同口径混为一个未经定义的“14/1”，尚未正式纠正。 |
| 问题分类判定 | `CONFIRMED_DEFECT`｜已确认缺陷/设计缺口 |
| 当前状态 | OPEN_CONFIRMED（新发现）；Q报告计数与C原文不一致；C本身未改。 |
| 当前证据状态 | STATIC_CHECKED |
| 风险等级 | `MEDIUM`（中） |
| 整改目标 | 更正自检报告的分类计数/表述，避免把字面ID覆盖误报为“独立WBS节点类别”。 |
| 具体修改建议 | 建议在Q后续版本或独立更正说明（不改原Q V1.0）中删除无限定的“有独立节点14/无独立1”，改为分列并定义口径：①类别总数15、全部列入映射；②类别1为规划基线非WBS节点；③类别15为跨9项/DOC0和DOC0-W的最终验收范围，无独立/专用节点；④按C原文，类别2–14共13类各自引用至少一个真实WBS节点；⑤旧08的机器口径是“含至少一个源ID字面串的类别行14（2–15）”，这一数字不等于13，也不证明14类各有独立/专用节点；⑥32个WBS节点全部有映射行，保留15/15覆盖与32/32节点映射结论。若治理方要新设“独立/专用节点”计数，须先给唯一定义。 |
| 涉及文件及行号 | Q:34–35、55–56；C:81、95及2–14类；旧08:82（只读历史）；建议Q后续版本/更正说明，C无需只为该计数改动。 |
| 依赖关系 | G-08、G-10 |
| 是否需要创始人决定 | 否（计数更正为事实性修正；最终文本仍须创始人批准）。 |
| 是否需要专项授权 | 否（无DB、权限/角色/认证/HBA、服务、生产、预算或源码变更；未来治理文件或映射修改仍须另行取得整改实施授权） |
| ChatGPT复核要求 | ChatGPT复核计数分母、逐类映射、C第1/15类原文及Q更正结果；确认不再宣称14类有独立节点；复核通过前不关闭。 |
| 创始人最终验收要求 | 是；整改稿须先经ChatGPT独立审查，再由创始人正式批准/验收，不得由本任务或本方案自动生效。 |
| 完成判定标准 | Q后续版本或更正说明分别列出并定义：15类总覆盖、类别1/15无独立专用节点、2–14类引用真实节点、含字面ID类别行14与“独立节点类别”的区分；不再无定义地宣称“14类有独立WBS节点”；保留15/15覆盖与32/32节点映射；Q旧版不改；结论与C/旧08一致；ChatGPT复核和创始人批准。 |
| 未完成时停止条件 | 仍将类别15/1算作“有独立节点”、未定义计数口径、要求回改C历史引用、或与G-08术语决定冲突时停止。 |

## 四、任务逐项覆盖矩阵

| 任务要求 | 对应缺陷/设计ID |
|---|---|
| A1 源WBS七类字段值如何在映射中完整保留 | A-01～A-08、A-11；Plan §A、§A.7 32节点表 |
| A2 父子层级及节点依赖建立可核验映射 | A-01、A-02 |
| A3 验收标准、工时、状态、审批属性分别映射 | A-03、A-04、A-05、A-06 |
| A4 专项授权要求、权限范围、创始人审批条件 | A-07、A-11、A-08 |
| A5 区分源WBS原始值、治理解释字段、审查状态字段 | A-05、A-08、A-09 |
| A6 机器校验证明完整、准确、无遗漏 | A-08、A-09、A-10 |
| A7 保证源WBS只读，不因映射整改修改 | A-10；Plan §A.8 |
| 32节点逐项核对方案（不得仅原则说明） | Plan §A.7 的32节点核对表及A-01～A-07逐值断言 |
| B 保留S0报告/JSON、冲突分类、补创始人原件、独立复核、未闭合禁改 | B-01；Plan §B |
| C 检索/补充正式记录、实施与验收区分、WBS状态证据追溯、无记录处理 | C-01；Plan §C |
| D 四项事实分开、保护不新增表/不执行0004、不把决定当D5-5授权 | D-01；Plan §D |
| E A章4的18处编号、第154行、第382行、A1最小修改、受影响交叉引用 | E-01、E-02、E-03；Plan §E；Impact §四 |
| F C第114–115哈希、统一、第83行引用、修改后PROVISIONAL、防误认基线 | F-01、F-02、A-10；Plan §F |
| G1 ChatGPT审查状态与交付生命周期转换 | G-01 |
| G2 强制暂停登记/处理/解除/恢复闭环 | G-02 |
| G3 普通审查节点统一登记 | G-03 |
| G4 CONDITIONALLY_ACCEPTED条件跟踪和复核 | G-04 |
| G5 普通节点重大风险升级 | G-05 |
| G6 工作包验收与一级管理交付项正式验收关系 | G-06 |
| G7 证据六码适用规则 | G-07 |
| G8 一级管理交付项术语统一 | G-08 |
| G9 创始人转交证据的版本/路径/哈希/追溯 | G-09 |
| G10 文件身份、命名、编号、路径、版本关系 | G-10 |
| 本轮新发现：内部自检的审查类别计数矛盾 | G-11（旧08第82行曾提示；不计入原G1–G10数量） |

## 五、排除在本次30项缺陷之外的历史/范围事项（EX前缀）

| 排除ID | 事项 | 当前判定 | 排除理由 | 保护/处置 |
|---|---|---|---|---|
| `EX-01` | 旧V1阶段1–4与当前WBS S1自动映射确认 | `UNVERIFIED_HISTORICAL` | 任务C明确对象是P2D-S1；旧V1阶段报告和阶段映射属于既存历史证据，不能自动等同或新造确认。 | 保持历史记录与既有未验证说明；不纳入本30项缺陷；如创始人另立范围再处理。 |
| `EX-02` | 旧阶段1–3独立创始人确认原始件缺失 | `UNVERIFIED_HISTORICAL` | 旧07报告已记录；本轮必需专项为S0；旧阶段1–3未列A–G必办清单。 | 保持旧07的UNVERIFIED；不推定、不补造、不改变验收；不纳入本次整改计数。 |
| `EX-03` | S2-3正式验收与一次性授权已消耗 | `FOUND_HISTORICAL` | 旧07有明确记录和事务证据；不属于本次缺口。 | 保留原记录；不重开、不重复要求验收、不重新消耗授权；本方案不改。 |
| `EX-04` | 实际D5-5/D5/D6数据库、权限、服务或实施工作 | `OUT_OF_SCOPE_IMPLEMENTATION` | D2整改只补来源/记录，不授权实施；本任务的授权范围无任何DB/SQL/角色/服务/生产操作。 | 保持D5-5未授权、不新增表、不执行0004；如需实施另按专项授权。 |
| `EX-05` | WBS整体重估、权重、范围增删或阶段推进 | `OUT_OF_SCOPE_PROJECT` | 源WBS只读；本任务只整改映射保真和治理文件方案，不评估WBS范围/权重/验收状态。 | WBS源文件不改；后续任何WBS变更需独立授权。 |

>- EX项不是缺陷编号，不计入30项总数，也不得重新包装为本任务整改成果。

## 六、是否需要创始人决定/专项授权/独立复核的汇总

- **需额外创始人决定（16项）：** `A-11`、`B-01`、`C-01`、`D-01`、`E-01`、`F-02`、`G-01`、`G-02`、`G-03`、`G-04`、`G-05`、`G-06`、`G-07`、`G-08`、`G-09`、`G-10`。
- **仅需最终批准，不需额外政策决定（14项）：** 其余14项；最终版本仍须在ChatGPT独立审查后由创始人批准。
- **需要技术专项授权：** 30项均为0项。A–G整改不请求DB/SQL/迁移、权限/角色/认证/HBA、服务、生产、预算或源码操作。任何未来治理文件、映射或证据记录的修改，仍须在ChatGPT独立审查后取得单独的整改实施授权，不得由本方案或创始人恢复开发授权自动推定。
- **ChatGPT复核：** 全部30项均需独立审查其整改文稿/证据；ChatGPT不代替创始人决定/验收。
- **创始人最终验收：** 全部30项均需在完成条件满足后由创始人正式批准/接受；不因本方案完成而自动关闭。

## 七、结论

- 已识别并按统一字段登记 **30项** 整改事项；A–G全部必办类别均有唯一编号；G1–G10全部纳入，额外发现G-11。
- 其中已确认缺陷/设计缺口 **23项**、尚未验证 **3项**、需创始人先决定 **4项**；不可把后两类计入“已确认缺陷”。
- 当前未执行任何整改，所有整改为拟议；不得把本登记表当作实施授权、实际修复、审查通过或验收结论。

**任务结论：`REMEDIATION_PLAN_COMPLETED`。**

**最终状态：`REMEDIATION_PLAN_COMPLETED — PENDING CHATGPT INDEPENDENT REVIEW AND FOUNDER DECISION`。**

