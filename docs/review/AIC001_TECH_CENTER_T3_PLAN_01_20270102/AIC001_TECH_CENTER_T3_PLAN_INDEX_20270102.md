# AIC-001｜技术中心 T3 方案总索引

- 方案 ID：`AIC001-TECH-CENTER-T3-PLAN-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T3_PLAN_SUBMITTED_FOR_INDEPENDENT_REVIEW_AND_FOUNDER_DECISION — T3_NOT_AUTHORIZED — T3_NOT_STARTED — S5_PAUSED — T4_NOT_STARTED**
- 方案分支：`plan-tech-center-t3-20270102`
- 方案基线：T2 已由创始人确认正式验收；基线代码为 T2 修复分支 `tech-center-t2-approval-consume-fix-20270102` 的 `9df79f724a4c2f654e7d6f9f209d439563348cfa`（含 T2 审批事务修复 `0377681`）。
- 重要治理事实：截至本方案准备时，远端仓库未发现独立的 T2 正式验收分支/提交；本方案以创始人本次指令确认 T2 正式验收，不补造 T2 验收记录，也不改变 T2 分支/证据。
- 性质：**T3 实施方案与实施授权申请；不是 T3 实施，不是 T3 验收，不是云/生产授权。**
- 本轮授权：仅 T3 方案准备。T3 实施、云资源、生产部署、数据库/权限/HBA、密钥/凭证、域名/TLS、备份存储、监控/日志服务、付费资源均未授权且未执行。
- 分类：**E** 现有·已验证；**N** 现有·未在正式生产验证；**D** T3 设计·未实施；**A** 需创始人专项批准；**R** 未解决风险/限制。详见[现状评估](./AIC001_TECH_CENTER_T3_CURRENT_STATE_ASSESSMENT_20270102.md)。

## 一、方案摘要（供先读）

1. **现状**：T2 已确认正式验收；现有平台仍是本地/隔离运行。当前只有 PostgreSQL 容器在运行，API 为旧宿主 uvicorn（39 路径/45 操作，缺 live/ready）；`deploy/minimal` API 镜像未在本次核验中运行；无正式云/生产/域名/TLS、无数据库备份/恢复证据、无集中监控/告警、无 CI、无最小权限/秘密管理、无生产 worker。
2. **推荐路线**：复用现有 FastAPI/PostgreSQL/Docker/Vite，不引入 Kubernetes/Redis/Celery/消息队列；先做 **T3-A 本地/Linux 隔离暂存**（T3 正式验收建议范围），再经专项批准做 **T3-B 云端暂存** 与 **T3-C 正式生产**；大陆与海外独立区域栈，不做跨区域数据库复制。
3. **T3-A**：Edge TLS/反向代理、API 容器、前端静态、PostgreSQL 18、备份/恢复、轻量监控、日志/告警、最小权限/秘密注入、成本/预算、发布/回滚/故障演练；合成数据；不购买云资源。
4. **T3-B/C**：云/托管数据库/对象存储/域名/TLS/监控/密钥/生产 DB 权限/HBA/生产数据迁移/真实模型调用均须 TC-APR-07 等专项批准；生产推荐托管 PostgreSQL 自动备份/PITR；不在本方案准备授权内。
5. **预算建议**：正常总支出 ≤100 CNY/日。建议 T3-A 新增云成本 0；T3-C 单区域基础设施月度上限建议 ≤900 CNY/月（约 30 CNY/日），模型/自动化日上限建议 ≤70 CNY/日；T3-B 云暂存更低；双区域需另算/另批。以上为建议，需创始人批准供应商/报价/预算。
6. **T3 验收建议范围**：T3-A 必需测试全部通过（部署、健康、回滚、故障、备份恢复至少一次、监控告警、安全、成本、文档），T3-B/C 另行批准/验收；T3 正式验收由 ChatGPT 独立审查、创始人正式决定，Harness 不自评通过。
7. **S5/原自动任务/T4**：S5 继续暂停；原持续自动任务继续 paused/disarmed；T4 未启动；T3/T4 不自动恢复 S5/自动任务，n8n/S5 生产自动化不在 T3 范围。

## 二、正式交付物索引（12 项）

| # | 交付物 | 文件 | 摘要 |
|---:|---|---|---|
| 1 | T3 现状评估报告 | [AIC001_TECH_CENTER_T3_CURRENT_STATE_ASSESSMENT_20270102.md](./AIC001_TECH_CENTER_T3_CURRENT_STATE_ASSESSMENT_20270102.md) | E/N/D/A/R 分类；本地/运行态/版本偏差/缺口/风险 |
| 2 | T3 总体基础设施架构设计 | [AIC001_TECH_CENTER_T3_INFRASTRUCTURE_ARCHITECTURE_20270102.md](./AIC001_TECH_CENTER_T3_INFRASTRUCTURE_ARCHITECTURE_20270102.md) | 参考拓扑、组件边界、依赖、区域策略、容量 |
| 3 | 本地开发与云端运行环境设计 | [AIC001_TECH_CENTER_T3_LOCAL_AND_CLOUD_ENVIRONMENTS_20270102.md](./AIC001_TECH_CENTER_T3_LOCAL_AND_CLOUD_ENVIRONMENTS_20270102.md) | dev/test/T3-A/T3-B/T3-C、隔离、配置、区域/供应商 |
| 4 | 正式部署和版本回滚方案 | [AIC001_TECH_CENTER_T3_DEPLOYMENT_AND_ROLLBACK_PLAN_20270102.md](./AIC001_TECH_CENTER_T3_DEPLOYMENT_AND_ROLLBACK_PLAN_20270102.md) | 镜像/发布清单、迁移、健康/冒烟、回滚、失败恢复 |
| 5 | 监控、日志、告警和故障处理方案 | [AIC001_TECH_CENTER_T3_MONITORING_LOGGING_ALERTING_AND_INCIDENT_RESPONSE_20270102.md](./AIC001_TECH_CENTER_T3_MONITORING_LOGGING_ALERTING_AND_INCIDENT_RESPONSE_20270102.md) | 指标/日志/告警/runbook/T3-A/T3-B/C 分工 |
| 6 | 数据备份、恢复和恢复验证方案 | [AIC001_TECH_CENTER_T3_BACKUP_RECOVERY_AND_VALIDATION_PLAN_20270102.md](./AIC001_TECH_CENTER_T3_BACKUP_RECOVERY_AND_VALIDATION_PLAN_20270102.md) | 现状无 DB 备份；加密/异地/保留/恢复/RPO/RTO/演练 |
| 7 | 安全、权限和凭证管理方案 | [AIC001_TECH_CENTER_T3_SECURITY_PERMISSIONS_AND_CREDENTIALS_PLAN_20270102.md](./AIC001_TECH_CENTER_T3_SECURITY_PERMISSIONS_AND_CREDENTIALS_PLAN_20270102.md) | MFA/密钥/DB 最小权限/网络/容器/供应链/日志脱敏 |
| 8 | 成本预算及费用保护方案 | [AIC001_TECH_CENTER_T3_COST_BUDGET_AND_PROTECTION_PLAN_20270102.md](./AIC001_TECH_CENTER_T3_COST_BUDGET_AND_PROTECTION_PLAN_20270102.md) | 100 CNY/日总预算；基础设施月度/模型日上限；报价/账单/控制 |
| 9 | T3 实施阶段拆解及依赖关系 | [AIC001_TECH_CENTER_T3_IMPLEMENTATION_PHASES_AND_DEPENDENCIES_20270102.md](./AIC001_TECH_CENTER_T3_IMPLEMENTATION_PHASES_AND_DEPENDENCIES_20270102.md) | T3-A/B/C 工作包、依赖、输出、审批门、估算 |
| 10 | 风险清单及专项授权申请清单 | [AIC001_TECH_CENTER_T3_RISKS_AND_SPECIAL_AUTHORIZATION_REGISTER_20270102.md](./AIC001_TECH_CENTER_T3_RISKS_AND_SPECIAL_AUTHORIZATION_REGISTER_20270102.md) | 23 项风险；T3-APR-01/TC-APR-06/07；后续专项 |
| 11 | T3 完整测试计划和正式验收标准 | [AIC001_TECH_CENTER_T3_TEST_PLAN_AND_FORMAL_ACCEPTANCE_CRITERIA_20270102.md](./AIC001_TECH_CENTER_T3_TEST_PLAN_AND_FORMAL_ACCEPTANCE_CRITERIA_20270102.md) | 测试矩阵、T3-A/B/C 验收门、停止条件；尚未执行 |
| 12 | 机器可读证据索引及 SHA256 校验清单 | [AIC001_TECH_CENTER_T3_EVIDENCE_INDEX_20270102.json](./AIC001_TECH_CENTER_T3_EVIDENCE_INDEX_20270102.json) / [AIC001_TECH_CENTER_T3_SHA256SUMS_20270102.txt](./AIC001_TECH_CENTER_T3_SHA256SUMS_20270102.txt) | 文件哈希/环境事实/分类/审批/自检/未解决项 |

**附加文件：**

- [T3 实施授权申请](./AIC001_TECH_CENTER_T3_IMPLEMENTATION_AUTHORIZATION_APPLICATION_20270102.md)：本次提交的 T3-A 实施授权申请（未批准、未开始）。
- [T3 方案总索引](./AIC001_TECH_CENTER_T3_PLAN_INDEX_20270102.md)：本文件。
- 与本方案配套的 T0/T1/T2 文档仍在各自分支/目录；本方案不修改它们。

## 三、现状核验要点（详见交付物 1）

- T2 基线 `9df79f7`：49 条路径/59 个操作；37 个应用表 + `alembic_version`（共 38 张 public 表）；Alembic head `20261229_0003`；T2 组织/工具/审批/模型预算/健康端点代码存在。
- 当前本地：macOS 27.0 arm64、16 GB/10 CPU、361 GB 可用；Docker 29.10.2/Compose 5.8.1；只有 `aic001-minimal-db-1` PostgreSQL 18.7 容器运行于 `127.0.0.1:55433`；API 为旧宿主 uvicorn（监听 `127.0.0.1:8000`，39/45，live/ready 404，启动约 4 天前）。
- 本地应用库 `aic001_min` 在 head；同容器另有 5 个历史/测试库；Docker 卷总数约 81，仅 `aic001-minimal-dbdata-20261229` 为当前应用卷。
- 本地 `backups/` 只有源码/审查 tarball（17 文件、约 1.8 MB），无 DB 备份/恢复证据；无集中日志/指标/告警/轮转/CI/最小权限/秘密管理。
- 当前无云/生产/域名/TLS/生产数据库/付费监控；S5 与原自动任务继续暂停/disarmed。

## 四、建议的决策与实施授权

1. **请 ChatGPT 独立审查本 T3 方案**，重点评估：架构取舍、T3-A 验收建议范围、T2 验收记录缺口、备份恢复 RPO/RTO、T3-B/C 分阶段、成本上限、专项授权完整性。
2. **请创始人决定：**
   - 是否批准 [T3-APR-01 T3-A 实施授权申请](./AIC001_TECH_CENTER_T3_IMPLEMENTATION_AUTHORIZATION_APPLICATION_20270102.md)（在独立审查后）；
   - 是否批准 TC-APR-06 的 `tech-platform-operations` 条件角色（本次单独决定）；
   - 是否接受 T3 建议验收范围为 T3-A；T3-B/C 云/生产是否后续单独审批；
   - T3 正式实施前是否补记 T2 验收提交（仓库记录缺口）；
   - 后续云/区域/预算/大陆合规等另行审批。
3. **当前不请求批准、也不开始**：T3-B/C 云/生产部署、TC-APR-07、云采购、生产 DB/权限/HBA、密钥/凭证、域名/TLS/ICP、生产数据迁移、生产模型/自动化、生产 worker/n8n/S5、T4、额外自动化/安全角色、数据库迁移/新表。

## 五、自检结果（方案准备阶段）

| 自检项 | 结果 |
|---|---|
| 本轮仅只读检查，未开始 T3 实施 | PASS：未部署、未启停服务、未执行 DB/备份/恢复/云/密钥操作 |
| 未读取/打印密钥值 | PASS：仅列变量名/环境事实；未记录 key/密码/Token 值 |
| 未改 T2 分支/证据；未改 S5/自动任务 | PASS：T3 分支从 `9df79f7` 新建，只新增 T3 方案文档；S5/自动任务保持暂停/disarmed |
| 12 项交付物齐备 | PASS：见上表；另含实施授权申请、索引、证据索引/SHA256 |
| 分类标签 | PASS：各文档标注 E/N/D/A/R；现状/设计/审批/风险分开 |
| 现状事实可复核 | PASS：环境/DB/健康/路由/文件/卷事实来自只读核验；T2 验收记录缺口已披露 |
| 未把设计写成已实施 | PASS：T3 设计均标 D/A；当前无生产/云/备份/监控/部署验收结论 |
| 未自评 T3 验收 | PASS：T3 未验收；待 ChatGPT 独立审查/创始人正式决定 |
| 文档链接/JSON/哈希 | PASS：118 个相对链接 0 broken；证据索引 JSON 校验通过；SHA256SUMS 最终校验通过（计划提交 SHA 由仓库分配，不在文档内自引用） |
| 安全/权限边界 | PASS：未创建云资源/付费服务/新角色/新工具/密钥；未修改生产 DB/认证/HBA/仓库设置 |

## 六、当前未解决问题（必须由独立审查/创始人决定）

1. **T2 验收记录缺口**：未发现独立 T2 正式验收提交；需确认是否补记；本方案以 `9df79f7` 为基线。
2. **旧本地运行 API**：当前 8000 API 旧版本/缺 live-ready；T3 不应基于它验收；需在 T3-A 重新固定部署。
3. **T3 正式验收范围**：建议 T3-A；是否将 T3-B/C 纳入 T3 正式验收需创始人决定（当前建议分开）。
4. **无云/预算/区域/供应商/大陆合规**：T3-B/C 前置，当前未授权；需书面报价、法律/合规/财务批准。
5. **无备份恢复/监控/告警/CI/最小权限/MFA/秘密管理**：T3-A/B/C 实施项；当前无证据。
6. **Worker 心跳/生产 worker、T2 生产沙箱、n8n/S5**：未清/不启用；不得误用 A2 worker 或恢复 S5。
7. **成本总控**：基础设施月度+模型日上限、100 CNY/日总上限与供应商账单告警尚未配置；需批准后实施。
8. **T3-A 预算/工时/验收范围**：本方案估算为规划参考，不是承诺；需独立审查校准。

## 七、下一步（等待，不开始实施）

- 提交 T3 方案分支与证据，停止。
- 由 ChatGPT 对本方案/交付物独立审查；由创始人作出 T3 实施授权决定（本次仅请求 T3-A；T3-B/C 后续另批）。
- 在取得明确实施授权前，不购买云资源、不部署、不改生产 DB/权限/HBA/密钥、不恢复 S5/自动任务、不进入 T3-B/C/T4。
- 批准 T3-A 后，按 [T3 实施阶段](./AIC001_TECH_CENTER_T3_IMPLEMENTATION_PHASES_AND_DEPENDENCIES_20270102.md) 从 T3-1 开始；先完成 T3-A 的备份恢复/回滚/监控/安全/成本/测试证据，再提交 T3 正式验收申请。
