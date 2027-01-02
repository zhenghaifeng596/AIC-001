# AIC-001 S3｜WF10 认证 V2：运行、验证与安全边界

## 1. 状态与与 V1 的关系

本说明对应 S3（自动化工作流中心）WF10 的第二个技术增量：在 V1 基础上增加 Webhook Header Auth、成功/失败显式响应分支和可重复认证检查。

- 状态：**`S3_N8N_AUTH_V2_VERIFIED — S3_NOT_ACCEPTED`**；S3 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`。
- V2 入口：`GET /webhook/aic001-wf10-health-v2`，使用 `httpHeaderAuth` 凭据校验请求头 `X-AIC001-WF10-Token`。
- V1 的 `GET /webhook/aic001-wf10-health` 不允许继续作为有效入口；本次已验证 unpublish 后返回 404。
- V1 文件、V1 运行报告及证据哈希保持不变，仅作为历史增量；V2 不覆盖它们。
- 本增量不是完整 S3：尚未实现限流、持久化部署、备份、完整核心业务流程、完整测试、独立审查和创始人阶段验收。

## 2. 工作流结构

模板：`workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2.json`

```text
Webhook（Header Auth）
  → HTTP Request GET http://127.0.0.1:8000/api/v1/health（5s超时，最多2次尝试）
      ├─ 正常输出 → Code（成功报告）→ Respond（HTTP 200）
      └─ 错误输出 → Code（错误报告）→ Respond（HTTP 503）
```

- 预期上游错误（例如目标 API 返回 404）会被显式捕获并返回 HTTP 503 结构化错误；此时 n8n execution 状态为 `success`（错误被处理），与 V1 未捕获错误时的 `error`/HTTP 500 不同。
- 未授权请求由 n8n Webhook 直接返回 HTTP 403。
- 模板中的凭据引用只有 ID/名称，没有 token 值；真实凭据只在隔离运行时中导入。

## 3. 准备临时凭据

示例格式见 `workflows/n8n/WF10_HEADER_AUTH.credential.example.json`。示例中的值是不可用的占位符，不能直接用于真实测试。

在已有隔离运行时环境中，可生成随机测试 token 和临时导入文件：

```zsh
export N8N_RUNTIME="/tmp/aic001-n8n-runtime"
export N8N_RUN="/tmp/aic001-n8n-run"
export N8N_SECRETS="/tmp/aic001-wf10-v2-secrets"
mkdir -p "$N8N_SECRETS"
chmod 700 "$N8N_SECRETS"

python3 - "$N8N_SECRETS" <<'PY'
from pathlib import Path
import json
import secrets
import sys

out = Path(sys.argv[1])
token = secrets.token_urlsafe(32)

(out / "token.txt").write_text(token + "\n", encoding="utf-8")
(out / "token.txt").chmod(0o600)

credential = [{
    "id": "wf10HeaderAuth01",
    "name": "AIC001 WF10 Header Auth",
    "type": "httpHeaderAuth",
    "data": {
        "name": "X-AIC001-WF10-Token",
        "value": token,
    },
}]
(out / "WF10_HEADER_AUTH.credential.json").write_text(
    json.dumps(credential, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
(out / "WF10_HEADER_AUTH.credential.json").chmod(0o600)
print("temporary credential created; secret not printed")
PY
```

该临时目录不能进入仓库或报告。`authHeader.name` 与 `data.name` 必须一致，均为 `X-AIC001-WF10-Token`。

## 4. 导入凭据与 V2 工作流

```zsh
cd "$N8N_RUNTIME"
. "$N8N_RUN/env.sh"

./node_modules/.bin/n8n import:credentials \
  --input="$N8N_SECRETS/WF10_HEADER_AUTH.credential.json" \
  --include=id,name,type,data

./node_modules/.bin/n8n import:workflow \
  --input="<project-root>/workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2.json"
```

模板导入后 `active=false`，必须显式发布。每次新隔离实例分配的工作流 ID 可能不同，先从导出中确认：

```zsh
./node_modules/.bin/n8n export:workflow --all \
  --output="$N8N_RUN/evidence/workflows_with_v2.json"

python3 - "$N8N_RUN/evidence/workflows_with_v2.json" <<'PY'
import json
import sys

workflows = json.load(open(sys.argv[1], encoding="utf-8"))
v2 = [
    w for w in workflows
    if w["name"] == "AIC-001 WF10 Runtime Health Report (Authenticated V2)"
]
assert len(v2) == 1, [w["name"] for w in workflows]
print(v2[0]["id"])
PY

# 用上一步打印的 ID 显式发布 V2；同时取消发布旧 V1 入口
./node_modules/.bin/n8n publish:workflow --id="<v2-workflow-id>"
./node_modules/.bin/n8n unpublish:workflow --id="<v1-workflow-id>"
```

在运行 n8n 前先确认本机 FastAPI 的只读健康接口可用。随后启动：

```zsh
cd "$N8N_RUNTIME"
. "$N8N_RUN/env.sh"
./node_modules/.bin/n8n start
```

不要对外暴露该本地测试实例；本次只绑定 `127.0.0.1`。

## 5. 检查脚本

`scripts/check_n8n_runtime_health_v2.py` 是只读检查脚本：token 仅从文件读取，不打印、不写入结果；检查 n8n 健康、直接 API 健康、无/错 token 的 403、正确 token 的 200，以及 WF10 报告字段与直接 API 的一致性。

```zsh
cd "<project-root>"
python3 scripts/check_n8n_runtime_health_v2.py \
  --token-file "$N8N_SECRETS/token.txt" \
  --n8n-base http://127.0.0.1:5678 \
  --webhook-path /webhook/aic001-wf10-health-v2 \
  --api-url http://127.0.0.1:8000/api/v1/health
```

可选失败分支检查：操作者临时发布一个同结构工作流，将 HTTP 目标改为确定不存在的 API 路径、Webhook 路径改为 `aic001-wf10-health-v2-failure`，然后追加：

```zsh
  --failure-webhook-path /webhook/aic001-wf10-health-v2-failure \
  --expected-failure-response-status 503 \
  --expected-upstream-error-status 404
```

脚本要求失败响应为 HTTP 503、`healthy=false`、`result=error`、错误描述包含上游 404；临时失败工作流不进入仓库。本次已用此方式实测，证据中记录了该临时工作流的执行摘要。

## 6. 本次验证结果（2026-12-31）

| 请求 | 结果 |
|---|---|
| 无认证头访问 V2 主入口 | HTTP 403 |
| 错误 token 访问 V2 主入口 | HTTP 403 |
| 正确 token 访问 V2 主入口 | HTTP 200，`healthy=true`、`result=ok` |
| 无认证头访问 V2 临时失败工作流 | HTTP 403 |
| 正确 token 访问 V2 临时失败工作流（上游故意 404） | HTTP 503，结构化 `result=error` |
| 未认证 V1 旧入口 | HTTP 404（已取消发布） |
| n8n execution 6–9 | 均为 `success`；执行 7/9 是捕获错误后正常完成显式 503 分支；执行 8/9 来自可重复检查脚本复测 |

原始解码执行数据（含认证请求头）未进入仓库；证据中使用去敏摘要。

## 7. 安全发现、已知缺陷与禁止事项

### 7.1 执行历史会记录认证请求头

本次实测发现：n8n 的 Webhook 节点输出与错误分支条目会包含原始请求头，临时测试 token 因此出现在隔离实例的 `execution_data` 中。这是 V2 未解决的安全问题，报告和证据不得包含该明文执行数据；本次已删除原始执行导出，并在临时 SQLite 中把 token 替换为占位符后清理临时明文 token/凭据文件。

正式部署前必须至少完成以下评估/措施，不能把本增量当作生产可暴露实现：

- 限制执行历史访问权限，禁止导出/共享原始执行数据；
- 评估关闭或缩短成功执行数据保存、错误数据脱敏或对敏感请求头做掩码；
- 对任何曾进入执行历史的 token 执行轮换，并清理历史；
- 继续采用最小权限、回环绑定和独立测试凭据。

### 7.2 已知缺陷

- `error_http_code` 当前为 `null`；上游 HTTP 错误对象中可用的是 `error.status`（本次为 404），失败报告代码只读取 `error.httpCode`。503 结构化响应和错误描述已可用，但状态码字段应后续修正并回归。
- 尚未实现限流、持久化运行、备份、告警通知、正式受支持分发与升级策略、完整核心业务流程。

### 7.3 禁止事项

- 不把真实 token、加密密钥、临时凭据文件或含认证头的原始执行数据写入仓库、报告、聊天或提交。
- 不恢复 V1 未认证入口作为生产入口。
- 不将本次本地验证当作 S3 正式验收。

## 8. 清理与回滚

1. 取消发布临时失败工作流并确认已发布集合仅剩 V2 主工作流；
2. 停止 n8n 进程，确认 5678/5679 无监听；
3. 处理执行历史中的 token（本次已对隔离 SQLite 执行登记/替换并清理原始执行导出）；
4. 删除临时 token、临时凭据导入文件、含 token 的执行原始数据；
5. 如需回滚，取消发布 V2；是否恢复 V1 仅用于历史复核，不应作为对外可用入口；
6. 不修改 V1 历史文件、WBS、S2/S1 记录或任何历史验收材料。

## 9. 文件

| 文件 | 用途 |
|---|---|
| `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2.json` | 认证 V2 工作流模板（inactive，凭据仅引用 ID/名称） |
| `workflows/n8n/WF10_HEADER_AUTH.credential.example.json` | 临时凭据导入格式示例，仅含占位符 |
| `scripts/check_n8n_runtime_health_v2.py` | 认证成功/拒绝/失败分支的只读检查脚本 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_01_20261231/` | 本轮去敏证据、已发布导出和报告 |
