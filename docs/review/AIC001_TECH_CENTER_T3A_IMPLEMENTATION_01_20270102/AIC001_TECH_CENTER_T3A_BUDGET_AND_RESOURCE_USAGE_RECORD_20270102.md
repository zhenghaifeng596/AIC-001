# AIC-001｜技术中心 T3-A 预算与资源消耗记录

- 文件 ID：`AIC001-T3A-BUDGET-RESOURCE-20270102`
- 日期：2027-01-02
- 范围：T3-A 本地/Linux 隔离暂存的直接费用与宿主资源观测；不是长期 SLO 或生产容量评估。
- 证据：`evidence/resource_usage.txt`、`evidence/image_identities.txt`、运行验收报告；运行时备份清单。

## 一、费用与授权

| 项目 | 记录 |
|---|---|
| 新增云资源 | 无；未创建/使用任何云服务器、托管 DB、对象存储、KMS、CDN、DNS、域名或 TLS 付费证书 |
| 新增付费软件/服务 | 无；Docker Scout 因需登录未用，未注册/付费；Trivy 仅尝试官方开源发布/GHCR，未使用非官方镜像 |
| 模型调用 | 0；`MODEL_LIVE_CALLS_ENABLED=false`，模型任务/日预算均为 0，真实模型 key 未注入 |
| T3-A 新增直接费用 | **0 元人民币**（本阶段无外部计费资源） |
| 既有预算约束 | 正常总预算仍按既有限制 ≤100 CNY/日；本交付未放宽预算/未批准新支出 |
| 本地条件 | Docker Desktop/Linux VM 使用既有 Mac 主机资源；未采购许可、未评估/计量电力与硬件折旧 |
| 真实成本/账单告警 | 无云账单/成本告警（因无云资源）；若未来出现未批准云费用，应立即停止并报告 |

## 二、镜像占用（大小来自镜像元数据）

| 镜像 | 本机标签/摘要（见证据） | 元数据大小 |
|---|---|---:|
| API | `aic001-t3a-api:local` | 333,012,430 bytes |
| Edge | `aic001-t3a-edge:local` | 101,940,973 bytes |
| Ops exporter | `aic001-t3a-ops:local` | 202,082,739 bytes |
| Backup | `aic001-t3a-backup:local` | 500,049,206 bytes |
| Python 基础镜像 | 固定 digest | 201,931,442 bytes |
| Nginx 基础镜像 | 固定 digest | 91,758,413 bytes |
| Node 构建基础镜像 | 固定 digest | 238,696,274 bytes |
| PostgreSQL 基础镜像 | 固定 digest | 439,872,232 bytes |
| Prometheus | 固定 digest | 481,469,354 bytes |
| Alertmanager | 固定 digest | 106,469,192 bytes |

以上镜像元数据大小合计约 **2.51 GiB**（仅图像内容；不代表 Docker 实际占用的全部磁盘、构建缓存或卷）。运行时目录（secrets/backups/报告）约 1.1 MiB；Docker 命名卷位于 Docker 数据目录，未另行精确计费式统计。停止后卷与镜像仍保留以便恢复/审计。

## 三、运行时资源（停止前空闲快照）

采集时间以 `evidence/resource_usage.txt` 为准（约 2027-01-02T14:10Z），使用 `docker stats --no-stream`：

| 容器 | 内存使用/上限 | 约 CPU |
|---|---:|---:|
| api | 79.04 MiB / 512 MiB | 0.87% |
| db | 33.52 MiB / 640 MiB | 0.76% |
| prometheus | 27.70 MiB / 384 MiB | 0.33% |
| alert-sink | 21.17 MiB / 96 MiB | 0.60% |
| ops-exporter | 21.04 MiB / 128 MiB | 0.66% |
| alertmanager | 18.45 MiB / 192 MiB | 0.00% |
| edge | 14.21 MiB / 128 MiB | 0.23% |
| backup | 13.20 MiB / 256 MiB | 0.01% |
| **8 个运行容器合计** | **约 228.33 MiB** | 近空闲（各容器 <1%） |

- Compose 配置的 9 个服务内存上限合计 2,848 MiB（约 2.78 GiB）；CPU 上限合计约 4.75 core 配额（`migrate` 一次性任务不常驻；这些是上限而不是实际用量）。
- 采集时活动告警 0；日志轮转、备份、Prometheus TSDB 等会随时间改变磁盘/内存用量，未做 24 小时/7 天观测。
- 宿主根文件系统当时显示总量 460 GiB、可用约 358 GiB（4% 使用），宿主为既有 Mac；未据此声称生产容量或 IOPS。
- 恢复演练 RTO 7.882 秒、备份/监控磁盘 probe 均基于本机小型合成库；不可外推为生产性能/容量 SLA。

## 四、资源/成本风险

1. T3-A 的“零新增直接费用”依赖本地既有主机与未计量的本地电力/硬件；不是零总成本，也不是生产 TCO。
2. Docker 镜像/卷、日志、Prometheus TSDB、7 份备份会随长期运行增长；未做生产级容量预测、留存成本核算或清理自动化。
3. 单机资源故障/磁盘满可能同时影响运行与本地备份；T3-A 不能作为生产容量/预算规划依据（R-T3A-01/02/24）。
4. 任何云/区域/对象存储/KMS/监控/域名/付费扫描服务均未批准；若后续需要，先走 TC-APR-07/T3-APR-02～09 等预算与采购边界。
