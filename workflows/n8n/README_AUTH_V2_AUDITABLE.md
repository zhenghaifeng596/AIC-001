# AIC-001 S3｜WF10 认证 V2.2 Auditable：认证头隐藏与执行日志恢复

## 1. 状态与版本关系

- 状态：**`S3_N8N_AUTH_V2_AUDITABLE_VERIFIED — S3_NOT_ACCEPTED`**；S3 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`。
- 本说明对应 WF10 V2.2 Auditable，是在 V2.1 之上的可审计修订。
- V1、V2.0、V2.1 的模板、脚本、报告和证据保持不变，继续作为历史材料。
- **V2.2 替代 V2.1 成为当前已验证的活跃入口；旧 V2.1 入口已取消发布并返回 404。**
- 本轮未改变 WBS 或正式阶段验收状态；S3-6 的独立审查与创始人正式验收仍未完成。

## 2. 关键变更：Webhook 2.3 隐藏被消费的认证头

n8n 2.50.22 的 Webhook 节点在 `typeVersion >= 2.3` 时，会在节点输出中把内置鉴权实际消费的请求头替换为 `**hidden**`。V1/V2/V2.1 使用 Webhook typeVersion 2，因此执行历史会保存自定义 Header Auth 的明文 token。

V2.1 曾用“关闭执行数据保存”规避该问题，但牺牲了 S3-5 所需日志。V2.2 使用 n8n 原生的 Webhook 2.3 隐藏机制，恢复执行日志并避免明文 token 落盘：

| 方面 | V2.1 Hardened | V2.2 Auditable |
|---|---|---|
| Webhook 节点版本 | 2 | **2.3** |
| 被消费认证头的执行数据 | 因禁用保存而不落盘 | Webhook 输出及错误分支条目中为 `**hidden**` |
| 执行数据保存 | success/error/manual 全部关闭 | `saveDataSuccessExecution=all`、`saveDataErrorExecution=all`、`saveManualExecutions=true`、`saveExecutionProgress=false` |
| 实例修剪配置 | 曾要求 `EXECUTIONS_DATA_PRUNE=false` | **不需要**；恢复 n8n 默认 `true` |
| 报告关联日志 | 无 execution 历史 | 成功/失败报告增加 `execution_id`，可定位真实执行记录 |
| 错误状态码 | 已修复为 404 | 保持；V2.2 继续返回 HTTP 503 和 `error_http_code=404` |
| `workflow_revision` | `v2.1-hardened` | `v2.2-auditable` |
| 入口 | `/webhook/aic001-wf10-health-v2-hardened` | `/webhook/aic001-wf10-health-v2-auditable` |

**不要为 V2.2 加载** `wf10_v21_execution_hardening.env.example` 中的 `EXECUTIONS_DATA_PRUNE=false`；该文件只保留作 V2.1 历史验证证据。V2.2 需要保留默认执行修剪并启用日志。

## 3. 凭据与运行前提

凭据格式与生成方式沿用 `README_AUTH_V2.md` 第 3 节：

- credential ID：`wf10HeaderAuth01`，名称 `AIC001 WF10 Header Auth`；
- 类型：`httpHeaderAuth`；
- 请求头名称：`X-AIC001-WF10-Token`；
- 临时 token 只放在独立隔离目录的 600 权限文件中，不打印、不写入仓库/报告。

如果当前 shell 仍加载了 V2.1 的加固环境，请在新 shell 中重新加载基础 `env.sh`，不要加载 `wf10_v21_execution_hardening.env.example`。确认执行修剪没有 `false` 覆盖。V2.2 已在 n8n 默认 `EXECUTIONS_DATA_PRUNE=true` 下验证。

## 4. 导入与发布

```zsh
cd "$N8N_RUNTIME"
. "$N8N_RUN/env.sh"

./node_modules/.bin/n8n import:credentials \
  --input="/tmp/aic001-wf10-v22-secrets/WF10_HEADER_AUTH.credential.json" \
  --include=id,name,type,data

./node_modules/.bin/n8n import:workflow \
  --input="<project-root>/workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2_AUDITABLE.json"

./node_modules/.bin/n8n export:workflow --all \
  --output="$N8N_RUN/evidence/workflows_with_v22.json"
```

按名称 `AIC-001 WF10 Runtime Health Report (Authenticated V2.2 Auditable)` 确认新工作流 ID 后显式发布，并取消发布旧 V2.1：

```zsh
# 示例：从上一步导出文件解析并打印 V2.2 ID
python3 - "$N8N_RUN/evidence/workflows_with_v22.json" <<'PY'
import json
import sys

workflows = json.load(open(sys.argv[1], encoding="utf-8"))
v22 = [
    w for w in workflows
    if w["name"] == "AIC-001 WF10 Runtime Health Report (Authenticated V2.2 Auditable)"
]
assert len(v22) == 1, [w["name"] for w in workflows]
print(v22[0]["id"])
PY

./node_modules/.bin/n8n publish:workflow --id="<v22-workflow-id>"
./node_modules/.bin/n8n unpublish:workflow --id="<old-v21-workflow-id>"
```

确认已发布工作流的 Webhook 节点为 `typeVersion=2.3`、`authentication=headerAuth`，且四个保存设置符合第 2 节。不要将 Webhook 降级回 2.0；否则自定义 Header Auth 的明文值会重新进入执行数据。

## 5. 验证

### 5.1 HTTP 认证与失败分支

```zsh
cd "<project-root>"
python3 scripts/check_n8n_runtime_health_v2_auditable.py \
  --token-file /tmp/aic001-wf10-v22-secrets/token.txt \
  --webhook-path /webhook/aic001-wf10-health-v2-auditable
```

可选失败分支：临时发布一个同结构工作流，将 Webhook 路径改为 `aic001-wf10-health-v2-auditable-failure`、HTTP 目标改为不存在路径（本次为 `/api/v1/aic001-health-deliberate-404`），追加：

```zsh
  --failure-webhook-path /webhook/aic001-wf10-health-v2-auditable-failure \
  --expected-failure-response-status 503 \
  --expected-upstream-error-status 404
```

脚本断言 `workflow_revision=v2.2-auditable`、成功/失败响应含 `execution_id`、失败响应为 HTTP 503 且 `error_http_code=404`。

### 5.2 日志、认证头隐藏与 token 不落盘

在删除临时 token 之前运行：

```zsh
python3 scripts/check_n8n_execution_logging_v22.py \
  --token-file /tmp/aic001-wf10-v22-secrets/token.txt \
  --minimum-executions 2 \
  --expected-status success
```

该脚本只读 SQLite，要求工作流 active、Webhook `typeVersion >= 2.3` 且使用 `headerAuth`、成功和错误执行数据保存设置为 `all`、存在真实执行记录和 `execution_data`、执行数据含 `**hidden**` 标记，且任意文本列不含临时 token。

未捕获错误注入可临时创建移除 HTTP `onError` 的同结构工作流，并用 `--workflow-name`、`--minimum-executions 1`、`--expected-status error` 运行同一脚本。临时测试工作流不进入仓库，测试后取消发布；其错误日志可保留作 S3-4 证据。

## 6. 本次实际验证（2026-12-31）

- HTTP 检查 `passed=true`：无认证/错误 token 为 403，正确 token 成功响应为 200，临时失败工作流为 503 且 `error_http_code=404`；报告包含 `execution_id`。
- execution 15–19 为 V2.2 相关真实执行记录：
  - 15/17：V2.2 主工作流成功，n8n 状态 `success`；
  - 16/18：显式 503 失败工作流，n8n 状态 `success`（预期：错误已被处理）；
  - 19：临时未捕获错误工作流，n8n 状态 `error`，HTTP 500，作为 S3-4 失败记录。
- 上述执行数据的 Webhook 输出及错误分支中，`x-aic001-wf10-token` 值均为 `**hidden**`；SQLite 全文本列扫描无临时 token。
- 主工作流、显式失败工作流、未捕获错误工作流三次日志验证均 `passed=true`；最终仅 V2.2 主工作流 active。
- n8n 已停止，5678/5679 无监听；临时 token 和凭据导入文件已删除。
- 旧 V2.1 入口返回 404。

## 7. 安全边界与残余风险

- 只有 n8n 内置鉴权实际消费的请求头会被隐藏；不要把秘密放到查询参数、请求体或其他非认证请求头中，它们仍可能出现在执行数据。
- n8n execution 数据仍包含业务请求/响应与节点输出，必须限制执行历史访问权限并遵循最小权限；不要导出原始执行数据到仓库/报告。
- V2.2 的认证头隐藏依赖 Webhook 节点版本 2.3。升级 n8n 后需重新验证该行为；不要降级节点类型。
- 尚未实现限流；S3 最低验收标准没有要求限流，但正式对外部署前应补充。
- S3-6 的独立审查与创始人正式验收仍需完成；本说明和运行结果不构成阶段验收。
- n8n 2.x npm 分发弃用提示仍在；正式部署前需评估受支持分发。

## 8. 清理与回滚

1. 取消发布临时失败/未捕获错误工作流，确认活跃集合仅 V2.2 主工作流；
2. 停止 n8n，确认 5678/5679 无监听；
3. 在删除 token 前运行日志验证；保留不含 token 的成功/错误 execution 记录供审计；
4. 删除临时 token 和临时凭据导入文件；
5. 回滚为取消发布 V2.2 并重新发布 V2.1 时，必须同时恢复 V2.1 的执行保留加固环境（`EXECUTIONS_DATA_PRUNE=false`），否则 V2.1 的旧漏洞会重新出现；V1/V2.0 仅作历史材料，不应作为生产入口；
6. 不修改 V1/V2.0/V2.1 历史文件、WBS、S1/S2、治理材料或历史验收记录。

## 9. 文件

| 文件 | 用途 |
|---|---|
| `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2_AUDITABLE.json` | V2.2 模板（Webhook 2.3、日志启用、execution_id、错误码修复） |
| `scripts/check_n8n_runtime_health_v2_auditable.py` | 认证/失败分支/错误码/execution_id HTTP 检查 |
| `scripts/check_n8n_execution_logging_v22.py` | 日志存在性、Webhook 版本、隐藏标记和 token 不落盘 SQLite 检查 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_01_20261231/` | 本轮报告、证据、执行摘要与最终发布导出 |
