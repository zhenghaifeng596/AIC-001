# AIC-001｜S3 n8n WF10 认证 V2 与显式失败分支实施报告

- 报告ID：`AIC001-S3-N8N-WF10-AUTH-V2-01-20261231`
- 日期：2026-12-31（Asia/Shanghai）
- 阶段：S3 自动化工作流中心（WBS S3 / S3-W2）的第二个技术增量
- 编制：Harness
- 结论状态：**`S3_N8N_AUTH_V2_VERIFIED — S3_NOT_ACCEPTED`**
- 本报告不改变 S3 的 WBS 状态：仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，`formally_accepted=false`。
- 本报告不是 S3 完整交付、不是独立审查结论、也不是创始人阶段验收。
- V1 报告及其证据保持不变；本报告仅记录在 V1 之上的认证 V2 增量。

## 一、结论摘要

本轮在隔离的本地 n8n 实例中，将 WF10 从“未鉴权的最小成功/失败验证”推进为带鉴权、成功响应和显式失败响应的 V2，并实际运行了可重复检查脚本：

1. V2 已发布，入口为 `GET /webhook/aic001-wf10-health-v2`，使用 n8n `httpHeaderAuth` 凭据校验请求头 `X-AIC001-WF10-Token`。
2. 无认证头或错误 token 的请求返回 HTTP 403；正确临时 token 的请求返回 HTTP 200，报告包含 `healthy=true`、`result=ok`、`api_status=ok`、`database_status=ok`。
3. 上游 API 返回故意 404 时，V2 不产生未处理的工作流错误，而是经错误输出分支返回 HTTP 503 和结构化 `result=error` 报告；n8n execution 记录为 `success`（错误已处理）。
4. 旧 V1 未认证入口已取消发布，实测返回 HTTP 404；最终已发布集合仅有 V2 主工作流。
5. 新增只读认证检查脚本，实际运行通过：检查了 n8n 健康、直接 API 健康、403 拒绝路径、200 成功路径、字段一致性，以及可选的 503 失败分支。
6. 新发现并如实记录一项安全缺口：n8n 执行历史会保存 Webhook 收到的认证请求头（包括临时 token），也会把请求头带入错误分支条目。本轮没有修复该行为；仅在隔离测试实例中清理了执行数据中的临时 token，并删除了明文临时凭据文件。
7. 仍有一项功能缺陷：失败报告中的 `error_http_code` 当前为 `null`；上游错误条目的 `error.status` 实际为 404，但失败分支代码只读取 `error.httpCode`。该缺陷不在本轮宣称已修复。

因此，本轮完成了“带认证入口、拒绝路径、成功路径、显式失败分支、重复检查脚本”的真实运行验证；但鉴于执行历史泄露认证头、限流未实现、完整核心工作流和持久化部署未完成，不能将 S3 标为验收通过。

## 二、授权、范围与治理边界

- 工作在创始人对 S3–S7 与 DOC0 的自主开发授权范围内进行；本轮仅推进 S3 的技术增量。
- 本轮没有生产部署、业务数据库 schema/数据修改、用户/角色/权限/HBA 修改、服务变更、不可逆操作、付费服务或预算支出。
- 本轮没有创建 Git 提交或暂存文件；工作树已有任务前未提交内容未被清理或覆盖。
- 没有修改 `docs/governance/`、源 WBS、S2 复核材料、历史 S0/P2D-S1/D2 证据、V1 历史文件或任何既有验收记录。
- S2 仍保持上一轮交付后的待创始人确认状态；本轮技术工作不把 S2 或 S3 标为已验收。
- n8n 安装在源码树外的临时目录；未将 `node_modules`、n8n SQLite 数据库、加密密钥或真实凭据写入仓库。

## 三、V1 → V2 变更

| 方面 | V1（历史增量） | V2（本轮） |
|---|---|---|
| 入口 | `GET /webhook/aic001-wf10-health` | `GET /webhook/aic001-wf10-health-v2` |
| 鉴权 | 无 Webhook 鉴权 | Webhook `headerAuth`，校验 `X-AIC001-WF10-Token` |
| 凭据 | 无 | 运行时凭据 `wf10HeaderAuth01` / `AIC001 WF10 Header Auth`；模板只保存引用 |
| HTTP 节点错误处理 | 未捕获；故意 404 时 execution `error`、Webhook 500 | `onError=continueErrorOutput`；错误进入显式失败分支 |
| 成功响应 | HTTP 200 报告 | HTTP 200 报告，字段增加 `workflow_variant=runtime_health_authenticated_v2` |
| 失败响应 | n8n 默认 HTTP 500 | HTTP 503，结构化 JSON，`healthy=false`、`result=error` |
| 执行状态语义 | 上游失败使 n8n execution 为 `error` | 错误被捕获处理，n8n execution 为 `success`（预期行为） |
| 可重复检查 | V1 未认证检查脚本 | V2 认证检查脚本，覆盖拒绝/成功/可选失败分支 |

V2 工作流模板的节点与连接均由本地实例导出确认：Webhook → HTTP → 两个 Code 节点 → 两个 Respond 节点，共 6 个节点；正常输出走 200 响应节点，错误输出走 503 响应节点。

## 四、运行环境与凭据

- n8n `2.50.22`，Node `v26.15.1`，npm `11.21.3`，本地 macOS arm64 隔离运行时。
- n8n 监听 `127.0.0.1:5678`，Task Broker `127.0.0.1:5679`；API 服务在 `127.0.0.1:8000`。
- 被测 API 为只读 `GET http://127.0.0.1:8000/api/v1/health`。
- 临时 token 在隔离运行目录中生成，文件权限 600；token 通过 n8n `import:credentials` 导入到临时实例，真实值没有写入工作流模板、仓库或本报告。
- 凭据仅用于本地隔离测试；测试结束后明文 token 文件与临时凭据导入文件已删除。临时 n8n 进程已停止。
- n8n npm 包提示该分发在 v3 起弃用、2.x 仅保留安全修复；正式 S3/生产前需要评估受支持的分发方式。
- 与 V1 相同的可选项限制仍在：可选的 Kafka 原生模块未构建，但不影响本工作流使用的 JavaScript Code、HTTP 与 SQLite。

## 五、实际测试结果

| 场景 | 条件 | 实测 | 证据来源 |
|---|---|---|---|
| n8n 自身健康检查 | `GET /healthz` | HTTP 200，`status=ok` | 重复检查脚本 |
| 直接 API 健康检查 | `GET http://127.0.0.1:8000/api/v1/health` | HTTP 200，API/database 均 `ok` | 重复检查脚本 |
| V2 主入口无认证 | 不带认证头 | HTTP 403，`Authorization data is wrong!` | 首次手工 curl；脚本复测 |
| V2 主入口错误 token | 错误认证头值 | HTTP 403 | 首次手工 curl；脚本复测 |
| V2 主入口正确 token | 正确临时 token | HTTP 200，`healthy=true`、`result=ok` | 首次手工 curl（execution 6）；脚本复测（execution 8） |
| 旧 V1 未认证入口 | V1 已取消发布 | HTTP 404，webhook 未注册 | 首次手工 curl |
| V2 临时失败入口无认证 | 不带认证头 | HTTP 403 | 首次手工 curl；脚本复测 |
| V2 临时失败入口正确 token | 上游目标为不存在的 API 路径，返回 404 | HTTP 503，`result=error`，错误描述包含 404 | 首次手工 curl（execution 7）；脚本复测（execution 9） |

成功响应摘要（去敏）：

```json
{
  "workflow_code": "WF10",
  "workflow_variant": "runtime_health_authenticated_v2",
  "api_status": "ok",
  "database_status": "ok",
  "healthy": true,
  "result": "ok"
}
```

失败响应摘要（去敏）：

```json
{
  "workflow_code": "WF10",
  "workflow_variant": "runtime_health_authenticated_v2",
  "healthy": false,
  "result": "error",
  "error_name": "AxiosError",
  "error_description": "404 - \"{\\\"detail\\\":\\\"Not Found\\\"}\"",
  "error_http_code": null,
  "message": "AIC-001 health API check failed; no healthy report was produced."
}
```

四次 V2 执行的 n8n 状态均为 `success`：

- execution 6：V2 主工作流，成功报告；
- execution 7：临时失败工作流，错误被捕获后正常完成 503 响应；
- execution 8：认证检查脚本复测主工作流；
- execution 9：认证检查脚本复测临时失败工作流。

execution 7/9 不是 n8n 未处理错误；这是 V2 相对 V1 的预期变化。原始解码执行数据含认证请求头，未写入仓库；证据文件只保留去敏执行摘要。

## 六、可重复认证检查脚本

新增 `scripts/check_n8n_runtime_health_v2.py`。其行为：

- token 只从 `--token-file` 读取，不打印、不写入输出 JSON；
- 检查 n8n `/healthz`、直接 API health；
- 验证无认证头与错误 token 均为 403；
- 验证正确 token 为 200，`workflow_variant`、健康字段、时间和 API 对账字段正确，并断言响应没有回显 token；
- 通过 `--failure-webhook-path` 可选验证临时失败工作流：无认证为 403、正确 token 为 503、`healthy=false`、`result=error`、错误描述包含上游 404；
- 不启动/停止/发布/取消发布任何服务或工作流，不写业务数据库。

首次真实运行（带失败分支参数）退出码为 0，输出 `passed=true`；结果保存在 `AIC001_S3_N8N_WF10_AUTH_V2_CHECK_RESULT_20261231.json`。脚本同时通过 `py_compile`、`ruff check` 和 `ruff format --check`。

## 七、安全发现与已知缺陷

### 7.1 认证头进入 n8n 执行历史（未修复）

本轮首次解码执行记录时发现，n8n 的 Webhook 节点会在执行数据中保存收到的请求头，包含 `x-aic001-wf10-token` 的明文值；HTTP 节点的错误输出条目也携带了原始请求头。因此 Header Auth 只保护“入口”，并不自动保护执行历史中的认证材料。

- 这是运行平台行为造成的安全缺口，本轮没有修复；
- 测试期间的原始执行解码曾在临时工具输出中出现过第一次生成的临时 token；随后用新生成的临时 token 重新导入凭据进行复测，第一枚 token 不再有效；
- 两次测试的全部明文 token 文件、临时凭据导入文件均已删除；临时工具输出不属于仓库或报告；
- 隔离实例的 `execution_data` 中，两轮测试各发现 2 行含临时 token，已用占位符替换；随后执行了 SQLite `VACUUM` 和 WAL checkpoint，清理后扫描为 0；
- 原始含 token 的执行导出 `execution7_raw.json` 已删除；仓库内证据只包含去敏摘要；没有 token 值写入仓库或本报告。

在正式部署或对外暴露前，必须另行评估并落实执行历史访问控制、关闭/缩短执行数据保存、敏感请求头脱敏、token 轮换和清理等措施。不能把本轮 V2 当作已解决该风险的生产实现。

### 7.2 `error_http_code` 为 null（未修复）

失败分支接收到的上游错误对象中，错误状态保存在 `error.status=404`（同时有 `error.code=ERR_BAD_REQUEST`），而失败报告 Code 节点当前只读取 `error.httpCode`，因此返回 `error_http_code: null`。错误描述已经包含 404，503 响应结构也已生效，但错误状态码字段仍需修复并回归。证据中的去敏执行摘要保留了该上游错误字段，便于下一轮修复。

### 7.3 尚未实现的能力

- Webhook 限流尚未实现；
- 完整核心业务工作流、告警通知、持久化部署、备份与恢复、外部 task runner、升级/长期运行策略未完成；
- 未进行独立审查，也未取得创始人 S3 正式验收；
- 与 V1 相同的 npm 分发弃用提示仍存在。

## 八、清理、回滚与终态

1. 测试结束后已停止 n8n；确认 5678/5679 无监听。
2. 临时失败工作流 `AIC-001 WF10 Authenticated FAILURE TEST V2` 已取消发布；最终已发布集合仅剩 `AIC-001 WF10 Runtime Health Report (Authenticated V2)`。
3. 已删除临时 token 文件、临时凭据导入文件和含 token 的原始执行导出；临时凭据目录已删除。
4. 已在隔离 SQLite 中将两轮测试的临时 token 替换为占位符并压缩数据库；未修改业务数据库。
5. 回滚方式为取消发布 V2；V1 文件仅保留作历史复核，其未认证入口不应恢复为对外可用入口。
6. 未改动任何 V1 历史文件、WBS、S1/S2 记录或历史验收材料。

## 九、阶段结论与下一步

**本轮结论：`S3_N8N_AUTH_V2_VERIFIED — S3_NOT_ACCEPTED`。**

S3 仍未达到完整交付或正式验收条件。下一步至少包括：

1. 修复 `error_http_code` 提取并回归成功/失败分支；
2. 处理认证请求头进入执行历史的问题，记录执行历史访问与保留策略；
3. 为 V2 鉴权入口设计和实现限流；
4. 选择并实现下一条更完整的核心工作流，不将 WF10 的只读健康检查冒充完整业务自动化；
5. 完成持久化部署、备份恢复、受支持分发和运行手册；
6. 在剩余范围完成后提交独立审查，并由创始人决定 S3 正式验收。S2 的最终验收也仍待创始人确认。

## 十、文件与 SHA256

所有哈希在文件写定后由外部命令计算：

| 文件 | SHA256 | 用途 |
|---|---|---|
| `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT_SECURE_V2.json` | `5638f93a4ad028c464c974d0c3abcad6edd4d9d1f1b60a5e719c3cb8e89b409b` | 认证 V2 工作流模板 |
| `workflows/n8n/README_AUTH_V2.md` | `34f74f201025040520d9c6a8a3399c02650996353e21f0eb6e83f24953cb51c1` | V2 运行、验证、安全与清理说明 |
| `workflows/n8n/WF10_HEADER_AUTH.credential.example.json` | `420ba165da920801eb0d1d6842b15550ecc0ed9b62c02ad90f12831bfcba265e` | 仅含占位符的凭据导入示例 |
| `scripts/check_n8n_runtime_health_v2.py` | `51224880d6eadb2ff6ff617513c16b7c24d3689a04fb268f369dc05ba891be14` | V2 只读认证与失败分支检查脚本 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_CHECK_RESULT_20261231.json` | `e868b90c8c25df3235c886809296445abe5a33a05a42efb70b66572c75e634d2` | 检查脚本实际运行结果 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_EXECUTIONS_SANITIZED_20261231.json` | `03766f350dd2406f77ec2b0d901eea1e17402aa03a3f01611c15d3b3916ad0a7` | execution 6–9 去敏摘要 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_PUBLISHED_EXPORT_20261231.json` | `96d60171cf49d4f8ff965a7c7c06c3d9eef00f73d579184f9d54593e99402684` | 测试结束时的已发布工作流导出 |
| `docs/review/AIC001_S3_N8N_WF10_AUTH_V2_01_20261231/AIC001_S3_N8N_WF10_AUTH_V2_EVIDENCE_20261231.json` | `77464c62bc7fee9752376d6732094b6d40da8af1f493846c92ed5fe65b369478` | 本轮机器可读证据清单 |

本报告的 SHA256 在最终交付消息中给出，不在正文自含。

**最终状态：`S3_N8N_AUTH_V2_VERIFIED — S3_NOT_ACCEPTED`。S3 继续实现，正式验收权保留给创始人。**
