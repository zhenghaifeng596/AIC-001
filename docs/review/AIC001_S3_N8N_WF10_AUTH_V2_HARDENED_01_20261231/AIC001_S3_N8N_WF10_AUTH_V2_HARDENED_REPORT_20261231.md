# AIC-001｜S3 n8n WF10 认证 V2.1 Hardened：错误码修复与执行历史加固报告

- 报告ID：`AIC001-S3-N8N-WF10-AUTH-V2-HARDENED-01-20261231`
- 日期：2026-12-31（Asia/Shanghai）
- 阶段：S3 自动化工作流中心（WBS S3 / S3-W2）的第三个技术增量
- 编制：Harness
- 结论状态：**`S3_N8N_AUTH_V2_HARDENED_VERIFIED — S3_NOT_ACCEPTED`**
- S3 的 WBS 状态未改变：仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，`formally_accepted=false`。
- 本报告不是 S3 完整交付、不是独立审查结论，也不是创始人阶段验收。
- V1、V2.0 的历史文件、报告与哈希保持不变；本报告只记录 V2.1 Hardened 修订。

## 一、结论摘要

本轮针对上一轮 V2 的两项主要发现做了可运行修复：

1. **修复 `error_http_code`**：失败分支改为读取 `error.httpCode ?? error.status`，实测上游故意 404 时失败报告返回 HTTP 503、`error_http_code=404`。
2. **加固执行历史**：V2.1 模板关闭成功、错误、手动和进度执行数据保存，并在隔离实例增加 `EXECUTIONS_DATA_PRUNE=false`。实测主工作流、显式 503 失败工作流和未捕获错误路径在正常完成后均未留下新的 n8n execution 记录或 `execution_data`，最终 SQLite 检查无明文 token。
3. 新增只读 SQLite 执行保留验证脚本；最终验证 `passed=true`。
4. 但加固尝试中有一条重要教训：只设置工作流级“不保存”但保留 n8n 默认修剪时，n8n 会软删除执行记录并在默认硬删除缓冲期内继续保留含 token 的 `execution_data`。该尝试未被接受为修复，相关旧记录随后在隔离测试库中清理。
5. 安全代价是 WF10 V2.1 没有 n8n execution 历史，且 `EXECUTIONS_DATA_PRUNE=false` 影响整个实例；S3 的日志/审计要求仍需外部、受控、去敏的日志设计。

当前 V2.1 是已验证的本地认证工作流加固修订，不是生产可暴露实现，也不是完整 S3 验收。

## 二、授权、范围与治理边界

- 在创始人对 S3–S7 与 DOC0 的自主开发授权范围内，仅推进 S3 技术增量。
- 没有生产部署、业务数据库修改、用户/角色/权限/HBA 修改、服务变更、不可逆操作、付费服务或预算支出。
- 没有启用或购买任何许可功能；隔离实例的 license cert 未初始化。
- 没有创建 Git 提交或暂存文件；没有清理、覆盖或改动任务前已有工作树内容。
- 没有修改 `docs/governance/`、源 WBS、S1/S2 记录、S0/P2D-S1/D2 历史证据、V1/V2.0 历史文件或任何验收记录。
- 测试只使用本机隔离 n8n 实例及其 SQLite 测试库；后续清理也只作用于该隔离测试库。
- S2 仍待创始人最终确认；本轮不改变 S2 或 S3 的正式状态。

## 三、V2.0 → V2.1 变更

| 方面 | V2.0（历史） | V2.1 Hardened（本轮） |
|---|---|---|
| 入口 | `/webhook/aic001-wf10-health-v2` | `/webhook/aic001-wf10-health-v2-hardened` |
| 鉴权 | Header Auth | 不变：`X-AIC001-WF10-Token` |
| 成功响应 | 200 + V2 报告 | 200 + V2 报告，新增 `workflow_revision=v2.1-hardened` |
| 失败响应 | 503 + `error_http_code=null` | 503 + 修复后的 `error_http_code=404` |
| 工作流级执行数据保存 | 默认 | `saveDataSuccessExecution=none`、`saveDataErrorExecution=none`、`saveManualExecutions=false`、`saveExecutionProgress=false` |
| 隔离实例执行数据修剪 | 默认 `true` | `EXECUTIONS_DATA_PRUNE=false`（仅隔离加固环境） |
| 执行保留验证 | 无独立 SQLite 检查脚本 | 新增只读 `check_n8n_execution_retention_v21.py` |

V2.1 工作流仍为 6 个节点：Webhook → HTTP → 成功/失败 Code → 200/503 Respond。`workflow_variant` 保持 `runtime_health_authenticated_v2`，新增的 `workflow_revision` 用于区分加固修订。

## 四、运行环境与执行保留配置

- n8n `2.50.22`，Node `v26.15.1`，npm `11.21.3`；本机 macOS arm64 隔离运行时。
- n8n 监听 `127.0.0.1:5678`，Task Broker `127.0.0.1:5679`；只读 API 为 `http://127.0.0.1:8000/api/v1/health`。
- 最终活跃工作流：`i5Q0wtVA1DBSqtio` / `AIC-001 WF10 Runtime Health Report (Authenticated V2.1 Hardened)`，versionId `d7383f2d-74c0-49df-b91e-1aeadfb8b1d9`。
- 临时凭据只按凭据 ID/名称引用，token 值为临时生成、从文件读取、已删除；未写入模板、仓库、报告或本证据。
- n8n 默认执行修剪为 `EXECUTIONS_DATA_PRUNE=true`、硬删除缓冲为 1 小时；默认修剪下，工作流级 `saveDataSuccessExecution=none` 的执行会先被软删除，`execution_data` 仍会在缓冲期内存在。这是本轮实际观察到的问题，不能只做工作流级配置就声称修复。
- 本轮隔离环境设置 `EXECUTIONS_DATA_PRUNE=false`，使被工作流设置禁止保存的执行通过 n8n 的 `deleteInFlightExecution` 路径立即硬删除。该旧行/新行行为均已验证。

## 五、HTTP 实测结果

最终运行 `scripts/check_n8n_runtime_health_v2_hardened.py`，带成功和临时失败分支参数，退出码 0、`passed=true`：

| 场景 | 条件 | 实测 | 证据 |
|---|---|---|---|
| n8n 健康 | `GET /healthz` | HTTP 200，`status=ok` | 最终检查脚本 |
| 直接 API 健康 | `GET http://127.0.0.1:8000/api/v1/health` | HTTP 200，`status=ok`、`database=ok` | 最终检查脚本 |
| V2.1 无认证 | 不带认证头 | HTTP 403 | 最终检查脚本 |
| V2.1 错误 token | 错误认证头值 | HTTP 403 | 最终检查脚本 |
| V2.1 正确 token | 临时正确 token | HTTP 200，`healthy=true`、`result=ok`、`workflow_revision=v2.1-hardened` | 最终检查脚本 |
| 临时失败工作流无认证 | 不带认证头 | HTTP 403 | 最终检查脚本 |
| 临时失败工作流正确 token | 上游故意 404 | HTTP 503，`result=error`、`error_http_code=404`、错误描述包含 404 | 最终检查脚本 |
| 旧 V2.0 入口 | 已取消发布 | HTTP 404，webhook 未注册 | 手工 curl |
| 临时未捕获错误工作流正确 token | 移除 HTTP 错误捕获后上游 404 | HTTP 500，响应 `{"message":"Error in workflow"}` | 保留验证观察 |

成功响应中新增的修订标识及失败响应中的错误码已被最终脚本验证；失败响应现在为：

```json
{
  "workflow_code": "WF10",
  "workflow_variant": "runtime_health_authenticated_v2",
  "workflow_revision": "v2.1-hardened",
  "healthy": false,
  "result": "error",
  "error_name": "AxiosError",
  "error_description": "404 - \"{\\\"detail\\\":\\\"Not Found\\\"}\"",
  "error_http_code": 404,
  "message": "AIC-001 health API check failed; no healthy report was produced."
}
```

## 六、执行保留加固实测

### 6.1 仅设置工作流级“不保存”（未接受为修复）

在默认 `EXECUTIONS_DATA_PRUNE=true` 下，V2.1 主工作流和显式 503 失败工作流的成功执行生成了 execution 10 和 11，但被执行记录标记为 soft-deleted；SQLite 中仍有 2 行 `execution_data`，并实际检出临时 token。

结论：**仅工作流级设置不够，因为 n8n 默认的修剪流程会先软删除并在硬删除缓冲期内保留数据。**该观察记录在保留证据中，随后对这两条测试记录执行了清理。这里清理的是隔离 n8n 测试库，不是项目业务数据库。

### 6.2 增加 `EXECUTIONS_DATA_PRUNE=false` 后

- 重新运行主工作流成功路径和显式 503 失败路径后，查询 `execution_entity` / `execution_data`：**没有新增 V2.1 execution 行**，最大 execution ID 仍为 11（旧测试行），新测试没有产生 12、13 等记录。
- 临时未捕获错误工作流实测 HTTP 500；该工作流 `execution_entity` 0 行、`execution_data` 0 行，说明 `saveDataErrorExecution=none` 的错误路径在该配置下没有保留 token。
- 最终只读保留检查（对 V2.1 工作流）返回 `passed=true`：工作流 active、四项保存设置正确、`execution_entity_rows_for_workflow=0`、`execution_data_rows_for_workflow=0`、`plaintext_token_text_locations=[]`、`EXECUTIONS_DATA_PRUNE=false`。
- 初始软删除的 execution 10/11 已在隔离 SQLite 中删除，外键级联清理 `execution_data`；随后执行 `VACUUM` 与 WAL checkpoint，最终扫描无明显 token 位置。

### 6.3 最终活跃与停止状态

- 最终已发布集合仅剩 V2.1 主工作流。
- 旧的 V2.0 主工作流、V1、历史失败工作流、V2.1 临时失败工作流和临时未捕获错误工作流均不是 active。
- n8n 已停止，5678/5679 无监听。
- 临时 token 与凭据导入文件已删除；临时证据目录中无 token 文件。

## 七、安全评估、代价与遗留

### 7.1 已解决的已验证项

- Header Auth 无/错 token 403、正确 token 200 已复测。
- `error_http_code` 已修复为上游 404，并通过检查脚本断言。
- 在测试的隔离配置下，WF10 V2.1 的 Webhook 成功、被捕获错误、未捕获错误路径均未把临时 token 写入可保留的 execution 数据。

### 7.2 仍存在的风险与代价

- **不是平台级自动脱敏**：n8n 社区实例未启用受许可控制的数据脱敏能力；本轮没有依赖或绕过许可。如果进程崩溃、在途执行被中断，仍可能产生未清理数据；该场景未测试。
- **执行历史被牺牲**：WF10 V2.1 通过禁用执行保存避免 token 落盘，因此没有可供调试/审计的 n8n execution 历史。S3 对“日志”的要求不能由此视为完成；需要另行实现受控、去敏的外部审计/日志。
- **实例级影响**：`EXECUTIONS_DATA_PRUNE=false` 会关闭该实例所有工作流的自动修剪，不只 WF10。共享/生产实例必须另行设计保留方案，不能直接照搬。
- **手动执行未纳入实测**：本轮验证的是 Webhook production 路径；手动执行路径及手动执行保留需另行核验。
- **限流未实现**：仍只有 Header Auth，没有认证后限流或暴力尝试保护。
- **完整 S3 范围未完成**：更完整核心工作流、持久化部署、备份恢复、受支持分发、告警、外部日志、独立审查和创始人验收均未完成。

## 八、清理与回滚

1. 取消发布临时失败、未捕获错误工作流；确认活跃集合仅 V2.1 主工作流。
2. 停止 n8n，确认 5678/5679 无监听。
3. 在删除 token 前运行只读 SQLite 保留验证，结果为 `passed=true`。
4. 删除临时 token、临时凭据导入文件和临时证据中的任何敏感副本；本次未产生含 token 的仓库证据。
5. 隔离测试库中的旧软删除行 10/11 已从测试库删除；只影响隔离 n8n 测试库，不影响业务数据库。
6. 回滚方法为取消发布 V2.1；旧 V1/V2.0 仅作为历史材料保留，不应恢复其未加固入口作为生产入口。
7. 未修改 V1/V2.0 历史文件、WBS、S1/S2、治理材料或历史验收记录。

## 九、阶段结论与下一步

**本轮结论：`S3_N8N_AUTH_V2_HARDENED_VERIFIED — S3_NOT_ACCEPTED`。**

下一轮至少需要：

1. 设计并测试认证 Webhook 的限流；
2. 设计去敏外部日志/审计方案，补上关闭 n8n execution 历史后的可观测性缺口；
3. 推进更完整的核心工作流（当前 WF10 仍只是只读健康检查切片）；
4. 完成后进入持久化部署、备份恢复、受支持分发与独立审查/创始人验收。

## 十、文件与 SHA256

所有哈希在文件写定后由外部命令计算：

| 文件 | SHA256 | 用途 |
|---|---|---|
| `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2_HARDENED.json` | `edffad5b9dfbd4a1a7fee7f5ad7dc3346eedfb7509c4f0b4f8fb991c3cad3439` | V2.1 加固工作流模板 |
| `workflows/n8n/README_AUTH_V2_HARDENED.md` | `8d87bd1dae7c97b637bd2b8b1bab41d35ac7fa58811af360a4d4412aca3124cc` | V2.1 运行、验证与安全说明 |
| `workflows/n8n/wf10_v21_execution_hardening.env.example` | `0953a620500757a8ebbffaa08f7e67e304e4bb4c52b387cccfd98db0540ca51c` | 执行保留加固环境片段 |
| `scripts/check_n8n_runtime_health_v2_hardened.py` | `11023a5fc7e9300130a482647663df63270ddf42f184e15f088dc2d0e7c2e76d` | HTTP 认证、修订号、失败分支和 `error_http_code` 检查 |
| `scripts/check_n8n_execution_retention_v21.py` | `8c63d0eb5e101ee28d7a14e4b32409c0ea4db56884a8a5e3fecf87988fb7f34c` | 只读 SQLite 执行保留与 token 检查 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_CHECK_RESULT_20261231.json` | `9b67f4f8d286fea1c8ecc5e5b0c1b2a4e059ab8c7b150e80c0f0039af7e4aaa7` | 最终 HTTP 检查结果 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_RETENTION_OBSERVATION_20261231.json` | `bd022b95267d198e19bfc92a8551cc3a6633193c9c8b202bfa28a0519fc78653` | 默认修剪失败观察、加固后成功、未捕获错误、清理与最终数据库状态 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_PUBLISHED_EXPORT_20261231.json` | `55f4a0f45ce64f89b897a88818132feff5987bbabace99dfdd8622a4de4a9752` | 最终已发布 V2.1 导出 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_HARDENED_EVIDENCE_20261231.json` | `e060959c3e33bcbd658e0feae8718dfda0e2cea53879460e6a60f612f941527a` | 本轮机器可读证据 |

本报告的 SHA256 在最终交付消息中给出，不在正文自含。

**最终状态：`S3_N8N_AUTH_V2_HARDENED_VERIFIED — S3_NOT_ACCEPTED`。S3 继续实现，正式验收权保留给创始人。**
