# AIC-001｜技术中心 T3-A 完整测试报告与未解决问题

- 文件 ID：`AIC001-T3A-TEST-REPORT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T3-A 实现范围内测试通过；尚未由创始人正式验收；安全扫描存在未解决阻断项。**
- 测试范围：仅 T3-A 本地/Linux 隔离暂存环境、合成数据、T3-A 新数据库/网络/卷。未做生产、云、真实数据或真实模型测试。
- 主证据目录：[`evidence/`](./evidence/)。

## 一、测试环境与可追溯性

- 宿主：单台 Mac，Docker Desktop Linux VM；宿主/容器镜像为本地构建/固定摘要。测试时 T3-A Compose 项目 `aic001-t3a`。
- Git 基线：见[源码基线与变更清单](./AIC001_TECH_CENTER_T3A_SOURCE_BASELINE_AND_CHANGE_MANIFEST_20270102.md)。实现分支 `tech-center-t3a-implementation-20270102`，起点为 `f11257e`（SP-01 报告）及其祖先方案提交 `04aba9a6`。
- 运行时证据目录：`$T3A_RUNTIME_DIR`（即 `$HOME/AIC001-T3A-Runtime-20270102`）；不提交 secrets/备份密文。JUnit 的主机名已脱敏为 `<host>`。
- 最终运行验收时间：2027-01-02T14:48:02Z–14:52:19Z；验收报告 `runtime-acceptance-20270102T145219Z.json`。测试完成后环境已按停止点停止；卷/数据/备份保留。

## 二、测试结果总览

| 类别 | 结果 | 数量/证据 |
|---|---|---|
| 前置检查 SP-01 | 已提交；发现域名计划差异，已追加披露 | `PRE_IMPLEMENTATION_CHECK_REPORT…md`；异常记录 |
| 隔离 SP-02 | PASS | `evidence/sp02_isolation_final.txt` |
| 数据库预迁移/角色 SP-03 | PASS | `evidence/sp03_database_pre_api.json`、`sp03_migration.log` |
| 迁移 head | `20261229_0003`；38 表 | `sp03_database_pre_api.json` |
| 全栈/运行 SP-04 | PASS | 最终运行验收 JSON |
| 真实恢复 SP-05 | PASS；独立项目、HMAC/摘要/指纹一致；已清理 | `sp05_restore_drill.log`、恢复报告副本 |
| 权限/运行态 SP-06 | PASS | `sp06_database_privileges.json`、最终 DB 检查 |
| 运行时验收 | **18/18 PASS** | 两次报告：首次 15/18、最终 18/18 均保留 |
| 单元测试 | **21 passed** | `evidence/t3a_unit_tests.txt`、`.junit.xml` |
| 静态检查 | Python compile、shell syntax、Compose、JSON 通过 | `evidence/t3a_static_validation.txt` |
| Prometheus 规则/配置 | 11 规则、12 组测试、配置有效 | 运行验收 `monitoring_baseline` |
| Nginx/Alertmanager 配置 | `nginx -t`（nginx 用户）、`amtool check-config` 通过 | 运行验收及最终检查 |
| npm production audit | 0 vulnerabilities | `dependency_scan_npm_production_audit.json` |
| pip-audit | 33 dependencies，0 known vulnerabilities | `dependency_scan_pip_audit.json/.txt` |
| OSV 替代扫描 | 已在 6 个镜像执行；有未修复严重/高危 | `osv-*.json`；安全扫描报告 |
| 完整镜像 CVE 扫描 | **未完成** | `security_scan_tool_attempts.txt` |
| 停止态 | T3-A 容器/网络已移除，卷/备份保留；旧服务未变 | 实施总结/最终检查 |

## 三、单元测试（21 项）

命令（运行时环境已停止，测试不依赖运行容器）：

```sh
# 在具备项目测试依赖的 Python 环境中运行（或使用项目现有 venv 的相对路径）
PYTHONPATH=backend/src python3 -m pytest backend/tests/test_t3a_runtime_support.py deploy/t3a/tests -q
```

- 后端 5 项：`staging` 允许；未知环境拒绝；staging 不启用模型/T2 runtime；JSON 单行可解析；异常堆栈不破坏 JSON。
- deploy 测试 16 项：ops exporter 指标/健康行为；备份恢复工具的目标库/解密/密钥校验/脱敏/OpenSSL 等。
- 结果：`21 passed`，无失败/跳过；JUnit `tests="21" failures="0" errors="0" skipped="0"`，hostname 脱敏。
- 这 21 项不等同于 T2 全量套件；T2 历史 255 项未在 T3-A 新镜像重跑，见未解决问题。

## 四、运行时验收（18/18）

最终报告 `evidence/runtime_acceptance_20270102T145219Z.json`。核心断言与结果：

1. Edge TLS/前端/安全头/HTTP 跳转/静态资源通过。
2. API health/live/ready 与 `environment=staging` 通过。
3. docs/openapi/redoc 不暴露通过。
4. 合成认证、3 任务/3 知识文档、approval API disabled 通过。
5. 限流触发 429 并恢复通过。
6. 按需加密备份/HMAC/摘要/归档自检通过。
7. 监控基线、配置/规则测试、target、备份/证书/磁盘 probe 通过。
8. 日志轮转 64k×3 行为通过。
9. 日志/secret 扫描通过（0 secret 命中）。
10. API/DB/Edge 故障告警与恢复通过；DB 故障下备份失败 rc=1、恢复后备份成功。
11. ops-exporter 故障时独立 alert-sink 接收 target-down 告警通过。
12. 数据库权限不变量通过（API user、owner、负向 DDL）。
13. 坏 Edge 镜像回滚、回滚后日志/secret 扫描通过。
14. 最终 API readiness 与受保护服务未变通过。

首次报告 `evidence/runtime_acceptance_20270102T132054Z.json` 为 15/18：监控规则边界、坏镜像 fixture、最终 Edge 日志采样三项失败；修复后完整重跑 18/18（`runtime_acceptance_20270102T132718Z.json` 也保留为整改前证据）。提交前 fail-closed secret scan 拦截了 `01-roles.sh` 内联 psql 变量写法；改为 `format(%L)` + `\gexec` 并用全新临时 PostgreSQL 验证角色/权限/登录后，在最终代码上再次运行运行验收 **18/18 PASS**（`evidence/runtime_acceptance_20270102T145219Z.json`），随后再次停止并保留卷/备份。详见[异常记录](./AIC001_TECH_CENTER_T3A_STOP_POINT_CHECKS_AND_EXCEPTION_RECORD_20270102.md) E-18 与 `evidence/role_init_retest.txt`。

## 五、基础设施与安全测试

- **SP-02 隔离**：internal 后端无出网；Edge 实际镜像探针 `INTERNET_EGRESS=BLOCKED`、`HOST_ACCESS=BLOCKED`、`API_DNS=OK`；无 Docker Socket/privileged/host namespace；只读根；仅 Edge 受限 cap；端口仅 loopback；最终隔离检查 rc=0。
- **SP-03/06 数据库**：新库/新卷/三角色；`t3a_app` API 运行连接；NOINHERIT/非超级用户；38 表 owner；负向 CREATE/ALTER/TEMP/ROLE 拒绝；备份角色无 INSERT。旧 55433 未修改。
- **SP-05 恢复**：空项目新建 restore-db/卷/网络；HMAC/密文 SHA/明文 SHA/逐表指纹 true；38 表/12 行/Alembic 一致；RTO 7.882 s；源备份年龄 143.722 s；临时环境清理无残留。
- **TLS**：本地 CA 验证 HTTPS；TLS1.2/1.3 成功，TLS1.1 拒绝（容器 Python）；最终证书 RSA + SKI/AKI；宿主机 curl 的 TLS1.3 失败是 SecureTransport/LibreSSL 能力限制，不作为服务不支持 TLS1.3 的结论。
- **凭证扫描**：运行时 16 个 secret 文件、早期 27 个交付文件 0 命中；最终交付前对全部文档/证据（含最终索引/校验和）再次扫描，0 命中，见 `evidence/final_secret_scan.txt`。公共证书不属于秘密。
- **受保护服务**：停止前后 8000 API（PID 36223，HTTP 200）与 55433 代理（PID 30569）/既有 DB 健康状态一致；未启停/迁移/修改。
- **控制面**：受保护 Goal 在最终复核时为 paused/disarmed（rev 23、轮次 23/24），定时任务 0 个；未修改 Goal/未恢复自动任务。

## 六、未解决问题与验收阻断项

| 编号 | 未解决问题 | 影响/当前状态 | 需要的处置 |
|---|---|---|---|
| U-01 | 完整镜像 CVE 扫描未完成（Scout 需登录；Trivy 二进制/GHCR 拉取失败） | 无法给出完整镜像漏洞结论 | 授权后重试/换可控网络或安全扫描服务；不得声称已完成 |
| U-02 | OSV 替代扫描发现 129 个唯一 CVE（18 严重/61 高危）；Edge 103 匹配均有 fixed 版本但未升级 | 未修复的高/严重包缺口，阻断安全验收 | 按安全报告修复基础镜像/包、重建并全量重验，或创始人书面风险接受 |
| U-03 | Debian 13 匹配无 OSV fixed 事件 | API/ops-exporter 的修复目标未知 | 查 Debian 安全公告/上游补丁，决定升级基础镜像版本 |
| U-04 | Prometheus/Alertmanager 无包数据库，未做完整镜像/二进制扫描 | 监控组件安全覆盖不足 | 完整镜像扫描/供应链审查 |
| U-05 | T2 历史全量 255 项未在 T3-A 新镜像重跑 | 不能将 T2 旧验收视为新镜像全量回归 | 后续在隔离测试库重跑；生产前必须回归 |
| U-06 | 运行环境只有单机本地；无 PITR、异地备份、KMS、外部通知/监控 watchdog | 不是生产/DR 级 | T3-B/C/T3-APR-06/07/08 等专项 |
| U-07 | 恢复仅验证数据/结构，不重连 API 做应用 E2E，无自动主库切换 | 恢复数据正确不等于业务切换 SLA | 如需要另立专项 |
| U-08 | 未做长时浸泡/容量/高并发/磁盘满/网络故障/证书过期/密钥轮换/渗透测试 | 只证明小型 T3-A 功能和受控故障路径 | 生产前专项验证 |
| U-09 | 本地 CA 手工续期、无 ACME/域名/ICP；Edge root 初始化例外/无网络 ACL | 访问与证书边界非生产级 | T3-B/C 及管理员访问专项 |
| U-10 | precheck 写 `example.invalid`，实际为通过校验的 `example.com` | 历史文档不一致 | 已在异常记录追加披露；不修改已提交 precheck 历史正文 |
| U-11 | 无 CI/CD、无镜像签名/SLSA/SBOM | 手工执行/本地证据 | 后续发布工程；详见风险 R-T3A-12/15 |

## 七、验收结论

- T3-A 的受控运行/故障/恢复测试通过，具备可审查的本地实现与真实证据；**但完整镜像扫描未完成、OSV 严重/高危项未修复，当前不具备安全验收签收条件。**
- 本报告不构成创始人验收或生产批准。建议顺序：先修复或书面接受安全风险 → 重验 → 独立审查 → 创始人正式验收 → 再讨论 T3-B/C/T4。
- 在正式验收前不自动进入后续阶段、不启用真实模型/工具/worker/n8n、不恢复 S5/自动任务、不进行生产/云/预算操作。
