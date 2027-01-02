# AIC-001｜技术中心 T3-A 源码基线、构建输入与变更清单

- 文件 ID：`AIC001-T3A-SOURCE-BASELINE-20270102`
- 日期：2027-01-02
- 目的：给出可复核的 Git 基线、改动范围和构建输入；不把实施结果混同为 T2 历史代码。
- 状态：实现分支已建立并提交本交付；**T3-A 尚未正式验收**。

## 一、Git 定位

| 项目 | 值 |
|---|---|
| 实现分支 | `tech-center-t3a-implementation-20270102` |
| 本地工作树（交付时） | `/private/tmp/aic001-t3a-impl` |
| T3 方案基线 | `plan-tech-center-t3-20270102` @ `04aba9a626ed458cfff817badce67a6dd2726475`（tree `5638d24bdc5f61ce9baeba9d606cf79ab617b3f9`） |
| 前置检查提交 | `f11257ef7ba3241c4ed7da1b74862b25258a791c`（SP-01 报告，已先行提交） |
| 实施代码基线 tree | `4e8b514d4fc4fbddbc11ad3f271ca966c7e20196`（即 `f11257e^{tree}`，未含本次功能/文档改动） |
| T2 最新基线 | `tech-center-t2-approval-consume-fix-20270102` @ `9df79f724a4c2f654e7d6f9f209d439563348cfa` |
| T2 实施/审批修复 | `bd506a6eaf7137c2a07b6c78a419783a1f2db859`、`037768141a8c2f74091f32137b1f59db09179c13` |
| T2/T1 远端授权/验收引用 | `refs/remotes/aic001/t2-authorization` @ `c17b4628e1f6c901269ddfe319f3201044987a59`；`refs/remotes/aic001/t1-acceptance` @ `a7664afab444d775a846a0f45d1cc944d662c53e` |
| 目标远端分支 | `zhenghaifeng596/AIC-001` 的 `tech-center-t3a-implementation-20270102` |

最终实施提交是上述实现分支的 HEAD，可通过本地 `git log` 或远端分支查询；本文与机器索引不内嵌该提交自身的 SHA，以免自引用。分支保留在 `f11257e` 之上，仅增加 T3-A 所需改动。

## 二、改动文件

### 2.1 既有源码（仅 1 个文件）

- `backend/src/ai_company/config.py`：`app_env` 的允许值增加 `staging`；未改变默认值、其他配置、认证/审批/任务/知识库业务逻辑，不新增 T2 runtime/模型能力。

### 2.2 新增后端支持与测试

- `backend/src/ai_company/logging_json.py`：单行 JSON 日志格式化器；仅输出时间、级别、logger、消息、异常/堆栈，不读取环境变量、请求头或凭证。
- `backend/tests/test_t3a_runtime_support.py`：5 项测试（staging 显式允许、未知环境拒绝、模型/T2 开关不变、JSON 单行解析、异常栈可序列化）。

### 2.3 新增部署资产 `deploy/t3a/`

| 类别 | 文件 |
|---|---|
| 编排 | `compose.yaml`、`compose.restore.yaml`、`README.md` |
| API 镜像/入口 | `api.Dockerfile`、`api.Dockerfile.dockerignore`、`api-entrypoint.sh`、`api-logging.json` |
| Edge 镜像/入口/Nginx | `edge.Dockerfile`、`edge.Dockerfile.dockerignore`、`edge/edge-entrypoint.sh`、`edge/nginx.conf` |
| 监控/运维 | `ops.Dockerfile`、`ops/ops_exporter.py`、`monitoring/prometheus.yml`、`monitoring/alert-rules.yml`、`monitoring/alert-rules.test.yml`、`monitoring/alertmanager.yml` |
| 备份/恢复 | `backup.Dockerfile`、`backup/backup_restore.py`、`db-init/01-roles.sh`、`scripts/restore-drill.sh` |
| 运维脚本 | `scripts/compose.sh`、`scripts/provision-runtime.sh`、`scripts/check-isolation.sh`、`scripts/check-database-privileges.py`、`scripts/seed-synthetic.py`、`scripts/runtime-acceptance.py` |
| 测试/fixture | `tests/test_ops_exporter.py`、`tests/test_backup_restore.py`、`tests/rollback-bad-edge.Dockerfile`、`requirements.lock` |

T3-A 测试合计 21 项：后端支持 5 项 + Ops exporter/备份恢复 16 项。运行时验收脚本覆盖 18 个结果项。完整文件级 SHA-256 见[清单](./AIC001_TECH_CENTER_T3A_SHA256SUMS_20270102.txt)。

### 2.4 交付文档与证据

本目录下全部 Markdown、[证据索引](./AIC001_TECH_CENTER_T3A_EVIDENCE_INDEX_20270102.json)、[SHA-256 清单](./AIC001_TECH_CENTER_T3A_SHA256SUMS_20270102.txt)及 `evidence/` 内文件，均属于 T3-A 交付，不属于业务代码变更。前置检查报告 `PRE_IMPLEMENTATION_CHECK_REPORT` 在本分支中由 `f11257e` 先行提交，后续未改写其内容。

## 三、构建输入与可追溯性

### 3.1 基础镜像（均固定 digest，未使用浮动 tag）

| 用途 | 镜像 |
|---|---|
| API / exporter 运行时 | `public.ecr.aws/docker/library/python@sha256:8ecf205d…`（3.13-slim 来源，实际镜像为 Debian 13.8） |
| API/exporter | 同上前端构建 Node `public.ecr.aws/docker/library/node@sha256:deb5d667…`（24-alpine 来源） |
| Edge Nginx | `public.ecr.aws/docker/library/nginx@sha256:56168782…`（1.29-alpine 来源；实际 Alpine 3.23.4） |
| DB / 备份工具 | `public.ecr.aws/docker/library/postgres@sha256:8b91ad9f…`（PostgreSQL 18.7 Alpine 3.25.1） |
| Prometheus | `quay.io/prometheus/prometheus:v3.8.0@sha256:d936808b…` |
| Alertmanager | `quay.io/prometheus/alertmanager:v0.28.1@sha256:27c475db…` |

完整摘要、镜像 ID、Created、size 和 Config 字段见 `evidence/image_identities.txt`（该文件已用 JSON 重新生成，清除了早期采集时的模板错误行）。本地构建标签为 `aic001-t3a-*:local`；它们不是不可变发布制品，构建后可追溯性依赖镜像 ID 与 Git 提交。

### 3.2 锁定依赖与构建范围

- Python 运行时依赖固定在 `deploy/t3a/requirements.lock`（33 项），由 pip-audit 检查，0 已知漏洞。
- 前端使用仓库 `frontend/package-lock.json`，npm production audit 0 漏洞；构建产物为静态资产，由 Nginx 提供。
- 业务应用镜像复用 T2 代码基线，仅增加 staging 环境和 JSON 日志支持；不引入真实模型、T2 runtime/tool/sandbox 或生产自动化。
- 未引入 Grafana、Loki、node_exporter、cAdvisor、Redis、Celery、Kubernetes、n8n、S5 或任何云资源。
- 仅有本地构建/采集，不配置 GitHub Actions 或自动发布；这是已知限制 R-T3A-15。

## 四、未变更/受保护对象

- 未修改既有 8000 API、55433 数据库、`aic001-minimal` 项目、生产数据或既有 `.env`/密钥。
- 未修改历史 T1/T2 分支、验收分支或授权引用；未创建远端默认分支替代、未推送 `origin`（仅按最终交付推送目标 `AIC-001` 实现分支）。
- 未创建 `tech-platform-operations` 或任何其他组织范围/平台运维角色；TC-APR-06 未批准。
- 未更改主工作区 407 项既有未提交变更；T3-A 文档另行复制到主工作区交付目录，主工作区源码不改。

## 五、审查要点

1. 比较 `git diff f11257ef…` 可复核全部既有文件改动；新增 `deploy/t3a/` 与测试不在 T2 历史中。
2. 基础镜像摘要与 `evidence/image_identities.txt`、`evidence/osv-os-package-scan.json` 对照，可复现 OSV 包级查询的输入版本。
3. OSV 扫描是替代方案而非完整镜像扫描；其结果不应被“依赖审计 0 漏洞”掩盖。
4. 若后续决定修复镜像 CVE，应形成新提交/新镜像摘要，并重跑运行、故障、恢复、隔离与扫描；不得改写本交付证据来伪装既有结果。
