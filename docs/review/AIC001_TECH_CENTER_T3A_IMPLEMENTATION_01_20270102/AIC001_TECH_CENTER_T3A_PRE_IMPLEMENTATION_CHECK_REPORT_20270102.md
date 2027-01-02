# AIC-001｜技术中心 T3-A 实施前置检查报告（SP-01）

- 文件 ID：`AIC001-T3A-PRE-IMPLEMENTATION-CHECK-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 检查完成时间：2027-01-02 19:48（Asia/Shanghai）
- 阶段：**T3-A-0 / SP-01**
- 结论：**PASS（关键检查全部 PASS，允许进入 T3-A 实施；SP-02～SP-06 仍须逐个通过）**
- 授权：创始人已正式批准 **T3-APR-01：T3-A 本地/Linux 隔离暂存环境建设**。
- 实施分支：`tech-center-t3a-implementation-20270102`
- 实施基线：`plan-tech-center-t3-20270102` / `04aba9a626ed458cfff817badce67a6dd2726475`
- 性质：只读前置检查记录；本报告不构成 T3 正式验收、不构成生产部署、不构成云/生产专项批准。
- 关联：[T3 方案总索引](../AIC001_TECH_CENTER_T3_PLAN_01_20270102/AIC001_TECH_CENTER_T3_PLAN_INDEX_20270102.md) · [T3-A 实施授权申请](../AIC001_TECH_CENTER_T3_PLAN_01_20270102/AIC001_TECH_CENTER_T3_IMPLEMENTATION_AUTHORIZATION_APPLICATION_20270102.md) · [T3 测试计划](../AIC001_TECH_CENTER_T3_PLAN_01_20270102/AIC001_TECH_CENTER_T3_TEST_PLAN_AND_FORMAL_ACCEPTANCE_CRITERIA_20270102.md)

## 一、授权与范围核验（PASS）

### 1.1 已批准范围

- 仅批准 **T3-APR-01：T3-A 本地/Linux 隔离暂存环境建设**。
- 允许在隔离暂存环境进行：Edge/TLS、前端静态、API 容器、PostgreSQL 18 隔离容器、备份与恢复、监控/日志/告警、数据库最小权限、安全加固、故障/回滚演练、合成数据和实施证据。
- 允许使用独立生成、独立存储的 T3-A 测试凭证；不得复用任何现有密钥。
- 允许在新建隔离数据库验证运行时/迁移/备份角色权限；不允许改动既有数据库结构或 HBA。

### 1.2 本次未获授权 / 禁止执行

| 事项 | 状态 | 本次边界 |
|---|---|---|
| T3-B 云端暂存 | 未批准 | 不采购、不部署 |
| T3-C 正式生产 | 未批准 | 不部署生产，不接触生产数据 |
| T4 独立运行 | 未批准 | 不启动 |
| S5 生产自动化 | 暂停/未批准 | 不恢复 |
| 原持续自动任务 | paused/disarmed | 不恢复、不修改 |
| TC-APR-06 平台运维角色 | 未批准 | 不创建 `tech-platform-operations` 或其他新角色 |
| TC-APR-07、T3-APR-02～08 | 未批准 | 不请求、不执行云/生产/域名/ICP/生产密钥/生产数据迁移/生产模型等 |
| 既有 8000 API | 受保护 | 不停止、不重启、不修改、不用于 T3-A 验收 |
| 既有 55433 数据库 | 受保护 | 不连接用于变更、不迁移、不删除、不改角色/权限/HBA |
| n8n / 生产 worker | 未运行/未批准 | 不启动、不修改 |
| 现有密钥/凭证 | 受保护 | 不读取内容、不打印、不复制、不修改、不轮换 |
| T2 生产工具执行 | 未批准 | 不启用、不扩大 |
| 数据库结构 | 禁止变更 | 不新增迁移、表、字段；仅在新隔离库建角色与授权 |
| 云资源/付费服务 | 未批准 | 不购买；T3-A 新增云成本为 0 |
| 正式生产部署 | 未批准 | 不执行 |
| T3 正式验收 | 由创始人决定 | 不自行宣布通过 |

### 1.3 禁止操作清单（写入实施记录）

1. 不读取、打印、复制、修改、轮换现有任何密钥/凭证；不查看 `.env` 值。
2. 不停止、重启、修改、删除或占用既有 8000 API、55433 数据库、数据库卷或其角色/权限/HBA。
3. 不对既有数据库执行迁移、备份恢复、删除、清理或任何写入。
4. 不创建未批准的组织角色/工具权限；不启用生产工具、worker、n8n 或 S5。
5. 不购买云资源、不新增付费服务、不访问生产云账户、不启用生产模型调用。
6. 不使用 `git add -A`，不覆盖/重置/清理主工作区与历史分支，不修改 T2/T1/T3 方案历史证据。
7. 不把 T3-A 备份描述为生产级异地灾备；不把同机 Docker 卷或同机目录当作异地副本。
8. 不把计划、模拟或测试替身写成真实部署/真实告警/真实恢复。
9. 不在未取得专项授权时新增表/字段/迁移、改变认证/HBA、创建生产管理员/运维角色。
10. 不在完成 T3-A 后自动进入 T3-B/C/T4、不恢复 S5/原自动任务、不自行 T3 验收。

### 1.4 受保护自动化状态（只读）

- 受保护 Goal：`goal-bc73001c-92e1-4355-89ea-7f7c7b635d46`，仍为 `paused` / `activation=disarmed`，revision 23，rounds 23/24；本次不修改。
- 定时任务：0 个；本次不创建、不恢复。
- T2 正式验收缺口：继续按已验收事实记录，不补造独立验收分支/提交，不修改 T2 历史证据。

## 二、Git 与源码基线核验（PASS）

### 2.1 基线与工作区

| 项目 | 核验值 | 结论 |
|---|---|---|
| 实施唯一基线 | `plan-tech-center-t3-20270102` @ `04aba9a626ed458cfff817badce67a6dd2726475` | 与本指令一致 |
| 基线提交父提交 | `9df79f724a4c2f654e7d6f9f209d439563348cfa`（T2 最新代码基线） | 与已验收 T2 代码一致 |
| 基线 tree | `5638d24bdc5f61ce9baeba9d606cf79ab617b3f9` | 与 T3 方案文档树一致 |
| 远端 T3 方案分支头（GitHub API 只读） | `04aba9a626ed458cfff817badce67a6dd2726475` | 与本地一致 |
| 主工作区当前分支/HEAD | `main` @ `c5babc514b0ad7b02c3e7bb6315f3913da36d859` | 不使用 |
| 主工作区未提交变更 | 407 项（均保留现场） | 不清理、不覆盖、不纳入本次提交 |
| 实施工作树 | `/private/tmp/aic001-t3a-impl`（独立 worktree，工作区干净） | 与主工作区和历史分支隔离 |
| 新建实施分支 | `tech-center-t3a-implementation-20270102` @ `04aba9a…`（仅建立分支，尚未写实现代码） | 符合独立实施分支要求 |

既有历史引用（只核对，不修改）：

- T2 实现：`tech-center-t2-implementation-20270102` = `bd506a6eaf7137c2a07b6c78a419783a1f2db859`
- T2 审批事务修复：`tech-center-t2-approval-consume-fix-20270102` = `9df79f724a4c2f654e7d6f9f209d439563348cfa`
- T2 授权：`refs/remotes/aic001/t2-authorization` = `c17b4628e1f6c901269ddfe319f3201044987a59`
- T1 验收：`refs/remotes/aic001/t1-acceptance` = `a7664afab444d775a846a0f45d1cc944d662c53e`
- S5/T4/T3-B/C 未纳入本次实施；不改变历史分支。

### 2.2 既有部署资产哈希（基线 commit 上只读计算）

| 文件 | SHA-256 |
|---|---|
| `deploy/minimal/api.Dockerfile` | `f5bae40a546f79421ae833eb66b04ee57a87f114b008910a2b1d35ef600335fb` |
| `deploy/minimal/api.Dockerfile.dockerignore` | `5e9a2f427f317a72360de2a2d6bac9f3b41acab35dcdb492450bc67386c8a6e0` |
| `deploy/minimal/compose.yaml` | `b51d0c3e3517bd0358d309389467737f763eb82d8bffacf7241f393b73696277` |
| `deploy/minimal/.env.example` | `eb9c7b2ad0a4323a19556a5522215d824558e53a08f694f4a553d9db4955c1b4` |
| `deploy/t2-sandbox/Dockerfile` | `6162e05e880cbd3ab2eeb02acf74ae2d51fa0be928bc187956db3cb765c1fb75` |

上述文件在本次实施中保持不改；T3-A 使用独立的 `deploy/t3a/`。

### 2.3 既有文件与用户数据边界

- 主工作区 `AI-Company` 的 407 项未提交变更来源不明且包含既有用户数据/运行产物；本次不使用、不暂存、不提交。
- 既有 `backups/` 17 个文件、约 1.8 MB，为源码/审查归档，不是数据库备份；既有 `logs/` 15 个文件为历史证据；不得作为 T3-A 数据/备份/证据。
- T3-A 使用独立 worktree、独立分支、独立 Docker project、独立网络、独立数据卷、独立运行时目录；不读写既有数据库。
- 运行时根目录计划为 `$HOME/AIC001-T3A-Runtime-20270102`（目前不存在）；密钥、TLS 私钥、备份、测试状态与重新生成脚本分开管理，权限收紧。不在仓库内保存凭证。

### 2.4 本次计划新增/修改的文件（实施前清单）

修改（最小、可回滚、无数据库结构变更）：

- `backend/src/ai_company/config.py`：增加 `APP_ENV=staging`，避免把本地暂存误标为生产。
- `backend/src/ai_company/logging_json.py` 新增、`deploy/t3a/api-logging.json`：为 T3-A API 运行日志提供结构化 JSON formatter。
- `backend/tests/test_t3a_runtime_support.py` 新增：覆盖 staging 标记与 JSON 日志 formatter，不访问既有数据库/密钥。

新增部署资产（独立 `deploy/t3a/`，不修改 `deploy/minimal/`）：

- `compose.yaml`、`compose.restore.yaml`
- `api.Dockerfile`、`edge.Dockerfile`、`ops.Dockerfile`、`backup.Dockerfile` 及对应 `.dockerignore`
- `api-entrypoint.sh`、`api-logging.json`、`requirements.lock`
- `edge/nginx.conf`
- `db-init/01-roles.sh`
- `monitoring/prometheus.yml`、`monitoring/alert-rules.yml`、`monitoring/alert-rules.test.yml`、`monitoring/alertmanager.yml`
- `ops/ops_exporter.py`、`backup/backup_restore.py`
- `scripts/provision-runtime.sh`、`scripts/compose.sh`、`scripts/seed-synthetic.py`、`scripts/check-isolation.sh`、`scripts/restore-drill.sh`、`scripts/acceptance.py`
- `tests/test_ops_exporter.py`、`tests/test_backup_restore.py`
- `README.md`

文档：本目录下按交付要求编制实施总结、SP-01 报告、架构/部署、变更清单、起停/回滚、日志监控、备份恢复、数据库权限、凭证隔离、故障回归、预算、停止点、完整测试、风险限制、运维手册、机器证据索引与 SHA-256 清单；原始证据放入本目录 `evidence/`。

### 2.5 基线完整性与非动作

- 本次前置检查只读；未运行任何 T3-A 容器、未创建 T3-A 网络/卷/数据库、未拉取/构建镜像、未读取 `.env` 值、未改主工作区。
- 分支创建与 worktree 是 Git 管理工作，不是代码、数据库或服务变更。
- 允许的后续动作：在新 worktree 构建应用镜像（固定 ECR/quay 摘要）、创建隔离容器/网络/卷、初始化新数据库、生成合成数据、执行新环境的备份恢复和故障回滚演练。

## 三、现有环境与服务核验（PASS，含已知偏差与保护措施）

### 3.1 主机/Docker/Linux 环境

| 项目 | 只读核验结果 | 结论 |
|---|---|---|
| 主机 | macOS 27.0，arm64，10 CPU，16 GB RAM，约 361 GiB 可用磁盘 | 仅为本地开发工作站，不是生产 |
| Docker | Docker Desktop 29.10.2，Compose v5.8.1，aarch64 Linux VM，VM 10 CPU / 约 8 GB | 可用 Linux 容器环境 |
| 独立 Linux VM 工具 | 未发现 limactl / colima / multipass / qemu；使用 Docker Desktop 自带 Linux VM | Docker Desktop Linux VM 即为本地隔离执行环境；不是异地/生产 |
| 磁盘空间 | `/` 与数据卷可用约 361 GiB | 足够完成 T3-A 备份与恢复演练 |
| 默认日志驱动 | `local` | T3-A 将在 Compose 中显式使用 `json-file` + max-size/max-file，用于可核验轮转 |
| 容器 | 仅 `aic001-minimal-db-1` 运行，镜像 `8b91ad9fee48`，PostgreSQL 18.7，健康，`127.0.0.1:55433->5432` | 既有服务，受保护 |
| 其他容器 | 无运行/停止的 T3-A 容器；无 T3-A 网络/卷；非运行容器无 n8n/worker | 隔离项目名可用 |
| 卷/备份 | 约 81 个 Docker 卷；`backups/` 17 个文件 1.8 MB 源码归档；无数据库备份证据 | T3-A 使用独立卷/目录 |
| 资源预算 | 现有工作站支持 2 vCPU/4 GB 目标栈；Docker Desktop 当前 8 GB | 通过资源限制降低占用 |

### 3.2 受保护端口/健康与已知偏差

| 项目 | 检查前状态 | 保护措施 |
|---|---|---|
| 既有 API | PID 36223，宿主 uvicorn，约 4 天前启动，监听 `127.0.0.1:8000`；`/api/v1/health`=200，`/live`、`/ready`=404；OpenAPI 39 路径/45 操作 | 不停止、不重启、不修改；T3-A 不复用、不代理、不作为验收样本 |
| 既有 DB | `aic001-minimal-db-1`，`127.0.0.1:55433`，PostgreSQL 18.7，库 `aic001_min`，Alembic `20261229_0003`，38 张 public 表 | 不连接变更、不迁移、不删除、不改角色/HBA |
| n8n | 5678/5679 无监听，无 n8n 容器 | 不启动 |
| 备用端口 | 8080、8443、55444、18000、19090 等空闲 | T3-A 仅计划使用 `127.0.0.1:8080/8443`；DB/API 不发布宿主端口 |
| 沙箱/worker | 无 T2 沙箱容器、无生产 worker | 不启用 |

**已知偏差及处置（不绕过）：** 既有 8000 API 是旧版本（39/45，缺 live/ready），与 T3 方案记录的 T2 基线（49 路径/59 操作）不一致。该偏差已在 T3 方案现状评估中披露；T3-A 的明确目标就是在隔离环境部署固定版本而不是修复/重启既有服务。处置：T3-A 不依赖旧 API（日志、健康、监控全部使用新容器）；旧 API/DB 保持不动；T3-A 验收只使用新栈提交/镜像摘要/健康端点。若实施中发现需要修改/启停旧服务才能继续，立即停止并升级。该偏差不阻止 T3-A 独立建设。

### 3.3 镜像与软件供应链可达性

| 项目 | 核验 | 结论 |
|---|---|---|
| Docker Hub `registry-1.docker.io/v2/` | 网络探测失败 | 不使用 Docker Hub 标签 |
| ECR Public / GHCR / Quay / PyPI / npm | ECR 401（需令牌）、GHCR 401（需令牌）；Quay 可读；PyPI/npm 200；GitHub API 200 | 构建镜像可经 ECR/quay；Docker 构建期需访问 PyPI/npm/Quay/ECR |
| 固定基础镜像 | Python `public.ecr.aws/docker/library/python@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f`；PostgreSQL `public.ecr.aws/docker/library/postgres@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5` | 已存在/可核验摘要 |
| Edge/前端基础镜像 | `public.ecr.aws/docker/library/nginx:1.29-alpine`、`node:24-alpine`、`node:22-alpine` 的 manifest 可读 | 实施时固定实际多架构/平台摘要 |
| 监控镜像 | `quay.io/prometheus/prometheus:v3.8.0` 摘要 `sha256:d936808bdea528155c0154a922cd42fd75716b8bb7ba302641350f9f3eaeba09`；`quay.io/prometheus/alertmanager:v0.28.1` 摘要 `sha256:27c475db5fb156cab31d5c18a4251ac7ed567746a2483ff264516437a39b15ba` | 固定镜像摘要；本地轻量 exporter 替代 node_exporter/cAdvisor，避免 Docker Socket/宿主敏感挂载 |
| 备份工具 | PostgreSQL 18.7 官方镜像有 pg_dump/pg_restore/psql，但无 OpenSSL/Python；Python 基础镜像有 OpenSSL/Python 但无 PG 客户端 | 将构建专用备份/恢复镜像：PostgreSQL 18 客户端 + Alpine Python/OpenSSL；Alpine 软件源可达；不引入付费/云服务 |
| 前端锁定 | `frontend/package-lock.json` 存在（lockfile v3） | 使用 `npm ci`；Python 依赖在实施中生成精确 `requirements.lock` |

构建期外部依赖仅用于拉取公开镜像/公开软件源，不需要现有凭证、不调用模型、不产生新增付费服务。Docker Hub 不可达不影响本方案，但实施期间若需要的镜像摘要不可拉取，将改用固定摘要的 ECR/quay 镜像并记录；不得使用未固定 `latest`。

### 3.4 网络与隔离能力（实施前只读）

- 宿主机有 en0 等网络接口；Docker Desktop Linux VM 具有容器网络能力；当前未创建 T3-A 网络。
- 设计约束（SP-02 必须实际验证）：
  - `backend` 网络 `internal: true`，API、DB、迁移、备份工具、Exporter、Prometheus、Alertmanager 仅在此网络；API/DB 不发布宿主端口。
  - Edge 使用独立入口网络并只绑定 `127.0.0.1:8080`、`127.0.0.1:8443`；入口网络禁用 IP masquerade，尽量限制 Edge 出网；若验证发现超出授权的出网/宿主机访问，停止并报告。
  - 禁止 Docker Socket、`--privileged`、宿主根目录/敏感目录挂载、`network_mode: host`、`pid: host`；备份目录是专用运行时目录，不属于系统敏感目录。
  - 不把任何 T3-A 服务默认暴露到 LAN/公网。
- 本项在 SP-02 将以网络/挂载/端口/出网实测复核；若与上述设计不符，停止部署。

## 四、安全与凭证核验（PASS）

- 现有 `.env` 文件存在，权限 `-rw-------`（0600），owner 为本机用户；本次**未读取任何值**。`deploy/minimal/.env` 同样 0600，未读取值。
- 现有密钥、DeepSeek key、JWT secret、数据库 URL 均不复用；T3-A 将生成独立随机数据库密码、JWT secret、备份加密密钥、备份 HMAC 密钥、合成创始人密码和本地 TLS CA/服务器证书。
- 计划使用 Docker secrets/受限文件注入；不在 Compose、镜像、日志、报告、截图、提交或命令行参数中保存明文凭证；API 运行入口只从 `/run/secrets` 读取到进程环境，退出时由容器生命周期销毁。
- 新数据库角色都是**新隔离库内**角色：`t3a_app`（运行时，非 superuser、不能建库/建角色/DDL）、`t3a_migrator`（迁移）、`t3a_backup`（只读备份）；不创建组织角色，不触碰 55433。
- 不挂载 Docker Socket；T2 沙箱/工具保持关闭；`t3a_*` 应用配置显式关闭 T2 runtime/sandbox/tool loop，`MODEL_LIVE_CALLS_ENABLED=false`、模型任务预算 0。
- 合成数据仅通过 T3-A 新栈 API 生成，使用保留域名 `example.invalid`，不含真实用户/生产数据。
- 本机浏览器/系统不安装/不信任 T3-A CA；仅通过 `curl --cacert`/显式信任本地证书验证；CA 私钥只保存在受限运行时目录，不进入运行时容器。
- 安全负面清单：不修改系统信任库、不改认证/HBA（既有）、不轮换现有密钥、不创建生产管理员/平台运维角色、不启用真实模型、不打印凭证。
- 结论：PASS；实施中如发现凭证泄漏或隔离越界，立即按异常升级处理。

## 五、备份与恢复前置核验（PASS）

| 项目 | 计划/结论 |
|---|---|
| 现有数据保护边界 | 既有 55433 数据库、`aic001_min`、既有卷、主工作区与历史证据均不触碰 |
| T3-A 数据目录 | 新 PostgreSQL 数据卷，名称独立于既有 `aic001-minimal-dbdata-20261229` |
| T3-A 备份目录 | 运行时专用主机目录 `$HOME/AIC001-T3A-Runtime-20270102/backups`（权限收紧），挂载给备份服务；与 DB 卷独立 |
| 恢复目标 | 每次演练新建独立 Compose project、独立 PostgreSQL 容器、独立数据卷、独立网络；不复用主 T3-A 数据库，不覆盖任何既有库 |
| 备份格式/加密 | `pg_dump --format=custom`；AES-256-CBC + PBKDF2（单独随机口令文件）；密文 HMAC-SHA256（独立密钥，Encrypt-then-MAC）；明文/密文 SHA-256 与 manifest；错误密钥/篡改必须拒绝 |
| 完整性 | 备份后 `pg_restore --list`、解密校验、SQL 版本/行数与每表数据指纹；恢复后同法比对 |
| 恢复演练 | 必须真实解密并恢复至新隔离容器/新库，验证 Alembic head、表数、数据指纹后销毁演练环境（先留存证据） |
| 备份调度/保留 | 每日逻辑全量 + 启动后首次备份；保留最近 N 份（待实施时写明），失败写状态供监控告警 |
| RPO/RTO | T3-A 目标 RPO ≤24h、RTO ≤4h；实测记录，不把目标写成已完成 |
| 异地/灾备 | **不实现异地副本**；同一台 Mac 的 Docker 卷/目录和 Linux VM 均非异地灾备。T3-B/C 异地对象存储、KMS、PITR 留待专项批准 |
| 磁盘空间 | 361 GiB 可用；合成数据库很小；足够完成多份备份与恢复演练 |
| 保护措施 | 不覆盖既有数据；备份目录仅 T3-A；rollback/清理只指向 T3-A 命名资源；恢复演练目标名称/项目独立并拒绝主库名称 |

## 六、预算与资源核验（PASS）

- 本次 T3-A 定位本地/隔离环境，**不采购任何云资源、不注册域名、不购买 TLS/监控/日志/备份/短信服务**。
- 使用现有工作站、Docker Desktop 已有 Linux 容器环境、现有开源镜像来源（ECR Public/Quay）与公开包源；不产生新云账单。
- 正常运行总预算约束仍为 **≤100 CNY/日**；T3-A 新增直接云费用为 **0**，模型调用关闭，不产生模型费用。若出现任何无法确认的费用或需要付费服务，立即停止并另行申请。
- 资源上限：本机 Docker Desktop 约 8 GB；T3-A 规划 2 vCPU/4 GB 目标栈，各服务设置 CPU/内存/进程限制，总和保持在可控范围；不运行生产 workload、不恢复 n8n/S5。
- 结论：预算条件 PASS；T3-A 成本报告将在实施后按实际资源使用/依赖离线情况补齐。

## 七、SP-01 逐项结论

| 检查项 | 结果 | 说明 |
|---|---|---|
| 授权与范围核验 | **PASS** | 仅 T3-APR-01；其他专项均未批准 |
| 禁止操作清单 | **PASS** | 已写入本报告；实施沿用 |
| Git/源码基线、独立分支 | **PASS** | 基线 `04aba9a`/tree `5638d24`；新分支与主工作区隔离；未提交变更 407 项原样保留 |
| 既有文件/用户数据边界 | **PASS** | 不读取/使用/覆盖既有数据、备份、日志、历史证据 |
| 现有服务/端口只读核验 | **PASS** | 8000/55433 受保护；旁路端口空闲；旧 API 偏差已记录且不阻断隔离建设 |
| Docker/Linux 隔离环境可用性 | **PASS** | Docker Desktop Linux VM 可用；SP-02 实测隔离/挂载/出网后才继续部署 |
| 数据保护/备份恢复前置 | **PASS** | 新卷/目录/恢复目标/加密/校验/空间明确 |
| 安全与凭证 | **PASS** | 不读取现有值；新独立凭证；Docker secrets；无 Docker Socket/敏感挂载 |
| 预算/资源 | **PASS** | 新增云成本 0；总预算上限 ≤100 CNY/日；不确认费用即停止 |
| T3-B/C/T4/S5/自动任务 | **NOT APPLICABLE（未授权）** | 本次不实施 |
| TC-APR-06 平台运维角色 | **NOT APPLICABLE（未批准）** | 不创建；T3-A 由创始人直接授权/Harness 执行 |
| 公有域名/TLS/ICP/云 | **NOT APPLICABLE（未授权）** | T3-A 用本地 CA/loopback，不申请/不购买 |
| 生产模型/工具/worker | **NOT APPLICABLE（未授权）** | 保持关闭/暂停 |

**SP-01 最终结论：PASS。** 授权、源码基线、隔离可行性、数据保护、安全/凭证与预算关键检查均通过；允许按已批准范围进入 T3-A 实施。**SP-02～SP-06 不因 SP-01 通过而豁免**：隔离验证、数据库最小权限、Service 启动/网络暴露、恢复演练、验收测试和清理仍需逐项执行并留证；任何越界或重大冲突立即停止受影响操作。

## 八、后续实施的门禁

1. **SP-02**：创建新 project/网络/卷，核对内部网络无外部路由、API/DB 不发布端口、Edge 仅 loopback 暴露、无 Docker Socket/敏感挂载、无生产数据/密钥访问；未通过不得部署完整应用。
2. **SP-03**：仅在新库执行角色/权限/迁移；验证既有 55433 未变、新库最小权限；不得新增迁移/表/字段。
3. **SP-04**：启动服务前核对端口 8080/8443 空闲与绑定范围、健康/日志/故障路径；Edge/API/DB 监听地址符合计划。
4. **SP-05**：恢复前核对备份 HMAC/签名/完整性、恢复目标为全新隔离环境、不会覆盖既有数据；真实恢复并验证数据。
5. **SP-06**：清点仅 T3-A 资源，保留日志/测试/备份/证据；不得批量清理既有工作区、容器、卷或历史证据；清理范围逐项确认。

- 本报告完成于 T3-A 实施代码/环境变更之前。
- 签名/审批：创始人 T3-APR-01 正式批准；本报告由 Harness 编制，不替代独立审查/正式验收。
