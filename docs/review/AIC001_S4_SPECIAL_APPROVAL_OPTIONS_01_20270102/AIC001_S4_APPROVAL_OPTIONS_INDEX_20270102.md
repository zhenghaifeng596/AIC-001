# AIC-001｜S4 专项审批选项与验收决策入口

- 入口 ID：`AIC001-S4-SPECIAL-APPROVAL-OPTIONS-INDEX-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**DESIGN_MATERIALS_RETAINED_AFTER_FOUNDER_DECISION_20270102 — NOT PART OF S4 ACCEPTANCE — NO MIGRATION/DEPLOYMENT AUTHORIZED OR EXECUTED**
- 关联正式验收证据：`docs/review/AIC001_S4_FINAL_ACCEPTANCE_EVIDENCE_01_20270102/`
- 创始人决策（2027-01-02）：D-S4-01 持久化 DB 审计表与 D-S4-02 live API 部署**不作为本次 S4 验收条件**，后续独立按专项授权制度处理。本包保留为后续独立处理时的设计参考，**不构成迁移/部署授权，未执行任何相关操作**。详见 [创始人决策记录](../AIC001_S4_FINAL_ACCEPTANCE_EVIDENCE_01_20270102/AIC001_S4_FOUNDER_DECISION_RECORD_20270102.md)。

## 一、用途

本入口为 S4 正式验收范围决策提供两个专项方案：

1. [知识库持久化审计 DB 迁移设计提案](./AIC001_S4_PERSISTENT_AUDIT_DESIGN_PROPOSAL_20270102.md)；
2. [live API 部署与回滚计划](./AIC001_S4_LIVE_DEPLOYMENT_PLAN_20270102.md)；
3. [专项授权请求](./AIC001_S4_SPECIAL_APPROVAL_REQUEST_20270102.md)。

同时引用 [S4 正式阶段验收证据报告](../AIC001_S4_FINAL_ACCEPTANCE_EVIDENCE_01_20270102/AIC001_S4_FORMAL_ACCEPTANCE_EVIDENCE_REPORT_20270102.md) 与 [S4 验收请求](../AIC001_S4_FINAL_ACCEPTANCE_EVIDENCE_01_20270102/AIC001_S4_FORMAL_ACCEPTANCE_REQUEST_20270102.md)。

## 二、创始人 2027-01-02 决策与后续处理

1. S4 采用选项 A；持久化 DB 审计表（D-S4-01）与 live API 部署（D-S4-02）不纳入本次 S4 验收，后续独立处理；
2. 后续如启动持久化审计，须就数据库迁移、权限等另行取得专项批准；
3. 后续如启动 live 部署，须就部署、服务启停等另行取得专项批准；
4. S1 映射门禁在本次 S4 中按非阻断项处理；**不构成 S1 工程阶段正式验收**；
5. 本包仅为设计/参考材料，不因创始人本次范围决策获得任何执行授权。

## 三、当前边界

- 本包为设计/后续参考材料；**未执行 DB 迁移、服务启停、部署、权限/认证/HBA 或模型调用**；
- 未修改 WBS、S4 状态、R4 交付或既有待审分支；
- S4 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，未计入正式进度；
- S3 未启动，等待 S4 阶段门决定。
