# AIC-001｜S3 最小真实业务闭环定义：内容营销文案任务自动执行

- 定义 ID：`AIC001-S3-BUSINESS-FLOW-DEFINITION-20270102`
- 版本：`v1.0-candidate`（2027-01-02）
- 状态：**S3_BUSINESS_FLOW_DEFINED_AND_LOCALLY_VERIFIED — S3_NOT_ACCEPTED**
- 性质：S3 正式验收提交 R2 的最小真实业务闭环定义；不自行宣称 S3 通过。
- 依据：创始人 2027-01-02 指令——S3 正式验收前必须补充一条最小真实业务工作流；WF10 V2.2 保留作为健康检查、运行监控、API 连接和错误处理证据；不得用健康检查、模拟成功或固定文本替代真实业务处理。

## 一、业务目标

为 AIC-001 建立一个可实际执行的文案任务闭环：业务方提交官网公司简介文案需求，系统创建真实任务、分配给专业文案智能体、调用真实大模型完成处理、持久化任务状态与交付物，并向调用方返回可验证结果。产出为待审阅草稿，不代表已批准或已发布。

## 二、参与者与系统组件

| 组件 | 角色 |
|---|---|
| 业务调用方 | 通过认证 Webhook 提交文案任务 |
| n8n 工作流 | 接收请求、编排 API 调用、成功/失败响应、保留执行日志 |
| AIC-001 任务 API | 创建任务、分配任务、持久化状态与 TaskLog |
| AIC-001 专业智能体 API | 调用 `specialist-copywriting`（文案创作智能体）执行真实模型调用 |
| 测试 API 身份 | 隔离测试中使用普通 `member` JWT；不是 founder 权限 |
| 真实模型服务 | 现有 DeepSeek 配置，模型 `deepseek-flash` |
| AIC-001 Output / TaskLog | 保存本次文案交付物与执行/状态日志 |

## 三、输入契约

入口：`POST /webhook/aic001-wf01-wf04-copywriting-v1`，Header `X-AIC001-WF04-Token`。

| 字段 | 必填 | 说明 |
|---|---|---|
| `title` | 是 | 业务任务标题，最终由任务 API 校验 |
| `description` | 否 | 业务任务说明 |
| `priority` | 否 | 1–5，缺省 3 |
| `department_id` | 是（本版本） | 任务所属部门 UUID；用户/调度方提供 |
| `assigned_agent_id` | 是（本版本） | 负责智能体 UUID |
| `specialist_slug` | 否 | 缺省 `specialist-copywriting` |
| `input_data` | 是（业务内容） | 业务 brief，例如受众、渠道、目标、语气、字数、必须包含/禁止宣称事项 |

`department_id`、`assigned_agent_id`、`specialist_slug` 是本最小版本的显式调度元数据；当前版本不包含 AI 总经理自动路由。实际请求示例见 [成功请求样例](./AIC001_S3_BF_REQUEST_SUCCESS_20270102.json) 与 [失败请求样例](./AIC001_S3_BF_REQUEST_FAILURE_20270102.json)。

## 四、处理步骤

1. **接收并规范化**：Webhook 完成 Header Auth 校验，Code 节点构造创建任务负载；
2. **创建任务**：以 `member` Bearer 凭证调用 `POST /api/v1/tasks`，任务初始状态为 `pending`，写入真实任务表；
3. **分配任务**：`PATCH /api/v1/tasks/{task_id}` 设置 `assigned_agent_id`、`status=assigned`、单任务预算上限 `cost_limit_usd=0.10`（USD）；
4. **调用真实业务 API/智能体**：`POST /api/v1/specialists/tasks/{task_id}/run`，`specialist_slug=specialist-copywriting`；后端调用真实 DeepSeek 模型，按 `CopywritingResult` 严格结构校验输出；
5. **持久化结果**：后端将输出写入 `Output`，设置任务 `status=completed`、`result_summary` 与 `output_data.specialist_output`，写入 `specialist.run_started`、`specialist.run_completed` 等 TaskLog；
6. **返回结果**：工作流返回任务 ID/编号/状态、文案产出、模型调用信息；API 另一端可读回任务状态和日志，形成真实业务闭环；
7. **失败处理**：服务/API 错误经 n8n 失败分支返回 HTTP 503 与 `failed_step`、`error_http_code`、已创建任务的 `task_id`（如可用）；不返回成功、不将任务伪标为 completed。

## 五、状态与可验证结果

- 成功路径：`pending → assigned → running → completed`；返回 `task_status=completed`、`output_type=copywriting_deliverable`、`output_id`、`result`、`model_call`；
- 失败路径：若智能体执行被业务规则拒绝，任务保持真实状态（本次失败测试为 `assigned`），返回 503 和真实 `error_http_code=409`；TaskLogs 中没有 `specialist.run_completed`；
- n8n execution 记录与 API TaskLog 同时保留，用于追踪触发、状态变化、模型调用、Token 用量和费用；
- 文案结果为真实模型生成的待审阅草稿，保留 `claims_to_verify` 与 `compliance_notes`，不得当作已批准文案或已发布内容。

## 六、权限与安全设计

- Webhook 使用 Header Auth；无 token / 错误 token 返回 403；
- AIC-001 API 调用使用 n8n `httpBearerAuth` 凭据存储；测试身份为普通 `member`，不使用 founder token；
- API 无认证请求返回 401；权限未因本流程修改；
- Webhook 节点使用 typeVersion 2.3，认证头在执行日志中为 `**hidden**`；
- 本次测试未在 n8n SQLite 文本列发现 webhook token、member JWT 明文；证据输出令牌扫描 0 命中；
- 不修改数据库结构/权限/认证/HBA，不生产部署，不读取、删除或轮换既有临时 n8n encryption.key；测试使用新隔离 n8n 目录并在结束后清理；
- 真实模型调用只在隔离测试环境、受控预算上限内发生，实际费用记入测试报告；无新增付费服务。

## 七、已知限制（本最小版本）

1. 需要调用方提供部门/智能体路由信息；未接入 AI 总经理自动规划/路由；
2. 仅执行文案专业智能体，不包含 AI 总经理汇总、质量审核、人工审批或发布；
3. 没有自动重试或幂等键；调用方重复提交可能产生重复任务，生产前需补充幂等/重试策略；
4. 失败后部分任务可能保留 assigned 状态，不自动回滚；失败响应包含 task_id，便于人工处理；
5. member JWT 有有效期；生产自动化应使用经专项批准的受控服务凭据方案；
6. API URL 固定为隔离测试端口，不代表生产部署配置；S3-W2、持久化部署、备份/恢复、限流等仍未实现；
7. S1 映射、S2 最终验收等 WBS gate 仍是独立待创始人决定事项，本流程不改变其状态。

## 八、证据入口

- [业务闭环隔离测试报告](./AIC001_S3_BUSINESS_FLOW_TEST_REPORT_20270102.md)
- [成功请求样例](./AIC001_S3_BF_REQUEST_SUCCESS_20270102.json)
- [失败请求样例](./AIC001_S3_BF_REQUEST_FAILURE_20270102.json)
- [HTTP 合同检查](./AIC001_S3_BF_HTTP_CHECK_20270102.json)
- [n8n 执行日志/令牌检查](./AIC001_S3_BF_LOGGING_CHECK_20270102.json)
- [R2 验收提交报告](./AIC001_S3_FORMAL_ACCEPTANCE_SUBMISSION_REPORT_R2_20270102.md)

**结论：本流程是一条可实际触发、真实调用智能体、真实写入任务/输出并返回结果的最小业务闭环；S3 是否正式验收仍待独立审查与创始人决定。**
