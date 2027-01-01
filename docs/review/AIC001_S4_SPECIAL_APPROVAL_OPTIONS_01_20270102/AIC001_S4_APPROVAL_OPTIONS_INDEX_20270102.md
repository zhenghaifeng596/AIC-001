# AIC-001｜S4 专项审批选项与验收决策入口

- 入口 ID：`AIC001-S4-SPECIAL-APPROVAL-OPTIONS-INDEX-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**DESIGN_AND_APPROVAL_OPTIONS_PREPARED — NO MIGRATION/DEPLOYMENT EXECUTED**
- 关联正式验收证据：`docs/review/AIC001_S4_FINAL_ACCEPTANCE_EVIDENCE_01_20270102/`

## 一、用途

本入口为 S4 正式验收范围决策提供两个专项方案：

1. [知识库持久化审计 DB 迁移设计提案](./AIC001_S4_PERSISTENT_AUDIT_DESIGN_PROPOSAL_20270102.md)；
2. [live API 部署与回滚计划](./AIC001_S4_LIVE_DEPLOYMENT_PLAN_20270102.md)；
3. [专项授权请求](./AIC001_S4_SPECIAL_APPROVAL_REQUEST_20270102.md)。

同时引用 [S4 正式阶段验收证据报告](../AIC001_S4_FINAL_ACCEPTANCE_EVIDENCE_01_20270102/AIC001_S4_FORMAL_ACCEPTANCE_EVIDENCE_REPORT_20270102.md) 与 [S4 验收请求](../AIC001_S4_FINAL_ACCEPTANCE_EVIDENCE_01_20270102/AIC001_S4_FORMAL_ACCEPTANCE_REQUEST_20270102.md)。

## 二、建议的创始人决策顺序

1. 先确认 S1 映射 gate 或明确 S4 验收路径（D-S4-03）；
2. 决定 S4 采用本地/测试范围（选项 A）还是先完成 DB 审计+部署+视觉 E2E（选项 B）；
3. 如选择需要 DB 审计/部署，按专项授权请求批准 D-S4-01/D-S4-02；
4. 决定 D-S4-04/05 是否影响验收；
5. 形成 ChatGPT 独立审查结论后由创始人正式验收或要求整改。

## 三、当前边界

- 本包为设计/审批材料；**未执行 DB 迁移、服务启停、部署、权限/认证/HBA 或模型调用**；
- 未修改 WBS、S4 状态、R4 交付或既有待审分支；
- S4 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，未计入正式进度；
- S3 未启动，等待 S4 阶段门决定。
