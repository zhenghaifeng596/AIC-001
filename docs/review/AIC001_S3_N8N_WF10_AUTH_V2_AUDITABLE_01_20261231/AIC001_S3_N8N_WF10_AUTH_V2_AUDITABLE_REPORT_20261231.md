# AIC-001｜S3 n8n WF10 认证 V2.2 Auditable：认证头隐藏与执行日志恢复报告

- 报告ID：`AIC001-S3-N8N-WF10-AUTH-V2-AUDITABLE-01-20261231`
- 日期：2026-12-31（Asia/Shanghai）
- 阶段：S3 自动化工作流中心（WBS S3 / S3-W2）的第四个技术增量
- 编制：Harness
- 结论状态：**`S3_N8N_AUTH_V2_AUDITABLE_VERIFIED — S3_NOT_ACCEPTED`**
- WBS 状态未改变：S3 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，S3-W2 仍为 `NOT_IMPLEMENTED`，`formally_accepted=false`。
- 本报告不是完整 S3 验收、不是独立审查结论，也不是创始人阶段验收。

## 一、结论摘要

本轮找到了上一轮安全缺口的一般性修复方式：

1. n8n 2.50.22 的 Webhook 节点从 `typeVersion 2.3` 起，会把内置认证实际消费的请求头在节点输出中替换为 `**hidden**`。V1、V2、V2.1 使用的是 typeVersion 2，所以自定义 `X-AIC001-WF10-Token` 会进入执行历史。
2. V2.2 把 Webhook 升级到 typeVersion 2.3，保留显式 503 失败分支和已修复的 `error_http_code=404`，并在成功/失败报告中加入 `execution_id`。
3. 因此本轮不再需要 V2.1 的“关闭执行数据保存 + `EXECUTIONS_DATA_PRUNE=false`”方案：V2.2 恢复 n8n 默认执行日志，同时认证头在 Webhook 输出和错误分支中均不显示为明文。
4. 实际触发成功、显式 503、未捕获错误三条路径，产生 execution 15–19，均可在 SQLite 中按 execution ID/时间/状态查询；主工作流、显式失败、未捕获错误三个日志验证均 `passed=true`，全文本列扫描无临时 token。
5. S3-1 至 S3-5 的本地技术证据现已具备；S3-6 的正式阶段测试集、独立审查和创始人验收仍未完成。S3 仍不得自行标为验收通过。

## 二、授权、范围与治理边界

- 在创始人对 S3–S7 与 DOC0 的自主开发授权范围内，仅推进 S3 技术增量。
- 本轮没有生产部署、业务数据库 schema/数据修改、用户/角色/权限/HBA 修改、不可逆操作、付费服务或预算支出；未启用任何许可功能。
- 没有创建 Git 提交或暂存文件；没有清理、覆盖或改动任务前已有内容。
- 没有修改 `docs/governance/`、源 WBS、S1/S2、S0/P2D-S1/D2 历史证据、历史验收材料或 V1/V2.0/V2.1 文件。
- n8n 使用隔离本地运行目录；所有测试只触及隔离 n8n SQLite 测试库，不是业务数据库。
- S2 仍待创始人最终确认，本轮不改变 S2/S3 正式状态。

## 三、V2.1 → V2.2 变更与依据

| 方面 | V2.1 Hardened（历史） | V2.2 Auditable（本轮） |
|---|---|---|
| Webhook 节点 | typeVersion 2 | **typeVersion 2.3** |
| 被消费认证头的执行数据 | 因关闭保存而不落盘 | Webhook 输出与错误分支均为 `**hidden**` |
| 执行数据保存 | 全部关闭 | `saveDataSuccessExecution=all`、`saveDataErrorExecution=all`、`saveManualExecutions=true`、`saveExecutionProgress=false` |
| 执行修剪 | 曾要求 `EXECUTIONS_DATA_PRUNE=false` | 恢复 n8n 默认 `true`，无需实例覆盖 |
| 日志关联 | 无 n8n execution 历史 | 成功/失败报告包含 `execution_id`，可定位真实执行记录 |
| 入口 | `/webhook/aic001-wf10-health-v2-hardened` | `/webhook/aic001-wf10-health-v2-auditable` |
| 修订标识 | `v2.1-hardened` | `v2.2-auditable` |
| `error_http_code` | 404（已修复） | 保持 404 |

n8n 2.50.22 的 `n8n-nodes-base/dist/nodes/Webhook/utils.js` 定义了 `HIDE_CONSUMED_AUTH_HEADERS_VERSION = 2.3`，并通过 `redactedHeaders(req)` 将已完成 Webhook 认证的请求头替换为 `**hidden**`。这是 Webhook 节点的原生行为，不是受许可控制的通用数据脱敏功能；隔离实例未初始化 license cert，本轮也未使用付费/许可功能。

## 四、运行环境与快照

- n8n `2.50.22`，Node `v26.15.1`，npm `11.21.3`，本机 macOS arm64 隔离运行时。
- n8n 监听 `127.0.0.1:5678`，Task Broker `127.0.0.1:5679`；`/healthz` 返回 HTTP 200 `{"status":"ok"}`。
- 最终活跃工作流：`LfV5zOWsLdNG9tZl` / `AIC-001 WF10 Runtime Health Report (Authenticated V2.2 Auditable)`，versionId `35cec0a7-d881-46cb-957b-b648f898e68e`。
- 被测 API：`GET http://127.0.0.1:8000/api/v1/health`，HTTP 200，`status=ok`、`database=ok`。
- 执行修剪未设置环境覆盖，保持 n8n 默认 `true`；运行快照保存在证据中。
- 临时 token 文件、临时凭据目录已删除；n8n 已停止，5678/5679 无监听。

## 五、实际测试结果

### 5.1 HTTP 与错误注入

最终 V2.2 检查脚本返回 `passed=true`：

| 场景 | 条件 | 实测 |
|---|---|---|
| n8n 健康 | `GET /healthz` | HTTP 200，`status=ok` |
| 直接 API 健康 | `GET /api/v1/health` | HTTP 200，`database=ok` |
| 主入口无认证 | 不带认证头 | HTTP 403 |
| 主入口错误 token | 错误认证头值 | HTTP 403 |
| 主入口正确 token | 临时正确 token | HTTP 200，`healthy=true`、`result=ok`、`workflow_revision=v2.2-auditable`、`execution_id=17` |
| 显式失败入口无认证 | 不带认证头 | HTTP 403 |
| 显式失败入口正确 token | 上游故意 404 | HTTP 503、`result=error`、`error_http_code=404`、`execution_id=18` |
| 未捕获错误入口正确 token | 移除 HTTP 错误处理，上游故意 404 | HTTP 500，`{"message":"Error in workflow"}` |
| 旧 V2.1 入口 | 已取消发布 | HTTP 404，webhook 未注册 |

失败响应摘要（去敏）：

```json
{
  "workflow_code": "WF10",
  "workflow_variant": "runtime_health_authenticated_v2",
  "workflow_revision": "v2.2-auditable",
  "execution_id": "18",
  "healthy": false,
  "result": "error",
  "error_name": "AxiosError",
  "error_description": "404 - \"{\\\"detail\\\":\\\"Not Found\\\"}\"",
  "error_http_code": 404,
  "message": "AIC-001 health API check failed; no healthy report was produced."
}
```

### 5.2 真实 execution 与日志

| Execution | 工作流 | n8n 状态 | 开始（数据库时间） | 停止（数据库时间） | 说明 |
|---|---|---|---|---|---|
| 15 | V2.2 主工作流 | success | 2026-12-31 07:54:11.734 | 2026-12-31 07:54:11.768 | 手工成功触发 |
| 16 | V2.2 显式失败测试 | success | 2026-12-31 07:54:11.793 | 2026-12-31 07:54:12.312 | 404 被捕获，显式 503 分支；execution 状态为 success 是预期语义 |
| 17 | V2.2 主工作流 | success | 2026-12-31 07:55:02.243 | 2026-12-31 07:55:02.256 | 最终检查脚本触发 |
| 18 | V2.2 显式失败测试 | success | 2026-12-31 07:55:02.264 | 2026-12-31 07:55:02.782 | 最终检查脚本触发，显式 503 分支 |
| 19 | V2.2 未捕获错误测试 | **error** | 2026-12-31 07:55:41.233 | 2026-12-31 07:55:41.778 | 未捕获错误失败记录；HTTP 500 |

日志验证结果：

- 主工作流：2 条 execution、2 条 execution_data，status 含 success，Webhook `typeVersion=2.3`，HTTP `headerAuth`；`passed=true`。
- 显式失败测试：2 条 execution，均 status success、result=error 的显式 503 分支；`passed=true`。
- 未捕获错误测试：1 条 execution，status=error；`passed=true`。
- 三条验证的 SQLite 全文本列扫描均返回无明文 token；执行数据中 `x-aic001-wf10-token` 值为 `**hidden**`。
- 去敏执行摘要显示，Webhook 节点输出与 HTTP error 分支携带的认证头值均为 `**hidden**`；HTTP error 对象保留 `AxiosError`、404 状态和错误描述，便于定位。

## 六、S3 验收证据矩阵（本地）

| 验收项 | 本地证据状态 | 证据 |
|---|---|---|
| S3-1 启动/健康/端口/配置 | 已验证 | n8n 2.50.22 在 `127.0.0.1:5678` 运行；`/healthz` 200；5678/5679 监听；运行时/版本/端口/配置快照 |
| S3-2 核心工作流实际触发 | 已验证 | WF10 V2.2 已导入/发布；真实触发产生 execution 15/17 等；最终导出和去敏执行摘要 |
| S3-3 API 连接与审计 | 已验证 | HTTP 节点调用真实 `/api/v1/health` 并取得 200；执行日志记录节点输出；认证头在执行数据中为 `**hidden**` |
| S3-4 可预期失败注入 | 已验证 | 显式失败工作流返回 503/result=error（execution 18）；未捕获错误注入返回 500 且 n8n execution 19 为 error |
| S3-5 日志与健康查询 | 已验证（本地） | execution 15–19 可按 ID/时间/状态定位；主/显式失败/未捕获错误三次只读日志验证通过；健康输出保存在快照 |
| S3-6 阶段测试集、独立审查、创始人验收 | **未完成** | 本轮为本地技术测试与证据；尚未完成阶段测试集冻结、独立审查和创始人正式验收 |

**结论：** S3-1 至 S3-5 的本地技术验收证据已具备，但 S3-6 未完成，且 WBS 仍要求 S1 映射/S2 最终验收前置，因此 S3 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`。本报告可作为后续独立审查与创始人决策的输入，不替代审查和验收。

## 七、安全评估、残余风险与限制

- 已实际验证 Webhook 2.3 的认证头隐藏；这是比 V2.1 关闭日志更可取的方案，因为恢复了 execution 记录能力。
- 只有内置认证实际消费的请求头会被隐藏；如果未来把秘密放入查询参数、请求体或其他自定义头，它们仍可能进入执行日志。不得将认证材料放到这些位置。
- execution 日志仍包含节点业务输入/输出和错误详情；应限制 n8n 执行历史访问权限、保护 SQLite/密钥、禁止把原始 execution 数据写入仓库或公开报告。
- 该行为依赖 Webhook 节点 `typeVersion >= 2.3`。升级 n8n 后需重新验证；不得把节点降级为 2.0。
- 尚未实现限流；S3 最低验收表没有把它列为必需项，但正式对外部署前应补充。
- 尚未完成持久化生产部署、受支持分发、备份恢复、外部监控/告警等运维加固；n8n 2.x npm 分发弃用提示仍存在。
- S3-6 要求的独立审查和创始人验收未完成；本轮不改变 S3/S2 状态。

## 八、清理、回滚与终态

1. 临时显式失败工作流 `7zWN8j2sYAu7lQ8i` 和临时未捕获错误工作流 `Z4mXbBjF2C8iE3Eo` 已取消发布。
2. 最终已发布集合仅剩 V2.2 主工作流 `LfV5zOWsLdNG9tZl`；旧 V2.1/V2.0/V1 均非 active。
3. n8n 已停止，5678/5679 无监听。
4. execution 15–19 为不含明文 token 的真实日志，保留用于 S3-2/S3-4/S3-5 审计；临时 token 文件和凭据导入目录已删除。
5. 回滚方式为取消发布 V2.2 并按需恢复 V2.1；恢复 V2.1 时必须同时使用其执行保留加固环境，否则其旧漏洞会重新出现。V1/V2.0 仅作历史材料，不作为生产入口。
6. 未修改 V1/V2.0/V2.1 历史文件、WBS、S1/S2、治理材料或历史验收记录。

## 九、阶段结论与下一步

**本轮结论：`S3_N8N_AUTH_V2_AUDITABLE_VERIFIED — S3_NOT_ACCEPTED`。**

下一步建议：

1. 形成 S3-6 正式审查/验收材料，提交 ChatGPT 独立审查与创始人决定；
2. 在正式对外部署前评估限流、持久化部署、备份恢复、受支持 n8n 分发和日志访问管理；
3. 继续保持 S3/S2 状态不变，不将本报告当作阶段验收；
4. S3 经独立审查和创始人验收后，再按依赖推进 S4–S7 及 DOC0。

## 十、文件与 SHA256

所有哈希在文件写定后由外部命令计算：

| 文件 | SHA256 | 用途 |
|---|---|---|
| `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2_AUDITABLE.json` | `a2a47fe6a92ec1e616e4a30c2e13f1ea1c63e77f7a534bcf7109667e825bcd53` | V2.2 工作流模板 |
| `workflows/n8n/README_AUTH_V2_AUDITABLE.md` | `b1ddf63d24d69d28906faec2e953792394cb8974d807c8a17802241666d95721` | V2.2 运行与验证说明 |
| `scripts/check_n8n_runtime_health_v2_auditable.py` | `30694f7df0060e1b9a0c8e2faf7edd081fbd23627437074b90d94a75d3d5d0bf` | HTTP 认证/错误码/execution_id 检查 |
| `scripts/check_n8n_execution_logging_v22.py` | `f0592a5a2c1801f804ee08dc9e0c37580c76087f7dd61f643057f2bf10d4774c` | SQLite 日志/隐藏头/token 检查 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_CHECK_RESULT_20261231.json` | `225426e00725e2639e22cfa21ed00fb8534a58f6ca69f846861247ff0d4c858b` | 最终 HTTP 检查结果 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_LOGGING_CHECKS_20261231.json` | `00074a094a13a5bc55a3785411c0a120e5357d84e21700df230e2bfb1e1f6be1` | 三类工作流日志验证结果 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_EXECUTIONS_SANITIZED_20261231.json` | `ac8a74f987f05393267a5186193f5ebe0cf670ea94b820886abc8e347f8080f2` | execution 15–19 去敏摘要 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_RUNTIME_SNAPSHOT_20261231.json` | `cf457c2f930039cc6def8e0df4eb77266ccc641ddd4c0d2098981242d2dc2f57` | 运行时、端口、健康与配置快照 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_PUBLISHED_EXPORT_20261231.json` | `299ea52e71bff98feee99bd42e9854b10332b50de450f166a34c92d234172a3a` | 最终 V2.2 发布导出 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_AUDITABLE_EVIDENCE_20261231.json` | `1e0de7604865cadebc90c7261704c2c36f68724255de732acd40ad21d53eb9fc` | 本轮机器可读证据 |

本报告的 SHA256 在最终交付消息中给出，不在正文自含。

**最终状态：`S3_N8N_AUTH_V2_AUDITABLE_VERIFIED — S3_NOT_ACCEPTED`。S3-6 独立审查与创始人验收仍待完成。**
