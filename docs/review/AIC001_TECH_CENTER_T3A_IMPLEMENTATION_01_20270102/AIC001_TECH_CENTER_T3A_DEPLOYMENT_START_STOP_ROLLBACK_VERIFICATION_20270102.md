# AIC-001｜技术中心 T3-A 部署、启停与回滚验证

- 文件 ID：`AIC001-T3A-DEPLOYMENT-VERIFICATION-20270102`
- 日期：2027-01-02
- 状态：**T3-A 已实施与验证、未正式验收；最终已停止并保留卷/备份/凭证。**

## 一、部署方式与边界

- Compose 项目固定为 `aic001-t3a`；脚本只针对该 label/项目，不操作既有 `aic001-minimal`、8000 API、55433 数据库或 n8n。
- 运行时目录默认 `$HOME/AIC001-T3A-Runtime-20270102`（权限 700）；不在 Git、镜像或日志中。`secrets/`（权限 700）与 `backups/` 位于该目录。
- 使用本地构建的 API/Edge/Ops/Backup 镜像和固定摘要的基础镜像；不连接 Kubernetes、云、域名/公网或真实模型。
- API 仅内部 8000；DB 仅内部 5432；监控内部网络；宿主仅发布 `127.0.0.1:8080` 和 `127.0.0.1:8443`。最终停止后两端口均未监听。

## 二、实际部署与启动

```sh
cd /private/tmp/aic001-t3a-impl
export T3A_RUNTIME_DIR="${T3A_RUNTIME_DIR:-$HOME/AIC001-T3A-Runtime-20270102}"
deploy/t3a/scripts/provision-runtime.sh
deploy/t3a/scripts/compose.sh config --quiet
deploy/t3a/scripts/compose.sh build
deploy/t3a/scripts/compose.sh up -d --no-build
python3 deploy/t3a/scripts/seed-synthetic.py
```

- 镜像构建成功；Compose 静态检查通过；服务按依赖启动；DB 健康后迁移到 head，API 健康后 Edge 启动。
- 实际服务：`db`、`migrate`、`api`、`edge`、`ops-exporter`、`alert-sink`、`backup`、`prometheus`、`alertmanager`。
- `migrate` 为一次性任务，退出码 0；其余 8 个为长期服务。停止前 `db/api/edge/ops-exporter/alert-sink` 为 healthy，`backup/prometheus/alertmanager` 无 healthcheck 但 running，重启次数均为 0。
- 合成数据：1 个 `t3a-founder@example.com` 创始人、3 个任务、3 篇知识文档、0 agents、0 approvals；内容仅合成，不调用真实模型。
- 最终验证日志：`evidence/runtime_acceptance_20270102T145219Z.json`，起始/结束为 2027-01-02T14:48:02Z/14:52:19Z。

## 三、健康与入口检查

| 检查 | 结果 |
|---|---|
| HTTPS `/`、`/healthz`、`/api/v1/health`、`/health/live`、`/health/ready` | 200；`environment=staging`，ready 返回 database ok、worker not required |
| HTTP | 308 跳转 `https://127.0.0.1:8443/` |
| TLS 校验 | 使用 T3-A 本地 CA 校验通过；TLS 1.2/1.3 通过，TLS 1.1 被拒绝 |
| 前端静态资源 | JS/CSS 200 |
| `/docs`、`/docs/`、`/openapi.json`、`/redoc` | 404（未暴露） |
| 安全头 | CSP、HSTS、X-Content-Type-Options、X-Frame-Options、Referrer-Policy、Permissions-Policy |
| 限流 | 实际触发 429，并在限制后恢复 |
| API 根/健康日志 | 结构化 JSON；无 secret 命中（见监控报告） |

## 四、回滚验证（实际执行）

使用 `deploy/t3a/tests/rollback-bad-edge.Dockerfile` 基于已确认的良好 Edge 镜像注入无效 Nginx 指令，保留生产镜像的 root 启动入口以触发 Nginx 配置失败。脚本在 T3-A 内临时切换到坏镜像，确认：

- 坏镜像启动失败、健康不可达，且没有把坏版本当作健康版本；
- 记录坏/好镜像 ID：bad `sha256:e25805935db4aa2b7051b60563ac064d7ef18ddef8268cbc0f24b1cf06dee2ce`；good `sha256:0166a155470bb1a798071c096e00402608c7f8b95b0c65264a1547622710e931`；
- 恢复 `aic001-t3a-edge:local` 指向 good 镜像并重建 Edge，HTTPS 200、健康恢复，回滚日志有留下；
- 验证项 `rollback_bad_edge_image` PASS；最终 `edge` 镜像 ID 与 `evidence/image_identities.txt` 一致。

回滚测试曾因 fixture 在最后设置 `USER nginx` 导致 iptables 权限不足而非配置失败，已修正 fixture 保留 root 启动入口后重跑通过；该过程记录在异常记录中。回滚验证不是零停机生产发布，期间 Edge 有短时不可用。

## 五、启停命令与最终停止态

启动（仅在需要继续 T3-A 验证时；不自动启动其他任务）：

```sh
deploy/t3a/scripts/compose.sh up -d --no-build
```

停止并保留数据（2027-01-02 已执行）：

```sh
deploy/t3a/scripts/compose.sh down
```

**不要带 `-v`**，否则会删除 T3-A 命名卷。停止后的核验（最终状态）：

| 对象 | 结果 |
|---|---|
| T3-A 容器 | 0 个 |
| T3-A 网络 | 已移除；无残留 `aic001-t3a-internal/ingress` |
| T3-A 端口 8080/8443 | 均未监听 |
| T3-A 命名卷 | 5 个保留（dbdata、backup-scratch、backup-state、prometheus-data、alertmanager-data） |
| 恢复演练项目 | 无残留 |
| 运行时目录 | 保留；7 份备份、secrets、已退役证书归档 |
| 既有 8000 API | PID 36223、HTTP 200，未变 |
| 既有 55433 数据库代理 | PID 30569；`aic001-minimal-db-1` `ff1d25b1…` running/healthy，未变 |

停止后如需重启，须保持运行时目录与本地工作树存在；本交付分支已在目标仓库保留。停止期间无 T3-A 容器运行，服务不可用是预期状态，不是故障。

## 六、已知部署局限

见[风险与未完成事项](./AIC001_TECH_CENTER_T3A_RISKS_AND_INCOMPLETE_ITEMS_20270102.md)：单机本地、无高可用、无异地备份、无外部通知、监控自身无外部 watchdog、无自动证书/密钥轮换、无 CI/CD，以及镜像 CVE 未修复的验收阻断项。
