# AIC-001｜技术中心 T3-A 实施总结与最终状态

- 文件 ID：`AIC001-T3A-IMPLEMENTATION-SUMMARY-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 授权：仅 T3-APR-01（T3-A 本地/Linux 隔离暂存环境建设）。
- 状态：**已实施并完成运行态验证；未正式验收；环境已停止，数据/凭证/备份保留。**

## 一、结论

在批准范围内完成了独立的本地 T3-A 暂存环境：独立项目、网络、数据库角色、卷、加密备份、TLS 边缘、非特权 API、监控告警与故障验收。核心运行/恢复验证通过；**完整镜像漏洞扫描未完成，且 OSV 替代扫描发现严重/高危缺口未修复**，因此本次交付不能作为安全签收或 T3 正式验收通过。

## 二、实际完成范围（已实施）

1. **独立运行时**：`aic001-t3a`，9 个服务：`db`、`migrate`、`api`、`edge`、`ops-exporter`、`alert-sink`、`backup`、`prometheus`、`alertmanager`。`migrate` 退出 0，其余 8 个长期服务在停止前均运行；DB/API/Edge/exporter/alert-sink 有健康检查。
2. **网络隔离**：独立 internal 后端网络与 ingress 网络；仅 loopback 发布 8080/8443；Edge 应用默认拒绝 OUTPUT 防火墙，实测 Internet 与宿主服务访问被阻断。
3. **独立数据库**：PostgreSQL 18.7；新卷、新库 `t3a`；三个角色 `t3a_migrator`、`t3a_app`、`t3a_backup`；Alembic head `20261229_0003`，38 张表（37 应用表 + `alembic_version`）。
4. **TLS 边缘**：Nginx + Vite 静态前端；本地 RSA CA 与服务器证书，含 SKI/AKI、serverAuth、SAN；仅 TLS 1.2/1.3；HTTP 308 跳转 HTTPS；安全头与限流生效。
5. **T2/T3 配置开关**：T3-A 中 `APP_ENV=staging`；模型调用、模型预算、T2 runtime/tool loop/sandbox 保持关闭，worker 非必需；没有真实模型凭证。
6. **备份/恢复**：`pg_dump` 自定义格式、AES-256-CBC/PBKDF2 加密、独立 HMAC-SHA256（encrypt-then-MAC）、摘要与逐表指纹；独立恢复编排文件可创建全新项目并验证。
7. **监控/告警**：无特权 exporter、Prometheus、Alertmanager、独立 alert-sink；11 条规则、12 组规则测试；故障注入时告警实际交付并恢复。
8. **证据与文档**：本交付目录、证据目录、机器证据索引及 SHA-256 清单；运行时证据在仓库外 `$T3A_RUNTIME_DIR` 保留。

## 三、验证结果摘要

| 验证 | 结果 | 证据 |
|---|---|---|
| SP-01 前置检查 | 已提交；报告中的 `.invalid` 与实际 `.com` 差异已追加披露 | [前置检查](./AIC001_TECH_CENTER_T3A_PRE_IMPLEMENTATION_CHECK_REPORT_20270102.md)、[异常记录](./AIC001_TECH_CENTER_T3A_STOP_POINT_CHECKS_AND_EXCEPTION_RECORD_20270102.md) |
| SP-02 隔离检查 | PASS | `evidence/sp02_isolation_final.txt` |
| SP-03 数据库预检查/迁移 | PASS | `evidence/sp03_database_pre_api.json`、`evidence/sp03_migration.log` |
| SP-04 全栈与运行检查 | PASS | `evidence/runtime_acceptance_20270102T145219Z.json` |
| SP-05 真实恢复演练 | PASS，独立环境创建、校验、清理 | `evidence/sp05_restore_drill.log`、恢复报告副本 |
| SP-06 权限与运行态 | PASS | `evidence/sp06_database_privileges.json` |
| 最终隔离/权限复核（停止前） | PASS | 同 SP-02/SP-06 脚本最终输出；交付记录 |
| 运行时验收 | 18/18 PASS | `evidence/runtime_acceptance_20270102T145219Z.json` |
| 单元测试 | 21 passed | `evidence/t3a_unit_tests.txt`、`.junit.xml` |
| 恢复 RTO（小型合成库） | 7.882 秒 | 恢复报告；见备份报告的口径限制 |
| 完整镜像扫描 | **未完成** | `evidence/security_scan_tool_attempts.txt` |
| OSV 替代扫描 | 129 个唯一 CVE；18 严重/61 高危；未修复 | `evidence/osv-vulnerability-assessment.json` |

提交前 fail-closed secret scan 对 `deploy/t3a/db-init/01-roles.sh` 的内联 psql 变量写法给出 `assigned_secret` 拦截。未禁用扫描器，改用 `format(%L)` + `\gexec` 传递密码并在全新临时 PostgreSQL 中复测角色/权限/登录；随后在最终代码上再次运行完整运行验收 **18/18 PASS**（`evidence/runtime_acceptance_20270102T145219Z.json`），再次停止环境并保留卷/7 份备份。详见[异常记录](./AIC001_TECH_CENTER_T3A_STOP_POINT_CHECKS_AND_EXCEPTION_RECORD_20270102.md) E-18 与 `evidence/role_init_retest.txt`。

## 四、已实施但未充分验证 / 明确未实施

- **已实施、需更充分验证**：长时与负载/容量测试；生产级 TLS/浏览器矩阵；备份密钥轮换、真实证书续期；T2 全量历史套件在新镜像中的回归；应用级恢复 E2E（恢复库重新接 API）。
- **未实施**：T3-B/T3-C/T4、生产部署、云资源/付费服务、对象存储/KMS/Secret Manager、异地灾备/PITR、外部告警通知、域名/TLS/ICP、生产数据迁移、生产数据库/HBA、真实模型/工具/worker/n8n、平台运维角色（TC-APR-06）、S5 恢复及原自动任务。
- **未解决安全项**：完整镜像 CVE 扫描未完成；Debian 13 包在 OSV 中无 fixed 事件；Edge 高/严重项有 OSV 修复版本但尚未重建/重验；Prometheus/Alertmanager 无可查询包数据库，二进制未做镜像级 CVE 扫描。

## 五、最终停止态

停止前（约 2027-01-02T14:52Z）复核：8 个长期服务运行、健康检查通过（无健康检查的服务为 running），API/DB/Edge/exporter/alert-sink 健康，HTTPS 健康 200，Prometheus target up，monitoring baseline 和最终验收报告均通过；受保护 8000 API 与 55433 数据库 PID/容器摘要/健康状态保持不变。

随后执行 `deploy/t3a/scripts/compose.sh down`（**不带 `-v`**）：

- T3-A 容器 0 个，T3-A 网络已移除，8080/8443 不再监听；
- 5 个命名卷保留：`dbdata`、`backup-scratch`、`backup-state`、`prometheus-data`、`alertmanager-data`；
- 7 份备份、运行时 secrets、已退役证书归档、报告保留在 `$T3A_RUNTIME_DIR`；
- 无残留 restore 项目/容器/卷；
- 既有 8000 API（PID 36223，健康 200）与 55433 代理（PID 30569）及 `aic001-minimal-db-1` 仍正常；未执行启停、迁移或修改；
- 受保护 Goal 仍为 paused/disarmed（rev 23，轮次 23/24），定时任务 0 个；未修改 Goal 或重新启用自动任务。

停止后仍然可通过运行时目录恢复数据/密钥；Git 实现分支与最终文档在本地和 `zhenghaifeng596/AIC-001` 保留。工作树 `/private/tmp/aic001-t3a-impl` 在交付时保留，若被清理，可从分支重新检出文档与代码。

## 六、后续门

1. 由创始人/独立审查方审查文档与证据；对安全缺口给出“修复后再验收”或“书面风险接受”的明确决定。
2. 对 OSV 严重/高危项，建议在单独授权后更新 Edge/DB/备份基础镜像或固定包、重建、重跑运行/故障/恢复/扫描；在重验前不改变当前已停止的交付态。
3. T3-A 正式验收通过前不进入 T3-B/T3-C/T4，不恢复 S5/自动任务，不开展生产/云/数据库/权限/真实模型操作。
4. T3-A 验收仅覆盖本地隔离暂存；其恢复 RTO、备份与监控结果不外推为生产 SLA/DR 结论。
