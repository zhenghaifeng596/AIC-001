# AIC-001｜S3 最小真实业务闭环隔离测试报告

- 报告 ID：`AIC001-S3-BUSINESS-FLOW-TEST-REPORT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**S3_COPYWRITING_BUSINESS_FLOW_VERIFIED — S3_NOT_ACCEPTED**
- 性质：本地隔离环境真实业务闭环测试；不是 S3 阶段正式验收。

## 一、测试对象

- 工作流：`AIC-001 WF01-WF04 Copywriting Task Flow (Authenticated V1.0 Candidate)`；
- 模板：[WF01_WF04_COPYWRITING_TASK_FLOW_V1_CANDIDATE.json](../../../workflows/n8n/WF01_WF04_COPYWRITING_TASK_FLOW_V1_CANDIDATE.json)；
- 业务流程定义：[内容营销文案任务自动执行](./AIC001_S3_BUSINESS_FLOW_DEFINITION_20270102.md)；
- 测试入口：`POST /webhook/aic001-wf01-wf04-copywriting-v1`，Header Auth；
- 测试服务：临时 API `127.0.0.1:18081`、临时 PostgreSQL、全新隔离 n8n user folder；未使用现有 8000 服务或既有 `/tmp/aic001-n8n-run` 状态。

## 二、测试环境与成本控制

- n8n 2.50.22；Node v26.15.1；npm 11.21.3；Python 3.13.18；
- 临时数据库：隔离 PostgreSQL 容器，Alembic head；
- 测试身份：普通 `member` JWT（非 founder）；由隔离测试 founder 创建该 member；
- 真实模型：`deepseek-flash`，使用既有 DeepSeek 配置；
- 预算保护：单任务上限 0.10 USD；隔离测试每日上限 1.00 CNY；低于项目每日 100 CNY 政策上限；未新增付费服务；
- **实际模型用量**：1 次专业智能体调用，prompt 1019 + completion 744 = 1763 tokens，`cost_usd=0.001199`，latency 3813 ms。

## 三、成功路径

调用方提交真实文案业务请求（标题“AIC-001 官网首页公司简介文案”，业务 brief 见成功请求样例）。执行结果：

| 检查 | 实际结果 |
|---|---|
| Webhook 无 token | HTTP 403 |
| Webhook 错误 token | HTTP 403 |
| Webhook 正确 token | HTTP 200 |
| 任务 API 无认证读取 | HTTP 401 |
| 任务创建 | 成功，任务编号 `TASK-20270102-0001`（隔离测试库） |
| 任务分配 | `assigned_agent_id` 指向 `specialist-copywriting`，状态 assigned |
| 真实智能体执行 | `specialist_slug=specialist-copywriting`，真实模型调用成功 |
| 最终任务状态 | **completed** |
| 交付物类型 | `copywriting_deliverable`，Output 已保存并返回 |
| 返回结果 | 含 task_id、task_number、task_status、result_summary、完整 result、model_call |
| 任务日志事件 | `task.created`、`task.status_changed`、`task.updated`、`specialist.run_started`、`specialist.run_completed` |

实际文案产出摘要（隔离测试，待审阅草稿）：标题为“AIC-001：让 AI 智能体协作、企业知识库与任务流程自动化协同运转”，类型为官网首页公司简介；输出包含 headline/body/variants/call_to_action，并列出需核实的 claims_to_verify 与 compliance_notes。完整内容见 [HTTP 合同检查](./AIC001_S3_BF_HTTP_CHECK_20270102.json)。

## 四、失败分支

失败请求将智能体角色改为 `specialist-quality-review`（非任务执行角色），保留真实创建/分配过程：

| 检查 | 实际结果 |
|---|---|
| 失败请求 HTTP | **503** |
| failed_step | `specialist_run` |
| error_http_code | **409** |
| 返回 task_id | 有（已创建的隔离任务） |
| 失败任务状态 | **assigned**（未 completed） |
| 失败任务日志 | 有 `task.created`/`task.status_changed`/`task.updated`，**没有** `specialist.run_completed` |
| 失败是否消耗模型调用 | 否，API 在执行前因非任务执行角色拒绝 |
| 成功响应是否被伪造 | 否 |

失败路径说明：工作流没有把失败任务标为 completed；但当前最小版本也不执行自动状态回滚或自动重试，任务保持 assigned，调用方可据 task_id 追踪处理。这是 R2 范围限制之一，不作为成功业务结果。

## 五、权限、日志与令牌安全检查

- Webhook Header Auth：无/错 token 均 403；
- 任务 API 无认证：401；
- n8n 凭据：Webhook 使用 `httpHeaderAuth`，三个 API HTTP 节点均使用 `genericCredentialType httpBearerAuth`，无明文 header 参数；
- n8n SQLite：2 条 execution、2 条 execution_data，Webhook 2.3 `**hidden**` 标记出现 2 次；
- SQLite 全文本列扫描：webhook token 位置 `[]`，member JWT 位置 `[]`；
- 证据输出 20 个文件扫描：credential leaks `[]`，passed=true；
- 未验证/未修改 S3-1、S3-3、S3-4 的旧证据；本次只为新流程执行健康与连通性前置检查；
- 无数据库结构/权限/认证/HBA 修改，无生产部署，无既有 n8n encryption.key 读取/删除/轮换。

## 六、清理与临时资源

- 测试后停止临时 n8n 与临时 API，删除临时 PostgreSQL 容器；
- 新创建的临时 n8n user folder、加密密钥、token/credential 导入文件已删除；
- 端口 5678、5679、18081、55441 全部释放；
- 既有 `/tmp/aic001-n8n-run`、`/tmp/aic001-n8n-runtime` 与既有 8000 API 进程保留未被本次测试修改；
- 清理核验见 [AIC001_S3_BF_CLEANUP_VERIFICATION_20270102.json](./AIC001_S3_BF_CLEANUP_VERIFICATION_20270102.json)。

## 七、边界

本测试证明的是**一条最小真实业务闭环**：真实请求、真实任务创建、真实分配、真实模型智能体执行、真实任务完成、真实 Output/TaskLog 持久化、真实失败处理与权限/令牌检查。它不代表：

- 完整十条核心工作流或 AI 总经理规划/汇总/质量审核/人工审批已覆盖；
- n8n 持久化部署、备份恢复、限流、受支持分发已完成；
- S3-W2 已实施；
- S1 映射或 S2 最终验收 gate 已解决；
- S3 已正式验收通过。

S3 正式验收仍须 ChatGPT 独立审查与创始人最终决定；S1 映射、S2 最终验收前置单独提交创始人决定。

## 八、证据入口

- [HTTP 合同检查结果](./AIC001_S3_BF_HTTP_CHECK_20270102.json)
- [n8n 执行日志/令牌检查](./AIC001_S3_BF_LOGGING_CHECK_20270102.json)
- [证据输出令牌扫描](./AIC001_S3_BF_TOKEN_LEAK_SCAN_20270102.json)
- [测试账号与路由摘要](./AIC001_S3_BF_TASK_SETUP_20270102.json)
- [运行时版本与预算上限快照](./AIC001_S3_BF_RUNTIME_SNAPSHOT_20270102.json)
- [隔离实例发布的导出工作流](./AIC001_S3_BF_PUBLISHED_WORKFLOWS_20270102.json)
- [成功请求样例](./AIC001_S3_BF_REQUEST_SUCCESS_20270102.json)
- [失败请求样例](./AIC001_S3_BF_REQUEST_FAILURE_20270102.json)
- [清理核验](./AIC001_S3_BF_CLEANUP_VERIFICATION_20270102.json)

**结论：真实业务闭环已在本地隔离环境验证；S3 仍未正式验收。**
