# AIC-001｜技术与自动化中心 T1 验收申请

- 申请 ID：`AIC001-TECH-CENTER-T1-ACCEPTANCE-APPLICATION-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 申请状态：**T1_IMPLEMENTATION_SUBMITTED — AWAITING_CHATGPT_INDEPENDENT_REVIEW — AWAITING_FOUNDER_T1_ACCEPTANCE**
- 当前阶段状态：**T1_NOT_ACCEPTED；T2_NOT_STARTED；S5_PAUSED；AUTO_TASK_PAUSED**
- 依据：创始人 T1 指令 §五、§六；T0 审查通过并授权进入 T1。

## 一、申请事项

请对 AIC-001 技术与自动化中心 T1 进行 **ChatGPT 独立审查**；审查通过后，由创始人正式确认 T1 是否通过。

- 本申请仅请求 T1 验收，不请求批准 T2。
- T1 验收通过后，仍需按阶段门另行提交/激活 T2 专项（TC-APR-01～05 等）。
- 本申请不构成 T1 自动通过、不构成技术中心整体验收、不构成 S5 恢复申请。

## 二、T1 交付物清单（对应创始人 §五 11 项）

| 序号 | 要求 | 已提交交付物 |
|---:|---|---|
| 1 | 技术中心组织章程和职责说明 | [组织章程](./AIC001_TECH_CENTER_T1_ORGANIZATION_CHARTER_20270102.md) |
| 2 | 六大技术职责×八大业务部门服务矩阵 | [服务矩阵与 RACI](./AIC001_TECH_CENTER_T1_SERVICE_MATRIX_AND_RACI_20270102.md) §二 |
| 3 | 完整 RACI 责任矩阵 | 同上 §三；18 行 RACI（12 流程 + 6 技术职责），每行唯一 A；机器策略见 `backend/src/ai_company/services/technology_center.py` |
| 4 | 技术服务目录和需求受理/分配/反馈机制 | [服务目录与复用方案](./AIC001_TECH_CENTER_T1_SERVICE_CATALOG_AND_REUSE_PLAN_20270102.md)；代码实现见 `manager.py`/`professional.py`/`schemas/manager.py` |
| 5 | Task/TaskLog/Workflow/Output/Approval 复用方案 | 同上 §三 |
| 6 | 工具权限、隔离、审计和拒绝机制设计 | [工具权限与隔离设计](./AIC001_TECH_CENTER_T1_TOOL_PERMISSION_AND_ISOLATION_DESIGN_20270102.md) |
| 7 | 源码基线及 SHA256 核验记录 | [基线报告](../AIC001_TECH_CENTER_T1_SOURCE_BASELINE_01_20270102/AIC001_TECH_CENTER_T1_SOURCE_BASELINE_REPORT_20270102.md)、[基线清单](../AIC001_TECH_CENTER_T1_SOURCE_BASELINE_01_20270102/AIC001_TECH_CENTER_T1_SOURCE_BASELINE_MANIFEST_20270102.json)、[基线 SHA256](../AIC001_TECH_CENTER_T1_SOURCE_BASELINE_01_20270102/AIC001_TECH_CENTER_T1_SOURCE_BASELINE_SHA256SUMS_20270102.txt) |
| 8 | T2 人工审批机制设计 | [T2 最小人工审批设计](./AIC001_TECH_CENTER_T1_T2_HUMAN_APPROVAL_DESIGN_20270102.md) |
| 9 | T1 测试报告、测试日志、JUnit 和必要源码差异 | [T1 实施与测试报告](./AIC001_TECH_CENTER_T1_IMPLEMENTATION_AND_TEST_REPORT_20270102.md)、[JUnit](./AIC001_TECH_CENTER_T1_TARGETED_JUNIT_20270102.xml)、[测试日志](./AIC001_TECH_CENTER_T1_TEST_LOG_20270102.txt)、[源码差异](./AIC001_TECH_CENTER_T1_SOURCE_DIFF_20270102.diff) |
| 10 | 风险、未解决问题和专项审批请求清单 | [风险与专项请求](./AIC001_TECH_CENTER_T1_RISKS_AND_SPECIAL_APPROVAL_REQUESTS_20270102.md) |
| 11 | T1 验收申请 | 本文件 |
| 证据 | 机器证据索引 | [T1 实施证据 JSON](./AIC001_TECH_CENTER_T1_IMPLEMENTATION_EVIDENCE_20270102.json)；SHA256 清单（见本包最终校验文件） |

## 三、关键事实摘要

- 源码基线：`tech-center-t1-baseline-20270102`，源码提交 `c300bb02…`，记录提交 `27a8c88c…`；128 个来源文件、1,161,314 字节、仅新增、远程逐文件 SHA256 一致。
- T1 代码提交：`335098ced6a9e3037b8184865ef0aef6e06b69bc`（父 `27a8c88c…`）。
- 代码差异：6 个文件（3 修改、3 新增），+1378/-6；无数据库/迁移/路由/角色/工具默认授权/生产变更。
- 测试：**62 passed / 0 failures / 0 errors / 0 skipped**；FakeProvider；隔离 PostgreSQL；测试容器已清理；无真实模型/产品工具启用/生产操作。
- 组织：11 部门、11 智能体、7 专业定义、技术中心 3 成员保持不变；未创建 `tech-software-engineer`、`tech-qa-engineer` 或 `tech-platform-operations`。
- 工具：9 工具历史实现保留；当前 `TOOL_WORKSPACE_ROOT` 未配置、AgentTool 0、`/tools/execute` 返回 503；未启用工具循环/隔离。
- 人工审批：仅设计；当前 `awaiting_approval` 不创建 Approval 行、不自动批准、不执行上生产；T2 审批 API 未实现。
- T1 未完成：独立审查、创始人 T1 验收；未开始：T2、真实模型/工具执行、实际技术 QA/部署/运维、S5 恢复、原自动任务恢复。

## 四、需独立审查/创始人注意的事项

1. **T1-SCOPE-01**：62 项测试中 49 项核心与 13 项既有工具测试；13 项在隔离测试夹具/临时工作区中运行了既有工具路径，可能涉及对 §四.4 的严格解释。具体事实与请求见[风险与专项请求 §三](./AIC001_TECH_CENTER_T1_RISKS_AND_SPECIAL_APPROVAL_REQUESTS_20270102.md)。请创始人明确验收口径；如不认可，T1 核心证据为 49 项。
2. **T1-SCOPE-02**：128 个源码/测试/配置文件已通过独立分支发布到既有 public 仓库，排除 `.env`/密钥/缓存/文档；未修改仓库可见性/访问/分支保护。请知悉。
3. T1 未调用真实模型；服务目录提示词对真实模型的遵循性与失败行为待 T2 获批后验证，不得将 FakeProvider 结果表述为真实技术执行。
4. 技术中心主管没有自主分派/触发 API；T1 由任务所有者通过现有入口触发服务绑定的专业角色。T2 自主分派/编排需另行设计/批准。
5. 用于 T1 的服务绑定字段是对现有 `ManagerSubtask` 的增量扩展，不是新 API 路由/表；对真实模型输出的影响需 T2 验证。

## 五、请求决定

**请独立审查并裁定：**

1. T1 的 11 项交付物是否满足创始人 T1 实施指令与验收标准？
2. T1-SCOPE-01 的 13 项既有工具测试是否计入 T1 验收证据，还是仅以 49 项核心测试验收？
3. 是否批准 T1 通过并在审查通过后允许进入后续 T2 专项申请流程？

**当前状态：T1 提交审查；T1 未验收、T2 未开始；本阶段停止，不自动进入 T2。**
