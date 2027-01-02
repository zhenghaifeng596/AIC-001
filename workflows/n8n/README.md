# AIC-001 S3｜n8n 本地运行与 WF10 最小工作流

## 1. 当前范围与状态

本目录是 S3（自动化工作流中心）的第一个真实运行增量，不是 S3 完整交付：

- 工作流：`AIC-001 WF10 Runtime Health Report`（WF10“运行报告”的最小只读子集）。
- 触发：本机 Webhook `GET /webhook/aic001-wf10-health`。
- API 连接：对 `http://127.0.0.1:8000/api/v1/health` 执行 GET，不写业务数据库。
- 流程：Webhook → HTTP Request（5s超时，失败重试1次）→ Code（生成运行报告）。
- 已实际验证：n8n `/healthz` 200；成功路径 200；目标 API 不存在时 Webhook 500、n8n execution 为 `error`。
- 尚未完成：Webhook 鉴权/限流、其他核心工作流、n8n 持久化部署与备份、长期运行/升级策略、独立审查和创始人 S3 验收。

S3 的 WBS 状态仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，本次增量不改变阶段/授权/验收状态。

## 2. 固定版本与本地安装

本机已验证环境：macOS arm64、Node `v26.15.1`、npm `11.21.3`、n8n `2.50.22`。

为不污染应用依赖和系统全局环境，n8n 安装在临时/隔离目录；项目只保存固定版本信息。

```zsh
cd "<project-root>"
export N8N_RUNTIME="/tmp/aic001-n8n-runtime"
mkdir -p "$N8N_RUNTIME"
cp workflows/n8n/package.json "$N8N_RUNTIME/package.json"
cd "$N8N_RUNTIME"
npm install --ignore-scripts --no-audit --no-fund --package-lock=false n8n@2.50.22
npm rebuild sqlite3 --build-from-source --no-audit --no-fund
```

说明：

- 使用 `--ignore-scripts` 是为了跳过与 WF10 无关的可选 Kafka 原生模块；本次尝试该模块时需要从 GitHub 下载源码，在本机网络下超时。核心 n8n CLI、JS Task Runner 和 SQLite 可运行。
- 必须单独重建 `sqlite3` 原生绑定；本次已在 Node 26.15.1 上成功完成。
- n8n 2.x npm 包自身提示该 npm 分发方式在 v3 起弃用、2.x 仅保留安全修复；正式部署前应改用官方容器/受支持分发并重新核验版本与兼容性。
- 不将任何 `node_modules`、n8n SQLite 数据或加密密钥写入仓库。

## 3. 隔离运行数据与密钥

使用独立临时目录，不读取/修改应用 `.env`、不连接项目 PostgreSQL、不启动 Docker：

```zsh
export N8N_RUN="/tmp/aic001-n8n-run"
mkdir -p "$N8N_RUN/user" "$N8N_RUN/evidence"
chmod 700 "$N8N_RUN" "$N8N_RUN/user" "$N8N_RUN/evidence"
python3 -c 'from pathlib import Path; import secrets; Path("/tmp/aic001-n8n-run/encryption.key").write_text(secrets.token_hex(32))'
chmod 600 "$N8N_RUN/encryption.key"

export N8N_USER_FOLDER="$N8N_RUN/user"
export N8N_ENCRYPTION_KEY="$(cat "$N8N_RUN/encryption.key")"
export N8N_DIAGNOSTICS_ENABLED=false
export N8N_VERSION_NOTIFICATIONS_ENABLED=false
export N8N_TEMPLATES_ENABLED=false
export N8N_SECURE_COOKIE=false
export N8N_LISTEN_ADDRESS=127.0.0.1
export N8N_HOST=127.0.0.1
export N8N_PORT=5678
export N8N_PROTOCOL=http
export N8N_WEBHOOK_URL="http://127.0.0.1:5678"
```

密钥只在临时目录中生成，不写入本仓库、不打印。n8n 的 SQLite 位于 `$N8N_USER_FOLDER/.n8n/database.sqlite`。该目录不是应用数据库，也不属于业务数据。

## 4. 导入、发布、启动

```zsh
cd "$N8N_RUNTIME"
./node_modules/.bin/n8n import:workflow \
  --input="<project-root>/workflows/n8n/WF10_RUNTIME_HEALTH_REPORT.json"

# 导入后查询本实例分配的 workflow ID（每次隔离实例可能不同）
./node_modules/.bin/n8n export:workflow --all --output="$N8N_RUN/evidence/workflows.json"
# 从上一步JSON的 id 字段取得ID后发布；示例：
./node_modules/.bin/n8n publish:workflow --id="<workflow-id>"

./node_modules/.bin/n8n start
```

`n8n start` 会占用本机 `127.0.0.1:5678`，并启动 JS Task Runner/任务 Broker；它不会自动启动 Python task runner。此工作流只用 JavaScript Code 节点，不依赖 Python runner。

## 5. 验证

API 服务（FastAPI）必须已在 `127.0.0.1:8000` 运行。只调用只读健康检查。

```zsh
curl -sS --max-time 10 http://127.0.0.1:5678/healthz
# 预期: {"status":"ok"}

curl -sS --max-time 20 http://127.0.0.1:5678/webhook/aic001-wf10-health
# 预期字段: workflow_code=WF10, api_status=ok, database_status=ok, healthy=true, result=ok
```

项目的只读检查脚本：

```zsh
cd "<project-root>"
python3 scripts/check_n8n_runtime_health.py \
  --n8n-base http://127.0.0.1:5678 \
  --webhook-path /webhook/aic001-wf10-health \
  --api-url http://127.0.0.1:8000/api/v1/health
```

## 6. 失败路径验证（临时工作流，不保存在仓库）

将同一工作流复制为临时版本，Webhook 改为 `aic001-wf10-health-failure`、HTTP 目标改为一个确定不存在的 API 路径，导入并发布后触发：

- HTTP 节点使用 `retryOnFail=true`、`maxTries=2`；
- 目标返回 404 后，n8n execution 状态为 `error`，Webhook 返回 HTTP 500；
- 不得把错误响应包装为成功；服务恢复正常 API 后，正式工作流仍应通过。

本次实际执行记录见对应 S3 证据报告和 JSON，不将临时失败工作流留为有效入口。

## 7. 安全与回滚

- 本工作流只读调用已有健康检查 GET；不创建/修改业务用户、任务、数据库表或迁移。
- n8n 绑定回环地址，Webhook 当前未配置鉴权；**仅限本机开发验证，禁止直接对外暴露**。S3 正式验收前必须补鉴权/限流/密钥保管，并做相应测试。
- 停止 n8n 可结束本次验证服务；删除 `/tmp/aic001-n8n-run` 与 `/tmp/aic001-n8n-runtime` 可清理临时运行数据/依赖，项目仓库不受影响。
- 不修改 `docs/governance/`、历史验收、源 WBS、旧材料包、既有测试或应用 `.env`。

## 8. 文件

| 文件 | 用途 |
|---|---|
| `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT.json` | 可导入的 WF10 最小工作流定义（inactive；导入后显式发布） |
| `workflows/n8n/package.json` | 固定 n8n `2.50.22` 的隔离运行时安装信息，不将依赖装入源码树 |
| `scripts/check_n8n_runtime_health.py` | 检查 n8n 健康、Webhook 报告与本机 API 健康字段的只读脚本 |
