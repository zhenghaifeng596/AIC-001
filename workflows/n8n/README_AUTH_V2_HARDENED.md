# AIC-001 S3｜WF10 认证 V2.1 Hardened：错误码修复与执行历史加固

## 1. 状态与版本关系

- 状态：**`S3_N8N_AUTH_V2_HARDENED_VERIFIED — S3_NOT_ACCEPTED`**；S3 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`。
- 本说明对应 WF10 V2 的加固修订版 **V2.1 Hardened**。
- V2.0、V1 的模板、脚本、报告和证据保持原样作为历史；V2.1 不覆盖或改写它们。
- V2.1 已替代 V2.0 成为当前已验证的活跃入口；旧的 V2.0 入口已取消发布并实测返回 404。
- 本修订仍不是完整 S3：限流、外部审计/日志、完整核心业务流程、持久化部署、备份恢复、独立审查和创始人验收仍未完成。

## 2. 相对 V2 的变化

| 项目 | V2 | V2.1 Hardened |
|---|---|---|
| 入口 | `/webhook/aic001-wf10-health-v2` | `/webhook/aic001-wf10-health-v2-hardened` |
| 请求/响应协议 | 同 V2 | Header Auth、200 成功、503 显式失败分支不变；响应新增 `workflow_revision=v2.1-hardened` |
| `error_http_code` | `null`（只读 `error.httpCode`） | 修复为读取 `error.httpCode ?? error.status`，实测为 404 |
| 工作流级执行数据保存 | 默认保存 | `saveDataSuccessExecution=none`、`saveDataErrorExecution=none`、`saveManualExecutions=false`、`saveExecutionProgress=false` |
| n8n 执行数据修剪 | 默认开启 | 加固环境额外设置 `EXECUTIONS_DATA_PRUNE=false`，使被工作流禁用保存的执行记录立即硬删除 |
| 安全验证 | 发现认证头进入执行历史 | 新增 SQLite 只读执行保留验证脚本；继续检查明文 token |

必须同时有**工作流级禁用保存**和**实例级 `EXECUTIONS_DATA_PRUNE=false`**才达到本次已验证效果。只配置第一项不够：实测中 n8n 将执行记录软删除，但在默认 1 小时硬删除缓冲期内仍保留了含临时 token 的 `execution_data`。

## 3. 凭据与运行环境

凭据的生成、临时导入格式和基本隔离运行方式沿用 `README_AUTH_V2.md` 的第 3、4 节；V2.1 使用相同要求：

- credential ID：`wf10HeaderAuth01`，名称 `AIC001 WF10 Header Auth`；
- 凭据类型：`httpHeaderAuth`；
- 请求头名称：`X-AIC001-WF10-Token`；
- 临时 token 只写入隔离目录的 600 权限文件；不写入模板、仓库或报告。

先准备隔离运行环境，并加载执行保留加固片段：

```zsh
cd "$N8N_RUNTIME"
. "$N8N_RUN/env.sh"
. "<project-root>/workflows/n8n/wf10_v21_execution_hardening.env.example"
```

该环境片段只含 `EXECUTIONS_DATA_PRUNE=false`。它影响整个实例，不只是 WF10；必须按第 6 节评估其运维与日志影响。

## 4. 导入、发布与退役旧入口

使用 `README_AUTH_V2.md` 第 3 节的方法生成临时凭据，临时目录建议改为 `/tmp/aic001-wf10-v21-secrets`，然后：

```zsh
cd "$N8N_RUNTIME"
. "$N8N_RUN/env.sh"
. "<project-root>/workflows/n8n/wf10_v21_execution_hardening.env.example"

./node_modules/.bin/n8n import:credentials \
  --input="/tmp/aic001-wf10-v21-secrets/WF10_HEADER_AUTH.credential.json" \
  --include=id,name,type,data

./node_modules/.bin/n8n import:workflow \
  --input="<project-root>/workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2_HARDENED.json"

./node_modules/.bin/n8n export:workflow --all \
  --output="$N8N_RUN/evidence/workflows_with_v21.json"
```

从导出中按名称 `AIC-001 WF10 Runtime Health Report (Authenticated V2.1 Hardened)` 确认新工作流 ID，再显式发布；同时取消发布旧 V2.0 入口。示例：

```zsh
python3 - "$N8N_RUN/evidence/workflows_with_v21.json" <<'PY'
import json
import sys

workflows = json.load(open(sys.argv[1], encoding="utf-8"))
v21 = [
    w for w in workflows
    if w["name"] == "AIC-001 WF10 Runtime Health Report (Authenticated V2.1 Hardened)"
]
assert len(v21) == 1, [w["name"] for w in workflows]
print(v21[0]["id"])
PY

./node_modules/.bin/n8n publish:workflow --id="<v21-workflow-id>"
./node_modules/.bin/n8n unpublish:workflow --id="<old-v2-workflow-id>"
```

`n8n start` 前确认只读 API `http://127.0.0.1:8000/api/v1/health` 可用。不要对外暴露本机测试实例。

## 5. 验证

### 5.1 HTTP 认证与失败分支

```zsh
cd "<project-root>"
python3 scripts/check_n8n_runtime_health_v2_hardened.py \
  --token-file /tmp/aic001-wf10-v21-secrets/token.txt \
  --webhook-path /webhook/aic001-wf10-health-v2-hardened
```

可选失败分支：临时发布一个同结构工作流，凭据和设置不变，将 Webhook 路径改为 `aic001-wf10-health-v2-hardened-failure`，将 HTTP 目标改为不存在路径（本次为 `/api/v1/aic001-health-deliberate-404`），再追加：

```zsh
  --failure-webhook-path /webhook/aic001-wf10-health-v2-hardened-failure \
  --expected-failure-response-status 503 \
  --expected-upstream-error-status 404
```

脚本要求成功报告和失败报告均含 `workflow_revision=v2.1-hardened`；失败报告必须返回 `error_http_code=404`、`healthy=false`、`result=error`、HTTP 503。

### 5.2 执行数据不落盘

测试完成后、删除临时 token 之前，运行只读 SQLite 验证：

```zsh
. "$N8N_RUN/env.sh"
. "<project-root>/workflows/n8n/wf10_v21_execution_hardening.env.example"

python3 scripts/check_n8n_execution_retention_v21.py \
  --token-file /tmp/aic001-wf10-v21-secrets/token.txt \
  --database "$N8N_USER_FOLDER/.n8n/database.sqlite" \
  --require-prune-disabled
```

验证脚本要求工作流 active、四项保存设置正确、目标工作流无 `execution_entity`/`execution_data` 行，且 SQLite 任意文本列均不含临时 token。如果复用已有旧数据的隔离实例，须先按批准的清理方式处理旧执行记录，否则该检查会按设计失败。

## 6. 本次验证结果与安全边界

### 6.1 已验证

- HTTP 检查 `passed=true`：无认证/错误 token 为 403；正确 token 主工作流为 200；临时失败工作流为 503；`workflow_revision=v2.1-hardened`；`error_http_code=404`。
- 仅设置工作流级“不保存”而保留 n8n 默认修剪时，execution 10/11 被软删除但 `execution_data` 仍保留临时 token；该配置未被接受为修复。
- 增加 `EXECUTIONS_DATA_PRUNE=false` 后，主工作流和显式 503 失败工作流的新执行未生成任何新的 `execution_entity` 行。
- 另行创建临时“未捕获错误”工作流（同一 Header Auth，HTTP 目标 404，移除错误处理）测试：正确 token 返回 HTTP 500；该工作流 `execution_entity` 和 `execution_data` 均为 0 行。
- 测试最初的软删除行 10/11 已在隔离 SQLite 中清理、执行 `VACUUM` 和 WAL checkpoint；最终执行保留验证脚本输出 `passed=true`。
- 最终仅 V2.1 主工作流 active；临时失败工作流和临时未捕获错误工作流均已取消发布；n8n 已停止，端口无监听。

### 6.2 残余风险与代价（重要）

- 这不是 n8n 平台级“认证头自动脱敏”：n8n 社区实例没有启用受许可控制的数据脱敏能力，本轮也没有绕过许可；如果执行在完成前崩溃或进程中断，仍可能存在未清理的在途执行数据。访问控制、受支持分发和正式脱敏方案仍需在 S3 后续评估。
- `EXECUTIONS_DATA_PRUNE=false` 是实例级设置，会关闭所有工作流的自动修剪，不仅影响 WF10。只有配套的禁用保存设置和经过审查的保留方案时才可使用；生产/共享实例不得直接照搬。
- WF10 V2.1 的 n8n execution 历史和手动执行记录不可用于调试或审计；S3 的“日志”要求必须另行用受控、去敏的外部审计/日志方案满足，不能用“没有日志”来冒充完成。
- 手动执行路径未纳入本次实测；本结论仅覆盖已验证的 Webhook production 路径。
- 限流仍未实现。

## 7. 清理与回滚

1. 取消发布临时失败/未捕获错误工作流，确认活跃集合仅 V2.1；
2. 停止 n8n 并确认 5678/5679 无监听；
3. 在删除 token 前运行执行保留验证脚本；
4. 删除临时 token、临时凭据导入文件和临时运行测试数据；不在仓库/报告保留明文；
5. 回滚为取消发布 V2.1；旧 V2.0/V1 仅作历史材料，不应恢复其未加固入口作为生产入口；
6. 不修改 V1/V2.0 历史文件、WBS、S1/S2 记录、治理材料或历史验收材料。

## 8. 文件

| 文件 | 用途 |
|---|---|
| `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2_HARDENED.json` | V2.1 加固工作流模板（inactive；无凭据密钥） |
| `workflows/n8n/wf10_v21_execution_hardening.env.example` | 执行保留加固环境片段（实例级影响，含风险说明） |
| `scripts/check_n8n_runtime_health_v2_hardened.py` | HTTP 认证、错误码和失败分支检查脚本 |
| `scripts/check_n8n_execution_retention_v21.py` | 只读 SQLite 执行保留与明文 token 检查脚本 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_01_20261231/` | 本轮报告、证据和最终发布导出 |
