# AIC-001｜S3 n8n WF10 最小运行健康报告工作流实施与运行证据

- 报告ID：`AIC001-S3-N8N-RUNTIME-HEALTH-01-20261231`
- 日期：2026-12-31（Asia/Shanghai）
- 阶段：S3 自动化工作流中心（WBS S3/S3-W2）的**首个技术增量**
- 编制：Harness
- 结论状态：**`S3_N8N_MINIMAL_RUNTIME_HEALTH_VERIFIED — S3_NOT_ACCEPTED`**
- S3 WBS状态未改变：仍为`PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，`formally_accepted=false`。
- 本报告是本轮技术实施与运行证据，不是S3完整交付、独立审查结论或创始人阶段验收。

## 一、结论摘要

本轮在隔离的本地n8n运行时中完成了一个可实际触发的WF10“运行报告”最小工作流：

1. 固定版本n8n `2.50.22` 在Node `v26.15.1`、npm `11.21.3`下可运行；实际启动并监听本机`127.0.0.1:5678`。
2. 工作流`AIC-001 WF10 Runtime Health Report`已导入并发布，Webhook路径为`GET /webhook/aic001-wf10-health`。
3. Webhook实际触发后，n8n通过HTTP Request调用现有本机API `GET http://127.0.0.1:8000/api/v1/health`，返回API `status=ok`、`database=ok`、`healthy=true`；Webhook HTTP 200。
4. n8n执行记录包含实际节点输出：Webhook → HTTP Request → Code，最终报告节点生成`workflow_code=WF10`、`result=ok`。
5. 失败路径使用临时工作流（目标为故意不存在的API路径）实测：API节点返回404错误，n8n执行状态为`error`，Webhook返回HTTP 500；临时失败工作流已取消发布。
6. 新增只读检查脚本已实际通过；其首次运行因脚本自身字段名映射错误误报一次，修正后通过，相关过程保留在证据中。

因此，本轮**确实完成了“n8n安装/启动、工作流配置/触发、API连接、运行日志与基础错误路径”的技术验证**。但S3要求的正式范围还包括至少一条完整核心工作流、鉴权/限流、持久化运行与备份、完整测试以及独立审查/创始人验收，本轮没有完成这些，不能标为S3通过。

## 二、授权、依赖与安全边界

- 创始人恢复Harness自主开发授权覆盖S3–S7及DOC0；本轮在该授权下推进S3技术实施。
- S2历史最终验收材料已提交，但创始人正式确认尚未给出；本报告不把S2标为已验收，也不改变S1映射、S2、S3的WBS状态。
- 本轮没有生产部署、没有业务数据库schema/数据修改、没有迁移、没有角色/权限/HBA/认证修改、没有服务重启/停止、没有预算支出、没有外部付费调用、没有Git提交/暂存。
- n8n使用自己的临时SQLite存储（`/tmp/aic001-n8n-run/user/.n8n/database.sqlite`），不是AI-Company项目数据库；n8n自身初始化/升级了其内部SQLite结构，不属于项目数据库迁移。
- 工作流只发出对既有本机健康端点的只读GET请求；没有写业务Task、Media、预算或其他项目数据。
- 所有工作流运行时数据位于`/tmp`，没有把n8n数据库、密钥、node_modules写入项目；验证结束后n8n进程已停止。
- 初始执行n8n帮助命令时，未设置隔离用户目录的探针进程在`<local-home>/.n8n/config`自动生成过配置；已确认该目录只含此文件后删除，正式验证全部使用隔离`N8N_USER_FOLDER`。未触碰项目`.env`或用户凭证。

## 三、安装与运行环境

| 项目 | 实际值 |
|---|---|
| n8n版本 | `2.50.22` |
| Node / npm | `v26.15.1` / `11.21.3` |
| 安装位置 | `/tmp/aic001-n8n-runtime`（隔离，未进入项目仓库） |
| 运行数据 | `/tmp/aic001-n8n-run/user`（隔离SQLite与n8n配置） |
| 监听 | `127.0.0.1:5678`；Task Broker为`127.0.0.1:5679`（仅回环） |
| 安装方式 | npm安装固定版本；使用`--ignore-scripts`，随后单独重建sqlite3原生绑定 |
| 可选Kafka原生模块 | **未构建**：其安装脚本尝试从GitHub下载源码，当前网络超时；WF10不使用Kafka，n8n核心/JS Task Runner/SQLite正常运行 |
| n8n发行警告 | npm包提示n8n v3起弃用npm分发、2.x仅保留安全修复；正式S3部署前需改用官方受支持分发并重新核验 |

隔离安装命令（已实际执行）：

```zsh
cd /tmp/aic001-n8n-runtime
npm install --ignore-scripts --no-audit --no-fund --package-lock=false n8n@2.50.22
npm rebuild sqlite3 --build-from-source --no-audit --no-fund
```

n8n启动时提示内部Python task runner未安装；本工作流只使用JavaScript Code节点，JS Task Runner正常注册并执行，不依赖Python runner。运行结束后已停止n8n，端口5678/5679无监听。

## 四、WF10工作流设计

工作流定义文件：[WF10_RUNTIME_HEALTH_REPORT.json](../../../workflows/n8n/WF10_RUNTIME_HEALTH_REPORT.json)（SHA256 `b65f027445f72b006fdf3454a54bb5cd3fb129dc761fc28796e5c5e098d4f1df`）。

| 节点 | 类型 | 行为 |
|---|---|---|
| `Webhook - WF10 trigger` | `n8n-nodes-base.webhook` | `GET /webhook/aic001-wf10-health`，以最后节点结果返回 |
| `HTTP - AIC-001 API health` | `n8n-nodes-base.httpRequest` | GET `http://127.0.0.1:8000/api/v1/health`；5秒超时；失败重试1次（最多2次尝试） |
| `Code - build WF10 report` | `n8n-nodes-base.code`（JS） | 校验API状态，生成`workflow_code=WF10`、`api_status`、`database_status`、`healthy`、`result`等字段 |

- 这是旧项目计划十条工作流中**WF10“运行报告”的最小只读子集**，不是媒体业务、任务接收、审批、定时调度或写入型工作流。
- 工作流模板以`active=false`保存；测试实例导入后由Harness显式发布，测试实例中的workflow ID为`1ZPFo8NWELY8Q8CL`。该ID属于隔离临时实例，不是稳定项目标识；可复用定义见模板和实际导出JSON。
- 当前Webhook无鉴权、无限流，只绑定本机回环；仅用于开发验证，不得直接对外暴露。

## 五、实际运行证据

### 5.1 n8n健康与成功路径

1. `GET http://127.0.0.1:5678/healthz` → HTTP 200，`{"status":"ok"}`。
2. `GET http://127.0.0.1:5678/webhook/aic001-wf10-health` → HTTP 200。
3. 实际Webhook响应：

```json
{
  "workflow_code": "WF10",
  "workflow_variant": "runtime_health_minimal_v1",
  "checked_at": "2026-12-31T07:37:03.528Z",
  "service": "AI-COMPANY",
  "api_version": "0.1.0",
  "environment": "production",
  "api_status": "ok",
  "database_status": "ok",
  "healthy": true,
  "result": "ok"
}
```

4. n8n实际执行记录`executionId=5`（最终检查脚本通过的一次）为：
   - `status=success`、`mode=webhook`；
   - 三节点执行状态依次均为`success`；
   - HTTP节点输出为API实际返回的`status=ok`、`database=ok`；
   - Code节点输出为上述WF10报告；
   - 整个事务性测试没有业务写操作。

### 5.2 失败路径

使用与正式模板相同节点、但临时修改Webhook路径和目标URL的失败测试工作流：

- 目标：`GET http://127.0.0.1:8000/api/v1/aic001-health-deliberate-404`（确定性不存在）。
- 结果：Webhook HTTP 500，`{"message":"Error in workflow"}`。
- n8n `executionId=3`：`status=error`；失败节点`HTTP - AIC-001 API health`；`NodeApiError`、HTTP 404、`Not Found`；未执行后续Code节点，未返回伪造成功。
- 测试后已取消发布该临时工作流；最终已发布集合仅有正式WF10。

### 5.3 可重复检查与取证

新增只读检查脚本`scripts/check_n8n_runtime_health.py`：

- 检查n8n `/healthz`、正式WF10 Webhook响应字段；
- 将WF10报告中的`service`、`api_version`、`environment`与直接读取的API健康字段比对；
- 最终执行退出码0、`passed=true`。
- 首次运行因脚本把WF10字段`api_version`错误按`version`读取而误报（执行记录4）；修正字段映射后重跑（执行记录5）通过。该问题属于新增检查脚本，不是WF10/API失败；没有放宽检查标准。

本轮n8n执行记录共有5次：执行1、2、4、5为正式WF10成功；执行3为临时失败测试。完整节点输出/错误摘要、时间、命令结果和测试脚本输出见证据JSON。

### 5.4 新增文件

1. `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT.json` — n8n工作流定义模板。
2. `workflows/n8n/package.json` — 固定n8n版本与Node要求。
3. `workflows/n8n/README.md` — 安装、隔离运行、导入/发布、验证、安全与回滚说明。
4. `scripts/check_n8n_runtime_health.py` — 只读成功路径检查脚本。
5. `docs/review/AIC001_S3_N8N_RUNTIME_HEALTH_01_20261231/AIC001_S3_N8N_RUNTIME_HEALTH_REPORT_20261231.md` — 本报告。
6. `docs/review/AIC001_S3_N8N_RUNTIME_HEALTH_01_20261231/AIC001_S3_N8N_RUNTIME_HEALTH_EVIDENCE_20261231.json` — 机器证据。
7. `docs/review/AIC001_S3_N8N_RUNTIME_HEALTH_01_20261231/AIC001_S3_N8N_WF10_PUBLISHED_EXPORT_20261231.json` — 测试实例中实际发布的WF10导出。

## 六、S3要求的覆盖程度

| S3/S3-W2验收要求 | 本轮结果 | 判定 |
|---|---|---|
| n8n可在本地/批准环境实际运行 | n8n 2.50.22已实际启动、健康检查通过、执行Webhook | 在本轮最小范围内已实证 |
| 至少一条核心工作流实际配置并可触发 | WF10运行报告的只读最小子集已配置并经Webhook触发；属于十条计划工作流之一，但范围很窄 | **部分覆盖**；不足以单独满足“完整核心工作流”最终验收 |
| API连接 | HTTP节点真实调用本机API健康端点并获得响应 | 已实证（只读健康端点） |
| 错误处理与重试 | HTTP节点配置5s超时/最多2次尝试；故意404得HTTP500、execution=error | 基础失败路径已实证；无错误通知/补偿工作流 |
| 日志 | n8n执行记录、节点输出、失败错误和导出的发布工作流已保留 | 基础日志已实证；无集中日志/保留策略 |
| 健康检查 | n8n `/healthz`与API健康均验证 | 已实证 |
| 测试 | 成功Webhook、重复触发、最终只读检查、故意404失败路径 | 最小验证；非完整测试套件 |
| 独立审查与创始人验收 | 尚未进行 | **未完成** |

**因此，S3仍为`PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`。本增量不改变S1/S2依赖历史状态，也不覆盖第三方的既有V3媒体API/工具网关验收范围。**

## 七、后续S3实施建议

1. 将WF10补全为带输入校验、明确响应码和错误分支正式工作流，或选择一条更完整核心业务流程（需先确定范围与验收标准）。
2. 为Webhook增加鉴权/限流/重放保护；将秘密放入n8n凭据或受保护环境，不进入工作流JSON/仓库。
3. 将n8n运行改为持久化、可备份、受支持的部署方式（官方容器优先，固定版本、健康检查、日志保留、停机/恢复/升级方案），不在测试通过后继续使用临时npm目录。
4. 补全自动化测试、失败恢复、并发/幂等、日志可查询与保留策略；保留实际成功/失败执行证据。
5. 本轮增量先形成技术验收材料，经ChatGPT独立审查与创始人决定后，才可把S3范围扩大或标记阶段通过。

## 八、文件哈希与最终状态

| 文件/对象 | SHA256 |
|---|---|
| `workflows/n8n/WF10_RUNTIME_HEALTH_REPORT.json` | `b65f027445f72b006fdf3454a54bb5cd3fb129dc761fc28796e5c5e098d4f1df` |
| `workflows/n8n/package.json` | `d3b0607f75a563fcd6dc9f6c1abbd5e71af2907de5345fc56f71367f4991bdee` |
| `workflows/n8n/README.md` | `368edbc5b54168458218676ced7d3ec8f91be3087a7822b7f550da6e9052a510` |
| `scripts/check_n8n_runtime_health.py` | `1056c6f9b145636db48e1ab47bc746b772847bc6f6759d2e415e3259cebb619d` |
| `docs/review/AIC001_S3_N8N_RUNTIME_HEALTH_01_20261231/AIC001_S3_N8N_RUNTIME_HEALTH_EVIDENCE_20261231.json` | `1756926948b1ba3166569b649b443ba0761fddb2c9e2f7942fa76a64485ec2af` |
| `docs/review/AIC001_S3_N8N_RUNTIME_HEALTH_01_20261231/AIC001_S3_N8N_WF10_PUBLISHED_EXPORT_20261231.json` | `cdbc71a2c4a2487d496d40045dd1643951d7a21f3b589d9248fb2618acf124e5` |

本报告的SHA256在最终交付消息中给出，不在正文自含。所有哈希由写入后外部命令计算。

**本轮结论：`S3_N8N_MINIMAL_RUNTIME_HEALTH_VERIFIED — S3_NOT_ACCEPTED`。**

**S3仍需继续实现、测试、独立审查和创始人验收；当前不标记S3/S2通过。**
