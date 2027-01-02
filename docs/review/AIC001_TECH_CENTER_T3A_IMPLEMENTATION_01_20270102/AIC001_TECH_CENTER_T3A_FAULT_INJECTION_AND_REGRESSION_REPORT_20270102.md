# AIC-001｜技术中心 T3-A 故障注入、恢复与回归测试报告

- 文件 ID：`AIC001-T3A-FAULT-REGRESSION-20270102`
- 日期：2027-01-02
- 状态：T3-A 范围内故障模拟/恢复/基础回归通过；未正式验收；未做生产级负载或混沌工程。
- 主证据：`evidence/runtime_acceptance_20270102T145219Z.json`（18/18）；首次失败报告 `evidence/runtime_acceptance_20270102T132054Z.json`（15/18）；`evidence/t3a_unit_tests.txt`；恢复/隔离证据。

## 一、运行验收入口与范围

`deploy/t3a/scripts/runtime-acceptance.py` 只操作 `aic001-t3a`，会停止/重建 T3-A 服务并构建一个临时的坏 Edge 测试镜像；不能用于既有服务或生产。最终执行环境为 Mac + Docker Desktop Linux VM，小型合成数据，全部最终 18 项 PASS（约 14:48:02Z 至 14:52:19Z）。

## 二、18 项结果

| 验收项 | 结果 |
|---|---|
| edge_tls_and_frontend | PASS：HTTPS 200、CA 验证、前端资产、安全头、HTTP 308 |
| api_health_environment | PASS：health/live/ready 200、environment=staging |
| docs_and_ops_not_exposed | PASS：docs/openapi/redoc 404，运维路径不暴露 |
| synthetic_auth_and_data | PASS：合成登录与 3 任务/3 文档；approvals 503 禁用 |
| rate_limit | PASS：实际 429 并恢复 |
| backup_on_demand | PASS：38 表、12 行、加密、HMAC/摘要/归档自检 |
| monitoring_baseline | PASS：config/rules/规则测试/备份状态/cert/disk/targets |
| log_rotation_behavior | PASS：64k×3 标记测试，最早淘汰、最新保留 |
| logs_and_secret_scan | PASS：JSON 日志、无 secret 命中 |
| api_outage | PASS：API 停止→503/告警→恢复 |
| database_outage_and_backup_failure | PASS：DB 停止→三告警/备份失败 rc=1→恢复与成功备份 |
| edge_outage | PASS：Edge 停止→HTTPS 不可达/告警→恢复 200 |
| monitoring_target_outage | PASS：exporter 停止→target down 告警交付；sink 独立→恢复 |
| database_privilege_invariants | PASS：API user、37 表、owner、负向 DDL |
| rollback_bad_edge_image | PASS：坏配置镜像失败→良好镜像回滚→健康 |
| logs_and_secret_scan_final | PASS：回滚后日志/secret 再验证 |
| final_api_readiness | PASS：API ready |
| protected_services_unchanged | PASS：前后 8000/55433 PID、HTTP 与 DB 健康一致 |

## 三、故障闭环

1. **API 停止**：Edge 返回 maintenance 503；`T3AApiNotReady` 实际交付；重启后 API/Edge 健康，告警 resolved。
2. **DB 停止**：API ready/Edge 503；`T3ADatabaseUnreachable`、`T3AApiNotReady`、`T3ABackupFailed` 实际触发；按需备份失败 rc=1；DB 恢复后 API ready、备份成功（`20270102T132512207033Z`），告警 resolved。
3. **Edge 停止**：HTTPS 不可达；`T3AEdgeTLSUnavailable` 触发；恢复后 HTTPS 200、告警 resolved。
4. **ops-exporter 停止**：Prometheus target down；`T3AMonitoringTargetDown` 经独立 alert-sink 接收。此测试证明 alert-sink 不依赖被监控 exporter；exporter 恢复后告警 resolved。
5. **坏 Edge 镜像**：使用 `tests/rollback-bad-edge.Dockerfile` 注入无效配置，保留生产启动入口；确认启动失败/健康不可达后回切 good 镜像，恢复健康。记录 good/bad 镜像摘要。

测试期间所有故障均在 T3-A 内部注入，通过停止容器或切换临时镜像完成；没有停止 8000/55433/n8n 或修改其配置。最终 `protected_services_unchanged` 对比通过。

## 四、失败迭代与修复证据

### 4.1 初次运行 15/18

初次 `runtime-acceptance.py` 失败三项，报告保留为 `evidence/runtime_acceptance_20270102T132054Z.json`：

1. `monitoring_baseline`：`T3ADiskSpaceLow` 规则测试取 100/1000 得到恰好 0.10，却预期 `<0.10` 报警；改用 50/1000 并重建/验证通过。
2. `rollback_bad_edge_image`：测试坏镜像额外设置 `USER nginx`，iptables 配置权限失败导致启动失败原因不对；fixture 保留 root 启动入口后重跑通过。
3. `logs_and_secret_scan_final`：回滚后暂无新的 Edge access 记录；脚本在最终扫描前发一个 `/api/v1/health` 请求生成访问记录，重跑通过。

此外，Prometheus 测试规则文件更新后旧单文件 bind mount 显示 stale；force-recreate Prometheus 后规则测试通过。首次恢复演练项目名含大写 `T` 被 Compose 拒绝，修正时间戳格式后真实恢复成功。部署/镜像/防火墙等其他异常记录见[停止点与异常处理](./AIC001_TECH_CENTER_T3A_STOP_POINT_CHECKS_AND_EXCEPTION_RECORD_20270102.md)。

### 4.2 修复后的回归

- 最终 runtime acceptance：**18/18 PASS**，退出码 0。
- 单元测试：**21 passed**（后端 staging/JSON 5 项 + exporter/backup 16 项）。
- 静态检查：Python compile、shell syntax、main/restore compose config、JSON 配置均通过。
- promtool：11 条规则、12 组测试通过；Prometheus/Alertmanager/Nginx 配置有效。
- SP-02 最终隔离复核 PASS；SP-06/数据库 live 复核 PASS；停止前再次运行隔离与权限检查均 rc=0。

## 五、回归覆盖缺口

1. **T2 历史全量测试（255 项）未在 T3-A 新镜像中重跑**；只重跑 T3-A 新增 21 项并做运行态/API 关键验收。不得把 T2 旧验收当作新镜像全量回归（R-T3A-23）。
2. 未做高并发/容量/长时浸泡/磁盘满/CPU 饥饿/网络延迟丢包、监控栈自身故障、证书过期/真实续期、密钥轮换等测试。
3. 未做生产客户端矩阵、公网/域名/TLS/ICP、浏览器兼容、渗透测试/代码审计、供应链签名或 CI 门禁。
4. 未做 DB 恢复后 API 应用级 E2E/自动切换/生产流量切换（R-T3A-17）。
5. 故障测试是受控本地单主机环境，告警接收为本地 sink，不能替代真实值班/外部告警链路。
6. 未重跑全量镜像 CVE 扫描（工具获取失败/登录要求），OSV 替代结果仍是未解决安全项。
