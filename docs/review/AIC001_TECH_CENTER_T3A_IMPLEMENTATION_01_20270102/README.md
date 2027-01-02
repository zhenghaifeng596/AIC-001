# AIC-001｜技术中心 T3-A 实施交付包（索引）

- 文件 ID：`AIC001-T3A-IMPLEMENTATION-DELIVERY-INDEX-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 批准范围：仅 **T3-APR-01：T3-A 本地/Linux 隔离暂存环境建设**。
- **当前状态：T3-A 已实施并完成运行态/故障/恢复验证；尚未由创始人正式验收。**
- 最终运行态：**已停止 T3-A 容器与网络；命名卷、加密备份、凭证、运行时目录和 Git 分支保留。**
- 明确未启动：T3-B、T3-C、T4、S5 恢复、原持续自动任务、云资源、付费服务、生产部署、生产数据迁移、生产数据库/权限/HBA、域名/TLS/ICP、生产模型/工具/worker/n8n、平台运维角色 `tech-platform-operations`（TC-APR-06 未批准）。

## 一、先读结论

| 项目 | 结论 |
|---|---|
| 部署 | 独立 Compose 项目 `aic001-t3a`，9 个服务；8 个长期服务运行、`migrate` 一次性成功退出 |
| 隔离与权限 | T3-A 自有内部网络（internal）与 entry 网络；仅 `127.0.0.1:8080/8443` 发布；独立 PostgreSQL 18.7 数据库与角色；最小权限、负向 DDL 实测通过 |
| 运行验收 | `runtime-acceptance.py` 最终 **18/18 PASS**（最终代码报告，2027-01-02T14:48:02Z–14:52:19Z） |
| 单元/配置检查 | **21 passed**；shell/compose/JSON 静态检查通过 |
| 监控告警 | 11 条告警规则、12 组 promtool 规则测试通过；API/DB/Edge/exporter 故障均实际触发告警并恢复 |
| 备份恢复 | 7 份加密备份保留；真实隔离恢复演练通过：38 表、12 行、HMAC/密文及明文 SHA-256/逐表指纹一致，**RTO 7.882 秒** |
| 供应链安全 | npm 生产审计 0、pip-audit 33 项 0 已知漏洞；**完整镜像扫描未完成**；OSV 替代扫描仍报告 **18 个严重、61 个高危唯一 CVE**，属未解决安全缺口 |
| 正式验收 | **未通过/未取得**。T3-A 验证通过不等于安全签收、生产就绪或 T3 正式验收 |

> **验收阻断项（需创始人/安全审查明确决定）**：完整镜像 CVE 扫描未完成；Edge 镜像 OSV 结果显示 18 个严重、55 个高危匹配，且 OSV 对 Edge 全部 103 个匹配均给出了 Alpine 3.23 修复版本。详见[安全扫描报告](./AIC001_TECH_CENTER_T3A_SECURITY_SCANNING_AND_OSV_ASSESSMENT_20270102.md)。在未修复或未取得书面风险接受前，不建议给出安全验收结论，也不应对外暴露服务或用于生产。

## 二、文件索引

| 文档 | 内容 |
|---|---|
| [实施总结与最终状态](./AIC001_TECH_CENTER_T3A_IMPLEMENTATION_SUMMARY_AND_FINAL_STATUS_20270102.md) | 完成范围、SP 检查、当前停止态、后续门 |
| [前置检查报告](./AIC001_TECH_CENTER_T3A_PRE_IMPLEMENTATION_CHECK_REPORT_20270102.md) | 实施前检查（SP-01，已先行提交）；其中合成域名与实际实现的差异见异常记录 |
| [架构、部署与配置](./AIC001_TECH_CENTER_T3A_ARCHITECTURE_DEPLOYMENT_AND_CONFIGURATION_20270102.md) | 组件、网络、配置、凭证、备份、资源限制 |
| [源码基线与变更清单](./AIC001_TECH_CENTER_T3A_SOURCE_BASELINE_AND_CHANGE_MANIFEST_20270102.md) | 分支/基线、改动文件、构建输入 |
| [部署、启停与回滚验证](./AIC001_TECH_CENTER_T3A_DEPLOYMENT_START_STOP_ROLLBACK_VERIFICATION_20270102.md) | 实际部署步骤与坏镜像回滚验证 |
| [数据库最小权限与安全](./AIC001_TECH_CENTER_T3A_DATABASE_LEAST_PRIVILEGE_AND_SECURITY_20270102.md) | 角色、owner、HBA、负向权限测试 |
| [凭证保护与隔离验证](./AIC001_TECH_CENTER_T3A_CREDENTIAL_PROTECTION_AND_ISOLATION_VERIFICATION_20270102.md) | secret 处理、端口、防火墙、能力、TLS、残留风险 |
| [日志、监控与告警证据](./AIC001_TECH_CENTER_T3A_LOGGING_MONITORING_AND_ALERTING_EVIDENCE_20270102.md) | 日志格式/轮转、指标、规则、实际交付 |
| [备份、完整性与恢复演练](./AIC001_TECH_CENTER_T3A_BACKUP_INTEGRITY_AND_RESTORE_DRILL_20270102.md) | 加密、校验、RTO/RPO 口径与局限 |
| [故障模拟与回归测试](./AIC001_TECH_CENTER_T3A_FAULT_INJECTION_AND_REGRESSION_REPORT_20270102.md) | 故障注入、回滚、恢复与回归缺口 |
| [安全扫描与 OSV 评估](./AIC001_TECH_CENTER_T3A_SECURITY_SCANNING_AND_OSV_ASSESSMENT_20270102.md) | 依赖审计、工具限制、OSV 计数/等级/修复版本 |
| [完整测试报告与未解决问题](./AIC001_TECH_CENTER_T3A_TEST_REPORT_AND_UNRESOLVED_ITEMS_20270102.md) | 测试矩阵、缺陷修复、未解决问题 |
| [预算与资源消耗](./AIC001_TECH_CENTER_T3A_BUDGET_AND_RESOURCE_USAGE_RECORD_20270102.md) | 直接费用、镜像/容器资源、CAPEX/OPEX 边界 |
| [停止点检查与异常处理](./AIC001_TECH_CENTER_T3A_STOP_POINT_CHECKS_AND_EXCEPTION_RECORD_20270102.md) | SP-01～SP-06、异常/失败及修复记录 |
| [运维与维护手册](./AIC001_TECH_CENTER_T3A_OPERATIONS_AND_MAINTENANCE_RUNBOOK_20270102.md) | 启停、检查、备份恢复、证书、故障处理 |
| [风险与未完成事项](./AIC001_TECH_CENTER_T3A_RISKS_AND_INCOMPLETE_ITEMS_20270102.md) | R-T3A-01～26 与后续专项 |
| [机器可读证据索引](./AIC001_TECH_CENTER_T3A_EVIDENCE_INDEX_20270102.json) | 基线、结果、文件哈希、证据状态 |
| [SHA-256 清单](./AIC001_TECH_CENTER_T3A_SHA256SUMS_20270102.txt) | 交付文档/代码变更的 SHA-256 |

证据目录：[`evidence/`](./evidence/)。主要原始证据包括运行验收 JSON、SP-02/SP-03/SP-06 输出、SP-05 恢复报告、SCAN 输出、日志样例、镜像标识与资源快照。最后生成的机器索引和 SHA-256 文件不包含未来提交引用，避免自引用。

## 三、边界与不可外推结论

1. 仅在单台 Mac 的 Docker Desktop Linux VM 中运行；不是生产、跨主机、高可用、异地灾备或真实数据迁移。
2. 本地 CA、本地密钥、本地备份、本地监控都在同一主机边界内；无 KMS、外部通知、PITR、ACME、WAF、堡垒机或云安全组。
3. T2 runtime、tool loop、sandbox、approval、worker 和真实模型在 T3-A 中保持关闭；没有创建组织平台运维角色。
4. 未修改既有 8000 API、55433 数据库、`aic001-minimal` 项目或历史 T1/T2 分支；未读取/输出既有 `.env` 或密钥值。
5. 最终状态是有意停止而非失败清理：T3-A 命名卷、7 份备份、`$T3A_RUNTIME_DIR/secrets` 和运行时证据均保留，`/private/tmp/aic001-t3a-impl` 工作树在交付时保留。

## 四、后续门

- 创始人指定独立审查方审查本交付包与证据；先处理或书面接受安全扫描缺口。
- 只有创始人正式验收 T3-A 后，才讨论是否申请 T3-B/T3-C/T4 或恢复被暂停任务。
- 本交付不自动触发后续阶段、不恢复 S5/自动任务、不进行任何生产/云/数据库/权限/预算操作。
