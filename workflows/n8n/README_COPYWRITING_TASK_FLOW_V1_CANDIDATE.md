# AIC-001 S3｜WF01-WF04 文案任务自动执行（最小真实业务闭环，V1.0 候选）

- 状态：**`S3_COPYWRITING_BUSINESS_FLOW_VERIFIED — S3_NOT_ACCEPTED`**。
- 本工作流是 S3 验收提交 R2 的最小真实业务闭环，不改变 S3/S3-W2 WBS 状态。
- 既有 WF10 V2.2 保留，继续作为健康检查、运行监控、API 连接与错误处理证据；本流程不重复执行 S3-1/S3-3/S3-4 既有测试。

## 1. 业务流程

业务请求（文案任务）→ 创建 AIC-001 任务 → 分配给文案智能体 → 调用真实专业智能体（DeepSeek）→ 持久化任务状态、Output、TaskLog → 返回任务与产出。失败时返回结构化错误，不把任务伪装为完成。

- 工作流名称：`AIC-001 WF01-WF04 Copywriting Task Flow (Authenticated V1.0 Candidate)`
- 文件：`WF01_WF04_COPYWRITING_TASK_FLOW_V1_CANDIDATE.json`
- 入口：`POST /webhook/aic001-wf01-wf04-copywriting-v1`
- 认证：Webhook Header Auth，header `X-AIC001-WF04-Token`；API 使用 n8n `httpBearerAuth` 凭证（隔离测试中为普通 member JWT）。

## 2. 输入

```json
{
  "title": "业务任务标题",
  "description": "业务任务说明",
  "priority": 3,
  "department_id": "<部门 UUID>",
  "assigned_agent_id": "<专业智能体 UUID>",
  "specialist_slug": "specialist-copywriting",
  "input_data": {"audience": "目标受众", "objective": "业务目标"}
}
```

`department_id`、`assigned_agent_id`、`specialist_slug` 是当前最小流程的调度元数据，调用方需提供；本版本不包含 AI 总经理自动路由。生产部署时需由受控配置提供这些值。

## 3. 节点与状态

1. Webhook（typeVersion 2.3，headerAuth）接收 POST 请求；
2. Code 生成创建任务 payload；
3. `POST /api/v1/tasks` 创建任务（pending）；
4. Code 生成分配 payload（`status=assigned`、`cost_limit_usd=0.10`）；
5. `PATCH /api/v1/tasks/{id}` 分配给智能体；
6. Code 生成专业智能体执行 payload；
7. `POST /api/v1/specialists/tasks/{id}/run` 调用真实文案智能体；API 将任务置为 completed、保存 Output 与 TaskLog；
8. 成功 Code/Respond 返回任务、产出、模型调用信息；三个 HTTP 节点均配置失败分支，返回 503 和 `failed_step`/`error_http_code`/已创建任务的 `task_id`，不伪造完成。

成功状态链：`pending → assigned → running → completed`。

## 4. 隔离测试凭据与结果（2027-01-02）

- n8n 2.50.22、Node v26.15.1、npm 11.21.3、Python 3.13.18；
- 临时 API `127.0.0.1:18081`、临时隔离 PostgreSQL、全新隔离 n8n user folder；
- 测试 actor 为普通 member，不是 founder；API 凭证只存在 n8n credential store 中；
- 成功请求实际调用 `deepseek-flash`：prompt 1019 + completion 744 = 1763 tokens，`cost_usd=0.001199`，latency 3813 ms；
- 任务 `TASK-20270102-0001` 状态 completed，文案产出以 `copywriting_deliverable` 保存；
- 失败注入使用 `specialist-quality-review`（非任务执行角色）：HTTP 503、`failed_step=specialist_run`、`error_http_code=409`；失败任务保持 assigned，未被标为 completed；
- 未认证任务 API 返回 401；Webhook 无/错 token 返回 403；2 次 n8n 执行均保留 execution_data，Webhook 2.3 `**hidden**` 标记存在；SQLite 文本列无 webhook token 或 member JWT 明文；
- 临时 n8n/API/数据库/密钥在测试后删除，既有 `/tmp/aic001-n8n-run` 与既有 8000 API 未修改。

受控真实模型测试设置：任务上限 0.10 USD、隔离测试每日上限 1.00 CNY，低于既有每日 100 CNY 政策上限；未新增付费服务。

## 5. 限制

- 无自动重试/幂等键；调用方重复提交可能导致重复任务，生产前需补足幂等控制；
- member JWT 有有效期；生产自动化需要经专项批准的受控服务凭据方案；
- 失败后部分任务可能保留 assigned 状态（未自动回滚），但不会被标记完成；
- 本流程不包含 AI 总经理拆解/汇总、质量审核、人工审批、发布或媒体生成；
- API URL 固定为隔离测试端口 `127.0.0.1:18081`，不是生产部署；
- 本流程不替代 S3-6 独立审查/创始人验收；S1 映射与 S2 最终验收 gate 仍未决定，详见 R2 验收材料。
