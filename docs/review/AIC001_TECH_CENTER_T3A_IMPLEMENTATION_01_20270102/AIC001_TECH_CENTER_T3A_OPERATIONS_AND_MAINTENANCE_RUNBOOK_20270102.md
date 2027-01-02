# AIC-001｜技术中心 T3-A 运维与维护手册

- 文件 ID：`AIC001-T3A-OPERATIONS-MAINTENANCE-RUNBOOK-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 适用范围：本地/Linux 隔离暂存项目 **`aic001-t3a`** 及其独立恢复演练项目 `aic001-t3a-restore-*`。
- 状态：T3-A 已实施，处于等待独立审查与创始人验收阶段。
- **禁止范围**：本手册不授权生产部署、云资源、T3-B/C、T4、S5/自动任务恢复、平台运维角色、新数据库结构、旧 8000/55433 的操作或现有密钥变更。所有操作只对 T3-A 独立资源执行。
- 关联：[架构/部署说明](./AIC001_TECH_CENTER_T3A_ARCHITECTURE_DEPLOYMENT_AND_CONFIGURATION_20270102.md) · [测试报告](./AIC001_TECH_CENTER_T3A_TEST_REPORT_AND_UNRESOLVED_ITEMS_20270102.md) · [风险/限制](./AIC001_TECH_CENTER_T3A_RISKS_AND_INCOMPLETE_ITEMS_20270102.md)

## 一、基本约定

```sh
export T3A_RUNTIME_DIR="${T3A_RUNTIME_DIR:-$HOME/AIC001-T3A-Runtime-20270102}"
cd <AI-Company repository root containing deploy/t3a/>
```

- Compose 入口：`deploy/t3a/scripts/compose.sh`。它固定 `--project-name aic001-t3a --file deploy/t3a/compose.yaml`，拒绝在 no provisioned runtime 下运行。
- 宿主仅公开：
  - `127.0.0.1:8080`（HTTP 健康/跳转）
  - `127.0.0.1:8443`（HTTPS，T3-A 本地 CA 证书）
- 不要把本手册的 `docker compose` 命令替换成既有 `deploy/minimal`、`aic001-minimal` 或旧 55433 数据库。
- 所有密钥/口令/Token 只在运行时目录或容器 secret 中；不要复制到终端参数、报告、聊天或提交。
- 容器日志不会自动脱敏未知业务数据；不要把真实用户数据放入 T3-A。当前数据必须是合成/匿名数据。

## 二、查看状态、健康与端口

```sh
deploy/t3a/scripts/compose.sh ps
deploy/t3a/scripts/compose.sh logs --no-color --tail 200 api edge db backup
curl --cacert "$T3A_RUNTIME_DIR/secrets/tls_ca_cert" \
  https://127.0.0.1:8443/api/v1/health
curl --cacert "$T3A_RUNTIME_DIR/secrets/tls_ca_cert" \
  https://127.0.0.1:8443/api/v1/health/ready
curl --cacert "$T3A_RUNTIME_DIR/secrets/tls_ca_cert" \
  https://127.0.0.1:8443/healthz
```

- `/api/v1/health` 返回 `environment: staging`、`database: ok`。
- `/api/v1/health/ready` 返回 `status: ready`、`worker_required: false`。
- 正常情况下 DB/API/Prometheus/Alertmanager 均不应有宿主端口；`lsof -iTCP:8000/55433` 仍属于既有服务，不能用于 T3-A 验证。
- `migrate` 是一次性正常退出容器；`compose ps` 中 exited 0 可正常。

受保护的既有服务只读核对（不要重启/修改）：

```sh
curl -sS -o /dev/null -w 'old-api-health=%{http_code}\n' http://127.0.0.1:8000/api/v1/health
docker ps --format '{{.Names}} {{.Status}}' | grep aic001-minimal-db-1
```

## 三、首次部署、日常启动与停止

### 3.1 首次/空运行时

```sh
deploy/t3a/scripts/provision-runtime.sh
deploy/t3a/scripts/compose.sh build
deploy/t3a/scripts/compose.sh up --no-start
deploy/t3a/scripts/check-isolation.sh
deploy/t3a/scripts/compose.sh up -d --no-build
deploy/t3a/scripts/compose.sh ps
```

`up --no-start` 建立项目网络/卷/容器但不启动；`check-isolation.sh` 是 SP-02 隔离验证。`up -d` 会启动 `db`，`migrate` 在 `db` healthy 后执行 `alembic upgrade head`，随后启动 API；Edge 等 API healthy 后启动。正常启动包含一次性迁移，已处于 head 时不再变更结构。

### 3.2 合成数据

仅在全新空库中执行一次/幂等重复执行：

```sh
python3 deploy/t3a/scripts/seed-synthetic.py
```

只通过 `https://127.0.0.1:8443` 写合成创始人、3 个合成任务、3 篇合成知识文档；不调用模型，T2 runtime/approval/tools 保持关闭。脚本不输出密码/Token。API 的 EmailStr 校验拒绝 `.invalid` 和 `.test`，因此实际合成创始人使用 RFC 2606 文档域名 `t3a-founder@example.com`；不含真实用户数据。

### 3.3 停止/保留数据

```sh
deploy/t3a/scripts/compose.sh stop
```

保留容器/网络/卷，便于审查与恢复。`compose.sh down` 会移除容器/网络但默认保留 named volume 和宿主备份；再次启动前仍需确认运行时密钥/备份存在。**不要**对主项目执行 `down -v`，除非已按照 SP-06 清理清单确认只含 T3-A 数据且创始人同意清除 T3-A 暂存数据并已留存备份。

不要运行 `docker system prune`、`docker volume prune`、无过滤 `docker rm`、`docker rmi` 或宿主历史目录清理。

### 3.4 受控数据库变更/发布（当前无新迁移）

T3-A 不应新增迁移/表/字段。若未来另有明确授权的新版本：

1. 先保留当前镜像 ID/摘要、Git 提交、Alembic head、备份与恢复演练报告。
2. 做发布前加密备份并验证 manifest/指纹。
3. 在 T3-A 自己的隔离 DB 上跑迁移（`t3a_migrator`）；不使用旧 55433。
4. 启动新 API/Edge，验证 readiness/关键 API/合成数据。
5. 失败时按“版本回滚”回退镜像/前端并恢复。数据库结构回滚在 T3-A 没有自动 down 迁移；需通过新建恢复环境验证后另行批准，不直接覆盖主库。
6. 生产数据库迁移、回滚、PITR、HBA/角色属后续专项。

### 3.5 版本回滚（T3-A）

- 发布前记录并保留旧镜像标记：`docker image inspect <image> --format '{{.Id}} {{json .RepoDigests}}'`。
- 新版本 health/冒烟失败时：

  - 停止 T3-A API 和 Edge（`compose.sh stop api edge`）。
  - 将已保留的旧镜像 ID 重新标记为对应的 `aic001-t3a-api:local` / `aic001-t3a-edge:local`（或从上一提交重建）；不要删除新镜像，保留现场。
  - `compose.sh up -d --no-build api edge`，随后验证 `/health/ready`、/healthz、关键只读接口和合成数据。
  - 若 Edge 静态资源/证书配置有问题，可单独重建 Edge；如果只有前端问题，不改变 DB/API。
- T3-A 不采用自动蓝绿/滚动发布；更新是本地维护窗口式重建。任何生产发布/回滚策略需要 T3-B/C 专项批准。
- 保留新镜像/日志/失败记录用于复盘；不要用清理证据来“修复”失败。

### 3.6 回归测试入口

```sh
deploy/t3a/scripts/check-isolation.sh            # SP-02，含实际 Edge 镜像防火墙探针
python3 deploy/t3a/scripts/check-database-privileges.py  # 数据库角色/权限/负向 DDL
python3 deploy/t3a/scripts/runtime-acceptance.py # 运行态、故障、备份、告警、回滚、日志/密钥扫描
deploy/t3a/scripts/restore-drill.sh              # SP-05 真实恢复演练
deploy/t3a/scripts/compose.sh exec -T -u nginx edge nginx -t
deploy/t3a/scripts/compose.sh exec -T prometheus promtool test rules /etc/prometheus/alert-rules.test.yml
```

`runtime-acceptance.py` 只操作 `aic001-t3a`，会主动停止/恢复 T3-A API、DB、Edge 和 exporter，并临时构建失败回滚测试镜像；**不得在既有服务或生产环境上运行**。验收结束后它恢复所有 T3-A 服务并生成 JSON 报告到运行时目录。执行前应确保没有其他重要的 T3-A 业务写入。

## 四、日志

```sh
deploy/t3a/scripts/compose.sh logs --no-color --tail 200 api
deploy/t3a/scripts/compose.sh logs --no-color --tail 200 edge
deploy/t3a/scripts/compose.sh logs --no-color --tail 500 db backup
```

- Docker `json-file` 在宿主 Docker Engine 中集中存储；每服务上限 10 MiB、最多 3 个文件。
- Edge 的非 root Nginx 将 access/error 写入 tmpfs FIFO，由同一 UID 的非 root FIFO 转发进程继承 stdout/stderr 写入 Docker 日志驱动；没有新增宿主日志文件。
- API 运行日志由 `JsonFormatter` 输出单行 JSON；知识审计等已有 JSON stderr 保持结构化。
- Edge 访问日志为 JSON；`/var/log` 错误/启动文本可能为 Nginx 原生文本格式。
- PostgreSQL/备份/监控组件保留原生文本日志。
- 无 Edge 日志查询入口、无远程日志/长期存储；本轮只验证本地 Docker 访问控制。
- 日志敏感数据检查由 `runtime-acceptance.py` 只报告是否发现 T3-A secret 值，不打印值；如发现任何泄露，停止扩展、保留现场、轮换受影响的新 T3-A 凭证并报告（不触碰既有密钥）。

## 五、监控与告警

Prometheus/Alertmanager/exporter/alert-sink 均只在内部网络；不要为方便而发布端口。

内部查询示例（在 `alert-sink` 容器内执行 HTTP 请求；只输出请求结果）：

```sh
# Prometheus targets
deploy/t3a/scripts/compose.sh exec -T alert-sink python -c \
  "import urllib.request; print(urllib.request.urlopen('http://prometheus:9090/api/v1/targets', timeout=5).read().decode())"

# Alertmanager active alerts
deploy/t3a/scripts/compose.sh exec -T alert-sink python -c \
  "import urllib.request; print(urllib.request.urlopen('http://alertmanager:9093/api/v2/alerts', timeout=5).read().decode())"

# 本地告警接收记录（最近交付）
deploy/t3a/scripts/compose.sh exec -T alert-sink python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9100/alerts', timeout=5).read().decode())"

# exporter 指标
deploy/t3a/scripts/compose.sh exec -T alert-sink python -c \
  "import urllib.request; print(urllib.request.urlopen('http://ops-exporter:9100/metrics', timeout=5).read().decode())"
```

- 告警规则：API readiness、DB TCP、Edge TLS、Prometheus exporter target、exporter 探测新鲜度、备份失败/状态缺失/过期、Edge 证书 14 天预警、备份介质磁盘探测/低于 10%。
- Alertmanager 只发到 `alert-sink`（本地 webhook），**没有邮件/IM/SMS**；`T3AMonitoringTargetDown` 的评估依赖 Prometheus/Alertmanager 自身运行。**监控栈自身没有外部 watchdog**；如果 Prometheus/Alertmanager 同时停止，本栈无法自行发出通知。这是 T3-A 的明确限制，T3-B/C 必须增加外部合成监控/云监控。
- `alert-sink` 是独立进程，所以 exporter 停止时仍能接收告警；它只保留最近 50 次内存记录和日志，不作长期审计。
- 日志/监控端口均不对外；请勿将内部查询命令改为公网隧道。

## 六、数据库日常维护

```sh
deploy/t3a/scripts/compose.sh exec -T api python -c \
  "import pathlib, psycopg; dsn=pathlib.Path('/run/secrets/database_url_app').read_text().strip().replace('postgresql+psycopg://','postgresql://',1); print(psycopg.connect(dsn).execute('select current_user, current_database()').fetchone())"
deploy/t3a/scripts/compose.sh exec -T db psql -U t3a_admin -d t3a -c \
  "select rolname, rolsuper, rolcreatedb, rolcreaterole, rolinherit from pg_roles where rolname like 't3a_%' order by 1;"
```

- API 必须连接 `t3a_app`，不是 `t3a_admin`/`t3a_migrator`。不要通过容器环境改 DB URL 来提权。
- 定期运行 `check-database-privileges.py`（已包含在验收脚本/文档命令中）；预期 37 个应用表 + alembic_version、owner `t3a_migrator`、app 无 DDL/TEMP/TRUNCATE/CREATEDB/CREATEROLE。
- 禁止在 T3-A 上 `DROP DATABASE`、删表、TRUNCATE、清空角色、修改 55433 HBA/角色/权限。
- 数据库 admin 密码只用于新建库的初始化和受控维护；生产最小权限/管理员访问是后续专项。
- PostgreSQL 备份/恢复以 `t3a_backup`/admin 在 T3-A 容器内完成；不要向 `55433` 连接/写入。

## 七、备份、校验与恢复演练

### 7.1 按需备份

```sh
deploy/t3a/scripts/compose.sh exec -T backup \
  python3 /opt/t3a/backup_restore.py backup-once
```

成功会打印 `t3a_backup_completed` JSON（无密钥/凭据）；产物位于
`$T3A_RUNTIME_DIR/backups/`，每个备份 ID 有 `.dump.enc`、`.manifest.json`、`.data-fingerprint.tsv`。备份服务本身每 24 小时运行，启动后延迟 30 秒；保留 7 份。

检查：

```sh
ls -l "$T3A_RUNTIME_DIR/backups" | tail -10
# 只检查元数据，不打印密文/密钥：
python3 -c "import json,pathlib; p=sorted(pathlib.Path('$T3A_RUNTIME_DIR/backups').glob('*.manifest.json'))[-1]; d=json.loads(p.read_text()); print({k:d[k] for k in ('backup_id','created_at','alembic_version','table_count','ciphertext_bytes','backup_self_check')})"
```

完整恢复演练必须真实执行，不能只验证文件存在：

```sh
deploy/t3a/scripts/restore-drill.sh
# 或指定某个 backup-id：
deploy/t3a/scripts/restore-drill.sh <backup-id>
```

`restore-drill.sh` 会：

1. 生成全新的恢复 project 名、fresh `restore-db` 容器/volume/internal network；
2. 校验证书文件路径/目标名 `t3a_restore*` 和非空拒绝；
3. 校验 manifest、密文 SHA-256、HMAC、解密后明文 SHA-256；
4. `pg_restore` 到全新库，逐表比对行数与数据 SHA-256、Alembic 版本；
5. 成功后输出 RTO/报告并删除恢复环境；失败则保留现场供调查。

演练报告写入 `$T3A_RUNTIME_DIR/restore-drill-*.json` 与日志文件。不要手工用 `restore-db` 替换主库。主 T3-A 数据库的原地恢复/切换不属于本次已实施自动化能力；如需灾难恢复，先演练+审批+备份当前状态。

### 7.2 失败处理

- 查看 `t3a_backup_failed` 事件、backup-state JSON/last_error、disk/PG 连接与日志；不要绕过校验。
- 如果 DB 处于故障，先按“数据库不可用”手册恢复 DB；DB 恢复后手动 `backup-once` + 验证。
- 备份状态中的失败应保留到下一次成功，再由告警 resolved 记录验证；不要靠删除状态文件掩盖。
- 备份加密密钥/HMAC key 丢失意味着备份不可恢复；不要删除或轮换它们而不保留可解密路径。T3-A 未实现密钥轮换/托管，属专项/后续。
- **T3-A 本地备份目录不是异地灾备**。同一 Mac/同一 Docker VM 故障、勒索、误删/主机丢失会同时影响数据和备份。生产级对象存储、KMS、异地副本需 T3-B/C/TC-APR-07/T3-APR-06。

## 八、证书更新

当前证书有效期 90 天（2027-04-02 到期），本地 CA 不自签 ACME；告警在到期前 14 天触发。推荐提前人工续期：

1. 保留旧证书/私钥的备份副本（不要删除唯一可回滚证书）。
2. 在 `$T3A_RUNTIME_DIR/secrets` 用现有 CA 生成新服务器 RSA 2048 key/CSR/证书；扩展必须包含 `serverAuth`、`subjectKeyIdentifier=hash`、`authorityKeyIdentifier=keyid,issuer`、`basicConstraints=CA:FALSE` 及 SAN `DNS:localhost`、`DNS:edge`、`DNS:t3a.localhost`、`IP:127.0.0.1`。当前 provisioning 脚本使用 RSA CA 3072 / server 2048；不要改用带显式 ECC 参数或缺少 AKI 的证书，Python/OpenSSL 会拒绝。
3. `openssl verify -CAfile tls_ca_cert <new-cert>` 必须 OK；将 new cert + CA 合并为 fullchain，再原子替换 `tls_edge_cert`/`tls_edge_fullchain`/`tls_edge_key`，私钥权限保持 `0600`。重建 Edge **和** ops-exporter（exporter 也挂载 CA secret；不重建会继续用旧 CA 导致 TLS 探针失败）。
4. 重建 Edge 使 Docker secret mount 生效：

```sh
deploy/t3a/scripts/compose.sh up -d --no-build --force-recreate edge
deploy/t3a/scripts/compose.sh ps edge
curl --cacert "$T3A_RUNTIME_DIR/secrets/tls_ca_cert" \
  https://127.0.0.1:8443/healthz
```

5. 验证失败则恢复旧证书/密钥并重建；不要把系统 CA/浏览器信任库改为跳过验证。

本次交付**没有实施自动续期**；证书到期监控告警由规则单测覆盖，真实续期操作未作为 T3-A 必测项。若需自动化 ACME/外部 TLS，属 T3-B/C/域名/TLS 专项。

## 九、故障处理

### API 不可用

1. 确认是 T3-A：`compose.sh ps api edge db`；不得使用旧 8000 API 作为替代判断。
2. 查 `compose.sh logs --tail 200 api`、`docker inspect` 健康/重启计数、CPU/内存/PIDs、磁盘；若 DB 故障转数据库章节。
3. Edge 在 API 不可达时应返回受控 `503 {"reason":"api_unreachable"}`；静态前端/Edge 仍可服务。
4. 若是 T3-A api 容器异常退出：`compose.sh start api`（必要时重建），等待 `/api/v1/health/ready=200`；记录故障/恢复证据。不要停止/重启旧 8000。
5. 若启动失败来自 DB/迁移/配置，不绕过权限或关闭安全检查；保留现场，修复后回归。
6. 检查告警 `T3AApiNotReady` 是否 firing/resolved 并交付到 alert-sink。

### 数据库不可用

1. 只检查 `aic001-t3a` DB 容器：`compose.sh ps db`、`compose.sh logs --tail 200 db`。
2. 查磁盘空间、容器退出原因/健康、Docker Desktop 资源；`pg_isready -U t3a_admin -d t3a` 仅在新 DB 容器内。
3. 在 DB 停止期间，API readiness 应返回 503（Edge 保留 API 的 503 JSON）；备份尝试失败并由 exporter/Alertmanager 产生 `T3ABackupFailed`。
4. `compose.sh start db` 后等待 DB healthy，再验 API ready；必要时 `compose.sh start api`。不要尝试连接/修改 55433。
5. 恢复后手动执行一次成功备份并验证状态；数据损坏/误删时使用恢复演练流程，不直接覆盖主库。
6. 若需要修复 DB 结构/权限/HBA，先停受影响 T3-A 服务，保留日志，按 T3-APR-06/其他专项审批处理。

### Edge 不可用或证书异常

1. 检查 T3-A Edge 容器、日志、证书到期/链、磁盘/tmpfs；确认旧 8000 不被当作替代入口。
2. `T3AEdgeTLSUnavailable` 告警到期前/停机时触发；Prometheus 通过 exporter 独立探测。
3. 证书问题按“证书更新”人工续签；容器/进程问题仅重启 T3-A Edge，等待 8443/healthz/HEALTH。
4. 不要关闭 TLS 校验、不要用 HTTP 口替代 HTTPS、不要把 Edge 绑定到 `0.0.0.0`。
5. 若 Edge 配置/镜像变更导致失败，按 T3-A 版本回滚恢复旧镜像/配置；证据保留。

### 监控不可用

1. `compose.sh ps prometheus alertmanager ops-exporter alert-sink`；查各自日志/磁盘。
2. `ops-exporter` 停止时 Prometheus `up{job="t3a-exporter"}` 应为 0，Alertmanager 产生 `T3AMonitoringTargetDown`；`alert-sink` 独立，仍应收到并记录该告警。
3. 重启 T3-A exporter/Alertmanager/Prometheus，确认 target up、Alertmanager ready、告警 resolved；不要用未授权的外部通知渠道。
4. 如果监控栈整体故障，T3-A 没有外部 watchdog 自动发现；必须人工检查。T3-B/C 需外部合成监控。

### 备份失败或过期

1. 查 `compose.sh logs backup`、`$T3A_RUNTIME_DIR/backups`、backup-state 的 last_error/last_success/last_attempt、磁盘和 DB 连通。
2. 先修复 DB/空间/文件系统/权限；不要删除 manifest/密文或跳过 HMAC/恢复校验。
3. DB 恢复后运行 `backup-once`，确认成功、指纹、告警 resolved；必要时重新执行 `restore-drill.sh`。
4. 备份超过 26 小时未成功会触发 `T3ABackupStale`；T3-A RPO 目标 ≤24h，此目标仅在真实恢复演练和备份状态下有意义，不是生产 SLA。

### 磁盘空间不足

1. 查宿主/Docker VM 可用空间和 exporter `t3a_disk_free_bytes`/`t3a_disk_size_bytes`；确认是 T3-A 备份/日志/DB 卷使用。
2. 只允许删除 T3-A 旧备份中**保留策略之外的 T3-A 前缀三件组**（或让备份服务按配置 prune）；不得删除未知文件、旧工作区/证据或既有容器/卷。
3. 日志轮转由 Docker json-file 配置；不要删除旧 `logs/` 历史证据。数据库卷不要手删。
4. 仍无法安全释放空间时停止备份/写入并报告；不要用未授权扩大磁盘/云资源。

### 版本回滚

见 3.5；T3-A 不存在会自动回退的数据库迁移；失败时保留**现场、日志、镜像和备份**，不要自动清理或继续推进。

## 十、安全检查与凭证处理

- 不读取/打印/复制既有 `.env` 或旧密钥；T3-A 的新密钥仅在运行时目录/secret 中。若要查看当前 secret 文件权限，只查看 metadata，不输出内容。
- 若怀疑 T3-A 新凭证泄露：立即停止暴露面（仅 T3-A Edge/API 等）、保留日志、通知创始人；不修改现有旧密钥/生产凭证；按授权生成新的 T3-A 独立凭证并回归。生产凭证轮换需专项。
- 不创建 `tech-platform-operations` 或其他新角色。T3-A 只能依据已批准组织/工具权限边界运行；本栈不启用 T2 工具/审批/生产 worker/n8n/S5。
- 管理员访问、MFA/SSO/VPN/来源 IP 限制属于后续 T3-APR-08；当前访问控制仅本地宿主 + loopback + 本地 CA + Docker secret 权限。
- Edge 容器镜像配置用户为 root 仅用于启动时配置防火墙；启动后 Nginx 与日志转发均切换为 `nginx` UID 101。需要执行配置测试时用 `compose.sh exec -T -u nginx edge nginx -t`，不要以默认 root 用户覆盖由 nginx 拥有的 pid 文件。
- Edge 的 OUTPUT 防火墙是容器级控制，不是网络级 ACL；它阻止 Edge 自身访问 Internet/宿主服务，并只放行后端 API 子网 TCP 8000。请勿移除 `NET_ADMIN` 或改为 privileged；如 iptables 失败，entrypoint fail-closed，Edge 不应启动。
- 当前无自动秘密轮换/托管；生产 Secret Manager/KMS 与备份密钥轮换需 TC/T3 专项。

## 十一、维护与清理检查表

- 日/使用前：整体健康、DB healthy、备份成功时间/告警、磁盘、证书剩余天数。
- 每周（使用期间）：检查 API/Edge/DB/备份日志，复核异常/告警，确认旧 8000/55433 未被改动。
- 每次变更前：备份+校验、记录 Git/镜像/Alembic/配置版本、确认 change/rollback。
- 每次恢复/重大故障后：真实恢复演练、RPO/RTO 记录、告警交付记录、旧服务不变核对。
- 清理：只清理 `aic001-t3a-restore-*` 的独立演练 project；确认名称/标签/卷后再 `down -v`。不要清理 `aic001-t3a` 主项目卷、既有 `aic001-minimal`、旧工作区、历史证据或未知容器/目录。
- T3-A 测试完成后停止扩展；不自动 T3-B/C/T4、不恢复 S5/原自动任务、不自评 T3 验收。
