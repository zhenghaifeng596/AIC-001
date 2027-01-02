# AIC-001｜技术中心 T3 监控、日志、告警与故障处理方案

- 文件 ID：`AIC001-T3-MONITORING-LOGGING-ALERTING-INCIDENT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T3_PLAN_SUBMITTED — T3_NOT_AUTHORIZED — NOT_IMPLEMENTED**
- 分类：**E** 现有·已验证；**N** 现有·未生产验证；**D** T3 设计·未实施；**A** 需创始人专项批准；**R** 未解决风险/限制。

## 一、现有可观测基础与缺口

### 1.1 现有（E/N）

| 能力 | 现状 | 分类 |
|---|---|---|
| API 健康 | T2 基线代码有 `/api/v1/health`（含 DB `SELECT 1`）、`/health/live`、`/health/ready`；ready 检查 DB 独立连接与可选 worker 心跳；当前本地运行旧 API 只有 `/health`，live/ready 404 | E（代码）/N（运行） |
| 数据库健康 | `health/ready` 使用独立 psycopg 连接、read-only transaction、statement timeout、并发限制；当前本地旧 API 未提供该端点 | E（代码）/N |
| 登录保护 | 5 次失败/15 分钟窗口后锁定 15 分钟，hash 化 email key，防时序 dummy hash | E |
| 任务/审批审计 | TaskLog、Approval、ModelUsage、ModelBudgetReservation 等数据库记录；T2 证据包含工具/模型/审批审计 | E |
| 知识审计 | `ai_company.audit.knowledge` 以 JSON 写 stderr；不包含文档正文/搜索文本 | E |
| 模型预算 | 按日 CNY 上限、预留/结算/阻塞、未决/陈旧 hold、创始人专用对账/调整 API | E |
| 部署健康检查 | `deploy/minimal/compose.yaml` 为 DB/API 配 healthcheck；API 使用旧 `/api/v1/health`；当前 Compose API 未运行 | E（资产）/N |
| 监控/日志/告警 | 无指标导出、集中日志、日志轮转配置、告警路由、外部合成监控、证书/备份/成本告警；本地 logs 是历史证据文件 | R |
| Worker 心跳 | 健康检查读取 `runtime/a5/worker_heartbeat.json`；现有 A2 worker **不写心跳**；`worker_required` 默认 false；无生产 worker | R/D |

### 1.2 缺口总结（R）

- 运行 API 版本落后，不能作为当前可用性/就绪证据。
- 没有 metrics/trace 导出，也没有集中日志采集；Docker 日志默认无轮转上限（生产需配置）。
- 没有外部可用性/TLS 到期/域名到期/备份失败/告警路由。
- 没有 worker 心跳写入；不能把 worker 健康当作生产依赖。
- 没有告警演练或故障复盘。

## 二、目标监控体系（D）

### 2.1 分层

| 层 | T3-A 本地/Linux 暂存 | T3-B/C 云环境 |
|---|---|---|
| 健康/就绪 | `/health/live`、`/health/ready`；Edge/DB healthcheck | 云 LB/Edge 探活 + 外部合成检查 |
| 主机 | node_exporter（CPU/内存/磁盘/网络/负载/文件系统） | 云原生主机监控 |
| 容器 | cAdvisor（API/DB/Edge/Web 资源/重启） | 云原生容器/实例监控（如适用） |
| DB | postgres_exporter（连接、事务、锁、缓存、容量）；只读账号 | 托管 DB 指标 + 必要时 exporter |
| 应用 | 请求量/延迟/5xx、模型调用/成本、任务/审批失败、登录失败 | 同上 + 云日志/APM（如获批） |
| 日志 | Docker json-file 轮转 + 结构化 stdout/stderr + 可选 Loki | 云日志服务/托管日志 + 必需保留 |
| 告警 | Prometheus/Alertmanager | 云告警 + 外部合成检查 |
| 合成检查 | blackbox_exporter/本地脚本（T3-A） | 外部 HTTP/TLS 监控（如 UptimeRobot/云拨测） |

- **T3-A 推荐开源栈**：Prometheus + node_exporter + cAdvisor + postgres_exporter + Alertmanager；日志先用 Docker 轮转 + 结构化文件，若需要全文检索再加 Loki/Promtail（单独评估资源）。T3-A 不做生产 SLA 承诺。
- **T3-B/C 推荐**：优先云原生指标/日志/告警 + 外部合成检查，避免在单台小 VM 上再运行一套重观测栈；若云原生成本过高，再评估自建，需单独批准。
- 所有监控/日志组件都不得公网暴露；Prometheus/Alertmanager 仅运维内网/VPN；日志访问需最小权限。
- 监控/日志/告警若使用付费服务或短信，需 T3-APR-07 批准；不擅自开通。

### 2.2 关键指标与告警建议

| 指标/检查 | 建议阈值（初值，需基线调优） | 告警等级 |
|---|---|---|
| `/health/live` 连续失败 | 3 次 × 1 分钟 | P1（服务不可用） |
| `/health/ready` 失败 | 2 次 × 1 分钟 | P1（DB/依赖/worker 不就绪） |
| API 5xx 比例 | >5% 持续 5 分钟 | P1 |
| API p95 延迟 | >2 秒持续 10 分钟 | P2 |
| 主机 CPU | >80% 持续 10 分钟 | P2 |
| 主机内存 | >85% 持续 10 分钟 | P2 |
| 磁盘使用 | >80% 警告；>90% 严重 | P2/P1 |
| inode 使用 | >80% | P2 |
| PostgreSQL 连接 | >80% max_connections 持续 5 分钟 | P2 |
| PostgreSQL 磁盘/最老事务/长查询 | 阈值按基线设定；只读查询告警 | P2 |
| 容器重启/崩溃 | 5 分钟内重启 ≥3 次 | P2 |
| 备份失败 | 任一次失败；或 26 小时无成功备份 | P1 |
| 备份完整性/恢复演练失败 | 立即 | P1 |
| TLS 证书到期 | <14 天 | P2 |
| 域名到期 | <30 天 | P2 |
| 模型日预算使用 | ≥80% 警告；≥100% 拒绝新付费调用 | P1（预算） |
| 基础设施月度预算预测 | ≥80% 警告；≥100% 严重 | P1（成本） |
| 模型调用错误率/未决预留 | 超阈值/存在未决 hold | P1 |
| 登录失败/异常管理员动作 | 突增/异常来源 | P2/P1 |
| Worker 心跳（仅启用 worker 时） | stale >45 秒或缺失（配置值） | P1 |

- 告警必须有明确 runbook、责任人和恢复动作；避免无行动价值的噪声；阈值在 T3-A 根据实际基线调整并记录。
- 告警路由：创始人邮箱/现有 IM/通知渠道（具体渠道需 T3-APR-07 批准）；SMS/付费通知另行批准。T3-A 可模拟告警到本地/测试渠道，不得向真实外部发送未经批准的消息。
- 每个告警事件记录：时间、服务、指标、阈值、计划/执行动作、恢复时间、数据影响、后续修复。

## 三、日志体系

### 3.1 日志类别与字段

| 类别 | 内容 | 建议字段 | 禁止内容 |
|---|---|---|---|
| Access | Edge/API 请求方法、路径、状态、耗时、request id、环境 | timestamp、level、service、env、request_id、route、status、latency | Authorization、Cookie、查询中的敏感 token、请求正文 |
| Application/Error | API 异常、堆栈、任务失败、依赖失败 | error_code、component、task_id（如可）、exception type、request_id | 密钥、密码、数据库 URL、完整 Prompt/文档正文 |
| Audit | 审批、知识操作、登录/用户变更、管理动作、工具执行、发布/回滚 | actor_id、action、resource_id、result、reason | 密码、令牌、正文/敏感数据 |
| Deployment | 发布/回滚/迁移/备份/恢复/配置变更 | commit、image digest、alembic head、operator、result、backup_ref | 密钥值、完整配置值 |
| Cost | 模型/自动化/基础设施预算事件 | day、call_site、amount、limit、blocked | API key、支付凭证 |
| Platform | 容器/DB/主机/证书/磁盘 | component、metric、threshold、severity | 宿主密钥/环境值 |

- 现有 knowledge audit 以 JSON 写 stderr；T3 需统一结构化、时间同步、字段规范与访问控制。TaskLog 仍是数据库业务审计的一部分，不因集中日志而上移/删除。
- 日志中出现的任务/代码/知识/工具输出可能含业务或个人信息；T3 默认只记录元数据/错误摘要，**不默认记录 Prompt、文档正文、代码内容、工具完整参数**；如确需排障采样，需最小化、脱敏、限时、受控。
- `MODEL_USAGE`、审批等数据库审计以数据库访问控制与备份保护为主；日志保留副本不能替代数据库权限。
- 日志脱敏在源头完成；集中日志系统再做关健字/字段脱敏；禁止把原始 `.env`、Authorization、DB URL、JWT、DeepSeek key、云密钥写入日志。

### 3.2 日志轮转、保留、访问

- T3-A：Docker `json-file` 配置 `max-size`/`max-file`；建议 10–20 MB/文件、5 个文件；主机 journald 限制；应用日志按 stdout/stderr 输出；备份/日志磁盘与 DB 卷分开监控。
- T3-B/C：使用云日志服务或受控日志采集；明确热保留（建议 30 天）与归档（建议审计 ≥90 天，具体由创始人/合规批准）；日志归档存储加密、访问最小化。
- 保留时间与访问权限须写入成本/合规决定；日志归档也受备份/删除审批约束。
- 本地开发日志不含生产数据；T3 证据/报告不得包含密钥或未脱敏个人信息。

## 四、故障处理与事件响应

### 4.1 严重级别

| 级别 | 定义 | 示例 | 初始动作 |
|---|---|---|---|
| P0 | 数据丢失/泄露、生产全面不可用、密钥泄露 | DB 损坏、生产完全中断、GitHub/云凭据泄露 | 立即止血、通知创始人、隔离、禁用相关出口/模型，按批准恢复 |
| P1 | 核心功能不可用/严重降级、备份连续失败 | API 不可用、DB 不可达、模型预算异常、备份失败 | 30 分钟内响应；止血+回滚/恢复；通知创始人 |
| P2 | 部分功能/性能/容量告警 | 磁盘 >80%、证书 <14 天、个别任务失败 | 当日响应；计划修复/扩容（批准后） |
| P3 | 低影响/仅信息 | 单个非关键告警、日志异常 | 工作日处理/记录 |

### 4.2 处理流程

1. **发现**：监控/告警/人工发现；记录时间、影响、当前版本/环境、变更历史。
2. **分诊**：确认环境（dev/test/T3-A/T3-B/T3-C）、范围、最近发布/配置/迁移、数据完整性影响。
3. **止血**：停止新流量/回滚、关闭模型付费调用（如配置允许/批准）、暂停非必要写入/worker、隔离受影响主机/凭据（按批准）；不要删除日志/备份。
4. **恢复**：按 runbook 重启/回滚/切换/恢复备份；必须验证健康、登录、核心只读/受控写入、数据一致性；记录数据损失窗口。
5. **验证**：监控恢复、日志无异常、告警关闭；确认没有伪造完成、没有遗留受影响密钥/会话。
6. **复盘**：时间线、根因、影响、检测/响应/恢复时间、纠正措施、责任/期限；更新 runbook/监控/测试；如涉及密钥/安全事件按专项流程处理。

### 4.3 核心 runbooks（设计；未实施）

- API/Edge 不可用：检查健康/进程/容器/磁盘/网络/证书 → 回滚或重启（重启需现行批准/操作者）→ 验证。
- DB 不可用：检查连接/磁盘/凭据/网络/资源 → 停止写入/维护页 → 修复或从备份恢复 → 校验数据。
- 发布失败：停止流量/回滚上一版 → 保留日志/备份 → 评估 DB 迁移/数据兼容 → 记录。
- 备份失败/恢复失败：检查存储/权限/空间/加密/DB 连接 → 重新备份/修复 → 仍失败则升级 P1、冻结发布。
- 磁盘满：定位增长（日志/备份/DB/镜像/容器）→ 告警 → 清理需批准，不得删唯一备份/审计记录。
- 证书/域名到期：检查 ACME/DNS/ICP → 续期/切换 → 验证 HTTPS。
- 模型预算/成本异常：检查 ModelUsage/预留/账单 → 阻止新付费调用（按现有机制/批准）→ 复盘调用来源。
- 密钥/凭据疑似泄露：立即停止使用/隔离、通知创始人、按批准轮换、审计访问、保留证据；不得继续使用或公开密钥值。
- 数据错误/误操作：冻结写入/隔离 → 评估备份/PITR/审计 → 回滚/恢复需批准 → 验证并记录。

## 五、监控栈实施与验收（D/A）

1. T3-A 部署 Prometheus/exporters/Alertmanager（资源限制、仅内网）；为 API/DB/host/backup/TLS/成本配置最小告警。
2. 用可控故障演练触发并验证告警（停止 API/DB 容器、填满测试磁盘、破坏备份目录/模拟证书到期），记录通知/恢复/证据；不触碰生产。
3. T3-B/C 云原生监控与外部检查的启用须经 TC-APR-07/预算批准；外部监控/短信可能产生费用。
4. 告警渠道和联系人需创始人确认；不在批准前向外部发送真实告警。
5. 不把监控/日志工具的"已开通"等同于 T3 验收；验收以告警/日志/恢复证据为准。

## 六、能力分类与未解决问题

| 事项 | 分类 |
|---|---|
| 健康端点代码、登录限流、TaskLog、模型预算、知识审计 JSON、compose DB/API healthcheck | E（代码/本地） |
| 旧运行 API 缺 live/ready、无集中日志/指标/告警、无日志轮转、无 worker 心跳写入 | N/R |
| T3-A Prometheus/Alertmanager/exporters、日志轮转/结构化日志、故障演练 | D |
| T3-B/C 云原生监控/日志、外部合成监控、付费通知 | D/A |
| APM/追踪、自建 Loki/Grafana、SLA/值班轮值等 | 可选；不在 T3-A 必需范围，需评估/批准 |
| 生产告警发送/日志保留/访问、付费服务、MFA/管理员访问 | A |

## 七、关联文档

- [T3 总体架构](./AIC001_TECH_CENTER_T3_INFRASTRUCTURE_ARCHITECTURE_20270102.md)
- [部署与回滚](./AIC001_TECH_CENTER_T3_DEPLOYMENT_AND_ROLLBACK_PLAN_20270102.md)
- [备份与恢复](./AIC001_TECH_CENTER_T3_BACKUP_RECOVERY_AND_VALIDATION_PLAN_20270102.md)
- [安全与凭证](./AIC001_TECH_CENTER_T3_SECURITY_PERMISSIONS_AND_CREDENTIALS_PLAN_20270102.md)
- [T3 测试计划](./AIC001_TECH_CENTER_T3_TEST_PLAN_AND_FORMAL_ACCEPTANCE_CRITERIA_20270102.md)
