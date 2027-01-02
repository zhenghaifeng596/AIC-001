# AIC-001｜技术中心 T3-A 架构、部署与环境配置说明

- 文件 ID：`AIC001-T3A-ARCHITECTURE-DEPLOYMENT-CONFIGURATION-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 阶段：T3-A 本地/Linux 隔离暂存（已实施，待独立审查与创始人验收）
- 结论口径：**已实施并验证**、**已实施但尚未充分验证**、**未实施**、**需要后续专项授权**，均按本文件明确区分。
- 依据：[SP-01 前置检查报告](./AIC001_TECH_CENTER_T3A_PRE_IMPLEMENTATION_CHECK_REPORT_20270102.md)、已批准 [T3 方案](../AIC001_TECH_CENTER_T3_PLAN_01_20270102/AIC001_TECH_CENTER_T3_PLAN_INDEX_20270102.md)、创始人 [T3-APR-01 实施授权](../AIC001_TECH_CENTER_T3_PLAN_01_20270102/AIC001_TECH_CENTER_T3_IMPLEMENTATION_AUTHORIZATION_APPLICATION_20270102.md)。
- 性质：T3-A 本地隔离暂存的架构/部署/配置记录；**不是生产架构、T3-B/C 实施、生产级异地灾备或 T3 正式验收**。

## 一、结论摘要

- 在本地 Docker Desktop Linux VM 中部署了独立 Compose 项目 **`aic001-t3a`**，容器、网络、卷、端口、运行时密钥和数据库均与既有 `8000` API、`55433` PostgreSQL、`aic001-minimal` 项目分离。
- 栈包含：Edge（Nginx + Vite 静态前端 + TLS）、FastAPI API 容器、PostgreSQL 18.7、一次性 Alembic 迁移作业、加密备份作业、独立 Prometheus/Alertmanager、只读指标 exporter 与独立本地告警接收器。
- 完成 T3 方案要求的核心 T3-A 能力；**未引入 Kubernetes、Redis、Celery、消息队列、云资源、域名、ICP、外部监控服务或生产 worker/n8n**。
- T3-A 证据只代表本机隔离暂存的真实部署与演练；**不代表 T3-B/T3-C 生产能力**。备份仅为同一台 Mac 上独立的本地加密目录，**不是异地灾备**。
- 由于 Docker Socket 禁止挂载、且无需引入重型宿主监控，T3-A 采用“Prometheus + Alertmanager + 无特权自定义 exporter/独立 alert-sink”的轻量监控实现，**替代**方案中的 node_exporter/cAdvisor/Docker Socket 采集；该替代在 T3-A 范围内由技术负责人决定并在本文披露。
- 日志采用 Docker Engine `json-file` 集中日志与轮转（可选 Loki 未实施）；API 运行日志与 Edge 访问日志为结构化 JSON，Nginx 错误日志/PostgreSQL 日志保留其原有文本格式。**没有外部日志聚合、远程保留或长期审计存储**。Edge 非 root 进程不能重新打开 `/dev/stdout`/`/dev/stderr`，因此 Edge 将日志写入 tmpfs 中的命名 FIFO，由同 UID 的非 root 转发进程继承 stdout/stderr 后写入 Docker 日志驱动。

## 二、目录与文件

### 2.1 版本库内资产

- `deploy/t3a/compose.yaml`：主栈编排。
- `deploy/t3a/compose.restore.yaml`：独立恢复演练环境编排（新项目、新 DB、新卷、新网络）。
- `deploy/t3a/api.Dockerfile`、`api.Dockerfile.dockerignore`、`api-entrypoint.sh`、`api-logging.json`、`requirements.lock`。
- `deploy/t3a/edge.Dockerfile`、`edge.Dockerfile.dockerignore`、`edge/nginx.conf`。
- `deploy/t3a/db-init/01-roles.sh`：仅在新 T3-A PostgreSQL 初始化时执行的角色/权限配置。
- `deploy/t3a/ops.Dockerfile`、`ops/ops_exporter.py`：exporter/alert-sink 双角色进程（由 `T3A_OPS_ROLE` 选择）。
- `deploy/t3a/backup.Dockerfile`、`backup/backup_restore.py`：PostgreSQL 18 客户端 + Python/OpenSSL 的备份和恢复工具。
- `deploy/t3a/monitoring/*`：Prometheus/Alertmanager 配置、告警规则、PromQL 规则单测。
- `deploy/t3a/scripts/*`：运行时凭证生成、Compose 封装、隔离检查、合成数据、数据库权限检查、恢复演练、实时验收。
- `deploy/t3a/tests/*`：exporter/备份工具单元测试。
- 文档证据：本目录及 `evidence/`。

### 2.2 仓库外运行时（不入 Git）

默认路径 `$HOME/AIC001-T3A-Runtime-20270102`，权限模式 `0700`；其中：

- `secrets/`：独立生成的 DB 密码/连接 URL、JWT secret、备份加密/HMAC 密钥、本地 CA 私钥、服务器证书与密钥、合成创始人密码、独立恢复演练管理员凭证。文件权限 `0600`，目录 `0700`。
- `backups/`：主 T3-A 加密全量逻辑备份、manifest、数据指纹；目录 `0755`，密文 `0600`，元数据 `0644`。仅 T3-A 使用，独立于数据库卷。
- `.provisioned`：不含密钥的生成摘要（CA/服务器证书 SHA-256、证书到期时间）。

`secrets/` 从不挂载给 Prometheus、Alertmanager、API 以外的无关服务；CA 私钥**不挂载进任何容器**。各服务只挂载自己需要的 secret 文件。

## 三、组件与数据流

| 组件 | 实现 | 监听/端口 | 关键配置 | 状态 |
|---|---|---|---|---|
| `edge` | Nginx 1.29 Alpine + 多阶段构建的 Vite 前端 | 容器内部 `10080`/`10443`；宿主仅 `127.0.0.1:8080`（HTTP 跳转/健康）与 `127.0.0.1:8443`（HTTPS） | 短时 root 启动：NET_ADMIN/SETUID/SETGID 下应用 OUTPUT 防火墙后降到非 root `nginx`；只读根、cap_drop ALL + 受限 cap_add、TLS 1.2/1.3、本机 CA、CSP/HSTS 等安全头、限流、请求体限制、管理/docs 路径不暴露 | 已实施 |
| `api` | FastAPI 容器镜像，T2 代码基线 + staging 标记/JSON 日志支持 | 仅内部 `api:8000`，不发布宿主端口 | 非 root UID 10001、只读根、cap_drop ALL、无 Docker Socket、Docker secrets 注入、DB 使用 `t3a_app`、模型/T2 工具关闭 | 已实施 |
| `db` | PostgreSQL 18.7，固定 digest | 仅内部 `db:5432`，不发布宿主端口 | 新独立卷；admin 仅初始化；应用/迁移/备份角色最小权限；host HBA `scram-sha-256`；只读根、临时文件 tmpfs | 已实施 |
| `migrate` | 与 API 同镜像、仅使用 `t3a_migrator` | 无端口 | 仅运行 Alembic `upgrade head`；一次性、restart=no；无 JWT/模型密钥 | 已实施 |
| `backup` | PostgreSQL 18 客户端 + Python/OpenSSL 镜像 | 无端口 | 只读根、cap_drop ALL、仅使用 `t3a_backup` 只读角色；每日全量加密备份 + 启动后首次；保留 7 份 | 已实施 |
| `ops-exporter` | 无第三方依赖 Python HTTP exporter | 仅内部 `:9100` | 非 root UID 10002、只读根、cap_drop ALL；探测 API readiness、DB TCP、Edge TLS、备份状态、证书、磁盘；不读备份明文；不挂 Docker Socket | 已实施 |
| `alert-sink` | 与 exporter 同镜像的独立接收器 | 仅内部 `:9100` | 仅接收 Alertmanager webhook，内存保留最近 50 次交付并写结构化日志；与 exporter 独立，因此 exporter 停机时仍可验证监控告警交付 | 已实施 |
| `prometheus` | quay.io Prometheus v3.8.0 固定 digest | 仅内部 `:9090` | 5s scrape/evaluation；规则与测试文件挂载；7 天本地 TSDB；无外部依赖 | 已实施 |
| `alertmanager` | quay.io Alertmanager v0.28.1 固定 digest | 仅内部 `:9093` | 本地 webhook 到独立 `alert-sink`；无外部通知；cluster 禁用；重启持久化本地 volume | 已实施 |

前端不再需要开发服务器：Vite `npm ci && npm run build` 在 Edge 镜像构建阶段完成，静态产物由 Edge 同源提供。生产/暂存同源路径 `/api/v1` 由 Edge 反代 API。

### 3.1 网络拓扑

```text
macOS loopback 127.0.0.1:8443/8080
              |
              v
         edge (backend + ingress)
          / TLS termination, static, /api reverse proxy
         / \
        v   v
   api:8000   (static files in edge image)
      |
      v
   db:5432

internal-only backend network:
  db, migrate, api, backup, ops-exporter, alert-sink, prometheus, alertmanager, edge(backend side)

ingress network:
  edge only
```

- `aic001-t3a-internal-20270102`：`internal: true`；无默认外部网关。
- `aic001-t3a-ingress-20270102`：bridge；`enable_ip_masquerade=false`，仅 Edge 连接；用于发布 loopback 端口。实测该 Docker Desktop 网络仍可经 DNS/NAT 出网，故不能只依赖网络驱动选项。
- 固定 IPAM 子网：backend `172.31.250.0/24`；ingress `172.31.251.0/24`；与现有 Docker 网络不重叠。
- Edge 启动防火墙（容器 OUTPUT 默认 DROP）只允许 loopback、`ESTABLISHED,RELATED`、Docker DNS `127.0.0.11:53`、后端 API 子网 TCP `8000`；Nginx 与日志转发进程均为 UID 101，运行期无 capabilities。Internet 与宿主机服务访问实际探测均为 BLOCKED。
- API/DB/Prometheus/Alertmanager/导出的业务端口均不发布到宿主，也不加入 ingress 网络。
- Edge/API/Frontend 使用同一源站，前端不跨域、不在前端存放任何密钥。
- 运行时验证结果见 [隔离验证报告](./AIC001_TECH_CENTER_T3A_CREDENTIAL_PROTECTION_AND_ISOLATION_VERIFICATION_20270102.md)。

### 3.2 Edge 入口规则

- `/` 及静态资源由 Edge 静态提供；SPA 路由回退到 `index.html`；Vite 哈希资源长期缓存，`index.html` 不缓存。
- `/api/v1/health`、`/health/live`、`/health/ready` 走 API；上游连接失败（502/504）转换为受控 `503 {"reason":"api_unreachable"}`；API 自身 DB readiness 的 503 保留原 JSON。
- 其他 `/api/` 请求限流（20 r/s，burst 40）；上游连接失败/超时（502/504）转换为 503 维护 JSON，应用自身返回的 503 原样保留（例如 T2 审批 API 被配置关闭时）。
- `/docs`、`/docs/`、`/redoc`、`/redoc/`、`/openapi.json` 在 Edge 返回 404；不使用管理/调试路径暴露。
- HTTP 308 跳转到 `https://$host:8443$request_uri`；仅本地 CA 证书，不修改系统信任库。
- TLS：TLS 1.2/1.3、TLS session tickets 关闭、session cache；服务器证书 90 天，由 T3-A 专属本地 CA 签发。
- 安全头：HSTS（1 小时，本地暂存）、CSP（self + 必要 style/img `data:`/`blob:`）、X-Content-Type-Options、X-Frame-Options、Referrer-Policy、Permissions-Policy。未设置 `unsafe-eval`/远程脚本源。
- 请求体上限 32 MiB（应用自身知识上传限制仍为 10 MiB）。

### 3.3 容器加固

- API、exporter、alert-sink、migrate：非 root；全部使用只读根文件系统、cap_drop ALL、`no-new-privileges`。
- Edge：镜像配置用户为 root 仅用于启动时配置 iptables；随后 Nginx master/worker 与日志 FIFO 转发进程全部切到 `nginx` UID 101，运行进程 capabilities 为 0，且 `no-new-privileges` 生效。该 root-init 例外和所需受限 cap_add 已披露。
- DB：官方 PostgreSQL 镜像入口以 root 初始化后降权为 `postgres` 运行；根文件系统只读、临时目录 tmpfs、默认能力保留以支持官方入口初始化数据卷。**该官方入口例外已披露**；数据库无宿主端口、无 Docker Socket、使用新卷。
- backup/restore 工具：以容器内 root 运行（读取受保护备份介质与密钥、在主/恢复 DB 上执行客户端工具），但根文件系统只读、cap_drop ALL、`no-new-privileges`、无宿主根/Docker Socket 挂载。该例外为工具访问独立备份介质所需，已在报告中披露；API 运行进程与 Edge 长驻进程均非 root。
- 每个服务设置 CPU、内存、PIDs 限制；无特权容器、无 host network/PID/IPC、无 Docker Socket。
- Prometheus/Alertmanager 官方镜像默认用户运行，只读根、cap_drop ALL、仅本地 volume 持久化 TSDB/通知状态。
- 所有服务禁 Docker Socket；没有使用 `docker` 命令行/宿主 socket 的运维容器。

### 3.4 端口与暴露

| 宿主 | 容器 | 说明 |
|---|---|---|
| `127.0.0.1:8080` | Edge `10080` | HTTP 健康与到 HTTPS 的 308 跳转；仅 loopback |
| `127.0.0.1:8443` | Edge `10443` | HTTPS 前端/API/健康；仅 loopback；T3-A CA 校验 |
| 无 | API `8000` | 仅 Edge 内部访问 |
| 无 | DB `5432` | 仅内部网络 |
| 无 | Prometheus `9090`、Alertmanager `9093`、exporter/alert-sink `9100` | 仅内部网络，无公开 UI/指标入口 |

不使用宿主 `8000`、`55433`、`5678/5679` 或 `n8n`。

## 四、配置与凭证

### 4.1 非敏感运行配置

| 配置 | T3-A 值/说明 |
|---|---|
| `APP_NAME` | `AI-COMPANY` |
| `APP_ENV` | `staging`（实施分支新增并单元测试；避免误标为 production） |
| `MODEL_LIVE_CALLS_ENABLED` | `false` |
| `MODEL_TASK_BUDGET_USD` | `0.00` |
| `MODEL_DAILY_BUDGET_CNY` | `0.00` |
| `WORKER_REQUIRED` | `false`；无 worker |
| `T2_RUNTIME_ENABLED` / `T2_TOOL_LOOP_ENABLED` / `T2_SANDBOX_ENABLED` | 全部 `false` |
| `TOOL_WORKSPACE_ROOT` / T2 sandbox image | 未设置 |
| `DEEPSEEK_API_KEY` | 不注入；不存在真实模型调用 |
| DB 连接 | `t3a_app`（运行）、`t3a_migrator`（迁移）、`t3a_backup`（只读备份） |
| 备份保留/周期 | 7 份；每 24 小时；启动后 30 秒首次 |
| 日志驱动 | Docker `json-file`，`max-size=10m`，`max-file=3`（备份恢复演练环境 5m/2） |

### 4.2 密钥注入

- 所有 T3-A 密钥均由 `deploy/t3a/scripts/provision-runtime.sh` 使用系统 `openssl rand` 独立生成；**未复用任何现有 `.env`、DeepSeek Key、JWT secret、DB URL 或旧备份目录内容**。
- 使用 Docker secrets（文件方式）挂载到 `/run/secrets`。API 入口在**进程内**读取 secret 到环境变量后 exec Uvicorn，避免将数据库 URL/JWT 放在 Compose `environment` 中。
- DB 管理员密码只通过 `POSTGRES_PASSWORD_FILE`；迁移/备份/应用各自只拿到自己的 URL。
- 现有 `.env` 权限 `0600`，实施未读取其值；T3-A 运行时目录与旧工作区/旧数据库完全分离。
- CA 私钥不进入容器；Edge 只拿服务器私钥与证书链。

### 4.3 本地 CA 与证书

- 生成时：2027-01-02；CA 名称 `AIC-001 T3-A Local Staging CA 20270102`；CA RSA 3072，服务器证书 RSA 2048，含 SKI/AKI/`serverAuth`；SAN：`DNS:localhost`、`DNS:edge`、`DNS:t3a.localhost`、`IP:127.0.0.1`。最终 CA SHA-256 `1072bedf…`，服务器证书 SHA-256 `f44300f4…`；完整值见运行时 `.provisioned` 与验收证据。
- 实施中曾生成 EC 证书（Python 拒绝“explicit ECC parameters”），首次 RSA 证书又缺 AKI；均已在未放行前重新签发并重建 Edge/exporter。旧证书仅归档在受限运行时目录，未用于对外 TLS，不构成生产密钥轮换。
- 证书与 CA 摘要写入运行时 `.provisioned` 并由实施证据记录；私钥不写入 Git、不写入报告。
- 不安装到 macOS 系统钥匙串；浏览器使用临时/受限信任方式；CLI 使用 `--cacert`。
- 证书有效期 90 天，没有自动 ACME/自动续期；到期前告警，需按运维手册续签/替换证书并重建 Edge。此限制属于 T3-A 本地暂存范围。

### 4.4 数据库角色

仅在**新建 T3-A DB** `t3a` 中，由 init 脚本创建：

| 角色 | 属性 | 用途 |
|---|---|---|
| `t3a_admin` | PostgreSQL 初始化 superuser | 仅容器初始化/本地维护；API 不使用 |
| `t3a_migrator` | `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT`；DB/schema owner | 仅迁移作业；拥有 DDL 权限 |
| `t3a_app` | `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT` | API 运行；仅 schema USAGE + DML（SELECT/INSERT/UPDATE/DELETE）；无 CREATE/DDL/TEMP/TRUNCATE |
| `t3a_backup` | `NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT`；成员 `pg_read_all_data` | `pg_dump` 只读备份；无写权限 |

- 数据库 owner 与 public schema owner 设为 `t3a_migrator`；`PUBLIC` 的 DB/schema 权限被收回；表/序列/函数通过 `ALTER DEFAULT PRIVILEGES FOR ROLE t3a_migrator` 只授予 `t3a_app` 必需 DML/USAGE/SELECT。
- HBA 由官方 PostgreSQL 镜像基于 `POSTGRES_HOST_AUTH_METHOD=scram-sha-256` 初始化；host 规则全部 scram，无远程 trust；仅容器内部可以访问网络；无既有 55433 HBA 变更。
- **未新增/修改数据库迁移、表或字段**；以 T2 基线迁移 head `20261229_0003` 初始化，37 个应用表 + `alembic_version`。
- 未创建 `tech-platform-operations` 或其他组织/平台运维角色；T3-A 不创建组织内新角色。

## 五、部署与运行流程

正常运维入口为 `deploy/t3a/scripts/compose.sh`；其强制使用 T3-A 独立 project 和 `compose.yaml`。运行时前置：

```sh
export T3A_RUNTIME_DIR="${T3A_RUNTIME_DIR:-$HOME/AIC001-T3A-Runtime-20270102}"
deploy/t3a/scripts/provision-runtime.sh
deploy/t3a/scripts/compose.sh build
deploy/t3a/scripts/compose.sh up --no-start
deploy/t3a/scripts/check-isolation.sh
```

首次部署/重建按以下阶段推进：

1. 仅启动新 `db`，等待初始化脚本创建角色和新库（SP-03 核对新卷/新库/目标名称后再执行）。
2. 运行一次性 `migrate`（`t3a_migrator`，Alembic upgrade head）。
3. 在 SP-03 检查通过后启动 API、Edge、监控、备份等服务；Edge 依赖 API readiness 成功。
4. 在 Edge/TLS 就绪后，仅通过新 Edge API 写入合成数据。
5. 执行按需加密备份，核对 manifest/数据指纹；随后进行独立恢复演练。
6. 执行隔离、数据库最小权限、日志/监控/告警、故障/恢复/回滚测试。

## 六、备份与恢复配置

- 备份角色 `t3a_backup` 读取公开 schema 的所有表；`pg_dump --format=custom --no-owner --no-privileges`。
- 加密：AES-256-CBC + PBKDF2-HMAC-SHA256（200,000 次）+ 随机盐；口令来自独立 256-bit `backup_enc_key` 文件。
- 认证：独立 256-bit HMAC key 对密文做 HMAC-SHA256（Encrypt-then-MAC）。
- 自检：明文/密文 SHA-256、`pg_restore --list`、解密回读比对、全部表行数/内容 SHA-256 指纹、Alembic 版本。
- 备份产物（每个 ID 三件）：`.dump.enc`、`.manifest.json`、`.data-fingerprint.tsv`；manifest 只含摘要/元数据，不含密钥；密文文件读取权限 `0600`。
- 状态：备份服务向 `backup-state` volume 写 `backup-state.json`（最近尝试/成功/失败时间、成功标志、最新文件名、密文字节数、错误代码）；exporter 只读解析，Prometheus 告警。
- 保留：最近 7 份成功备份；仅删除 T3-A 前缀且匹配的备份三件组，不删除目录中的未知文件；删除失败只告警不掩盖。
- 恢复：`compose.restore.yaml` 新建独立 project/DB 容器/新 volume/新 internal 网络；`restore` 只接受 `t3a_restore*` 空库；在校验 manifest、密文 SHA-256、HMAC、明文 SHA-256 后解密并 `pg_restore`；逐表指纹必须与备份时一致。
- **不是**：WAL/PITR、增量备份、异地对象存储、KMS、跨主机恢复或冷备份。T3-A 目标为 RPO ≤24h、RTO ≤4h；生产级目标需 T3-B/C 专项批准。

## 七、日志、指标与告警配置

- 所有服务使用 Docker `json-file`，配置 `max-size=10m`、`max-file=3`；`docker compose logs` 是本地集中查询入口。没有外部日志传输/保留。
- API：`api-logging.json` 将 Uvicorn/app 日志经 `JsonFormatter` 输出为单行 JSON；知识审计等已有 JSON stderr 也是结构化输出。访问日志不记录请求体/Authorization。
- Edge 日志：Nginx 配置将 access/error 写入 `/tmp/t3a-logs/*.pipe`；entrypoint 创建 FIFO 并启动同 UID 的 `cat` 转发循环，继承 Docker stdout/stderr。Docker 日志驱动仍为 `json-file` 并执行轮转；不新增宿主日志文件。
- Edge：访问日志 JSON 每行包含时间、来源、方法、URI（不含查询串）、状态码、字节数、时长、上游时长、Host、request_id；错误日志保留 Nginx 原文本。
- PostgreSQL 记录 stderr 文本错误/慢查询；连接断开日志关闭；不记录 SQL 绑定参数/密钥。
- 容器日志仅宿主 Docker 管理员可读；无 Edge 日志/指标路径；`--tail` 证据只保存在受控 T3-A 运行时或脱敏文档。
- Prometheus 仅抓取内部 exporter；Alertmanager 仅路由到内部 `alert-sink`，不配置邮件/IM/SMS；外部通知需要 T3-APR-07。
- 指标覆盖 API readiness、DB TCP、Edge TLS/证书、备份状态、磁盘、告警接收计数、探测周期新鲜度。监控备选与限制见[风险/未完成事项](./AIC001_TECH_CENTER_T3A_RISKS_AND_INCOMPLETE_ITEMS_20270102.md)。

## 八、资源限制（设计值）

| 服务 | 内存上限 | CPU 上限 | PIDs 上限 |
|---|---:|---:|---:|
| db | 640 MB | 1.0 | 128 |
| migrate | 512 MB | 0.5 | 128 |
| api | 512 MB | 1.0 | 256 |
| edge | 128 MB | 0.5 | 128 |
| ops-exporter | 128 MB | 0.25 | 64 |
| alert-sink | 96 MB | 0.25 | 64 |
| backup | 256 MB | 0.5 | 128 |
| prometheus | 384 MB | 0.5 | 256 |
| alertmanager | 192 MB | 0.25 | 128 |

实际运行消耗和主机预算见[预算与资源消耗记录](./AIC001_TECH_CENTER_T3A_BUDGET_AND_RESOURCE_USAGE_RECORD_20270102.md)。

## 九、与已批准 T3 方案/上游限制的差异

1. **没有使用 node_exporter/cAdvisor/Docker Socket**：T3-A 禁止 Docker Socket 暴露；在没有宿主级指标采集授权的前提下，使用无特权 exporter 探测 API/DB/Edge/备份/证书/磁盘。该替代属于 T3-A 轻量监控实现，不声称具备完整主机内核指标。
2. **没有 Loki/集中日志服务**：采用 Docker `json-file` 集中日志/轮转；无远程/长期存储。T3-B/C 可评估云原生日志。
3. **没有 MFA/SSO/VPN/来源 IP 限制**：管理员访问仍由本地宿主控制；生产管理员访问、认证增强属 T3-APR-08。
4. **没有外部通知/值班**：仅本地 webhook sink；外部告警渠道属 T3-APR-07。
5. **没有证书自动续期/ACME**：本地 CA/90 天证书，手动续期；生产域名/TLS/ICP 属后续专项。
6. **没有生产数据库/托管 PITR/异地备份/KMS**：本地新 PostgreSQL 容器、本地加密备份目录；后续主体需 T3-B/C 及 TC-APR-07/T3-APR-06 等。
7. **没有 T2 工具/审批/worker/n8n/S5**：保持关闭/暂停；数据库 `t2_runtime_enabled=false`，approval API 不可用。
8. **少量应用代码改动**：仅新增 `staging` 运行环境值和 JSON 日志 formatter（附单元测试）；无业务逻辑、无数据库迁移/表/字段、无平台运维角色。
9. **Docker Desktop Linux VM**：T3-A 运行在本地 Docker Desktop 的 Linux VM 中，没有独立 Linux 虚拟机管理程序或云主机；此即“本地/Linux 隔离暂存”，不等同生产/异地。

## 十、后续操作

详细启动/停止/回滚、日志/监控查询、告警处置、备份恢复、证书续签与故障处理见[T3-A 运维与维护手册](./AIC001_TECH_CENTER_T3A_OPERATIONS_AND_MAINTENANCE_RUNBOOK_20270102.md)。T3-A 完成测试后停止扩展，不自动进入 T3-B/T3-C/T4、不恢复 S5/原自动任务；等待 ChatGPT 独立审查与创始人正式验收。
