# AIC-001｜技术中心 T3-A 日志、监控与告警证据报告

- 文件 ID：`AIC001-T3A-LOGGING-MONITORING-20270102`
- 日期：2027-01-02
- 状态：T3-A 内监控告警与日志功能实测通过；未正式验收；无外部通知/长期日志存储。
- 证据：`evidence/log_samples.txt`、`evidence/alert_sink_deliveries.json`、`evidence/resource_usage.txt`、`evidence/runtime_acceptance_20270102T145219Z.json`。

## 一、日志

### 1.1 实现

- Docker Engine `json-file` 日志驱动；每服务 `max-size=10m`、`max-file=3`；无 Loki/远程聚合/长期审计存储。
- API：Uvicorn/app 日志使用 `JsonFormatter`，每行一个 JSON 对象；包含时间、级别、logger、消息、异常/堆栈；不读取环境变量、请求头、数据库 URL 或凭证。知识审计既有 JSON stderr 亦为结构化输出。
- Edge：Nginx access/error 为 JSON/文本混合配置，access 日志是单行 JSON；错误日志及部分工具日志保留文本。由于非 root Nginx 无法重新打开 `/dev/stdout`/`/dev/stderr`，Edge entrypoint 在 tmpfs `/tmp/t3a-logs` 创建 access/error FIFO，并由同 UID 的非 root `cat` 转发循环继承 Docker stdout/stderr；这是实测修复，不是沿用常见 root 日志假设。
- DB/监控按各自格式记录，含文本日志；不声称全链路结构化。

### 1.2 验证

- 初始与最终日志/secret 扫描：API 500 行 JSON、0 非 JSON 行；Edge 初始样本 120 行 JSON、60 行其他，最终回归至少 1 行 JSON；日志格式和运行行为符合设计。
- 日志轮转行为测试以 `max-size=64k`、`max-file=3` 注入，确认最早标记被淘汰、最新标记保留，保留约 109,904 字节；证明轮转机制有效。实际生产配置为 10MiB×3，未等待 10MiB 实量滚动。
- 扫描 T3-A 新凭证值与容器配置：`credential_values_found_in_logs=0`、`credential_values_found_in_container_config=0`（运行验收）；最终交付文件另有独立 secret scan。
- API/Edge 访问日志不记录请求体、Authorization 或凭证；日志经 Docker 宿主管理，T3-A 未新增独立宿主日志文件（Edge FIFO 位于容器 tmpfs）。
- 轮转后最早日志会丢失，同一主机故障会同时丢日志；无集中检索、长期保留或 SIEM（R-T3A-10/11）。

## 二、指标与监控目标

- 无特权 `ops-exporter`（UID 10002，只读根，cap_drop ALL）只采集 T3-A 关键信号：API ready、DB TCP、Edge TLS、备份状态/最近成功、证书剩余天数、备份媒体磁盘 probe；不做 node_exporter/cAdvisor/完整宿主内核指标。
- Prometheus 内部抓取 `ops-exporter:9100`，scrape/evaluation interval 5 秒；TSDB retention 7 天；targets 基线为 `t3a-exporter` up。
- 无 Grafana/Loki/cAdvisor/node_exporter；无 metrics 宿主端口/Edge 暴露。
- Prometheus、Alertmanager 自身无 healthcheck；其状态通过运行时基线与本地容器状态查看，不通过公开发布端口；监控栈整体停止无外部 watchdog（R-T3A-04/09）。

## 三、告警规则与测试

### 3.1 规则（11 条）

`T3AApiNotReady`、`T3ADatabaseUnreachable`、`T3AEdgeTLSUnavailable`、`T3AMonitoringTargetDown`、`T3AExporterProbeStale`、`T3ABackupFailed`、`T3ABackupStateMissing`、`T3ABackupStale`、`T3ACertificateExpirySoon`、`T3ADiskProbeFailed`、`T3ADiskSpaceLow`。

### 3.2 配置与规则测试

| 检查 | 结果/证据 |
|---|---|
| `promtool check rules` | 11 rules found；SUCCESS |
| `promtool check config` | 1 rule file；valid；SUCCESS |
| `promtool test rules` | 12 组测试 SUCCESS（含健康不触发/触发/磁盘低阈值边界修正） |
| `amtool check-config` | route/receiver/inhibit 配置有效 |
| Nginx 配置 | 以 `nginx` 用户执行 `nginx -t` 成功（不能用默认 root 覆盖 pid） |
| 运行时 monitoring baseline | PASS：Prometheus target up、probe 正常、backup latest success、state 可用、证书约 89.99 天、磁盘 probe 成功 |

规则测试使用 100/1000 磁盘阈值边界时因恰好 0.10 与 `<0.10` 预期不符，已改为 50/1000 并重跑通过；该缺陷已记录。

### 3.3 实际故障告警交付

- API 停止：Edge maintenance 503，`T3AApiNotReady` 告警实际交付；恢复后 API/Edge 健康、告警 resolved。
- DB 停止：Edge ready 503；`T3ADatabaseUnreachable`、`T3AApiNotReady`、`T3ABackupFailed` 实际触发；按需备份失败 rc=1；恢复后备份成功（`20270102T132512207033Z`）且告警 resolved。
- Edge 停止：HTTPS 不可达；`T3AEdgeTLSUnavailable` 实际触发并恢复。
- ops-exporter 停止：`T3AMonitoringTargetDown` 实际交付，证明 alert-sink 独立于 exporter；exporter 恢复后 target up 并 resolved。
- 告警通过 Alertmanager 本地 webhook 发送到**独立 alert-sink**；交付样例见 `evidence/alert_sink_deliveries.json`。没有外部 email/IM/SMS、值班或监控栈外部 watchdog；这些属于 T3-APR-07 后续。
- 停止前最终监控基线 PASS，活动告警在最终资源快照/验收恢复后为 0；最终容器/网络在 stop 后移除、监控数据卷保留。

## 四、结论与局限

1. T3-A 已具备可验证的本地日志、最小指标、规则单测和故障告警闭环；不能外推为完整 SRE/生产监控。
2. 监控/告警仅本地；没有长期日志、集中审计、外部通知、SLO/容量预测、端到端合成外部探测。
3. Prometheus/Alertmanager 无包数据库，无法用 OSV 包级方式扫描；其静态二进制/镜像亦无完整 CVE 扫描，列入安全扫描未解决项。
4. 日志轮转与故障告警已真实演练，但未做高负载下日志丢失/告警风暴/长期稳定测试。
