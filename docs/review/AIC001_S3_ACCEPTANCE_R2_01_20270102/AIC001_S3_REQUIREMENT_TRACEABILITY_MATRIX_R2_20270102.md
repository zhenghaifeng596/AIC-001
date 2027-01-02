# AIC-001｜S3 验收需求追踪矩阵（R2）

- 记录 ID：`AIC001-S3-REQUIREMENT-TRACEABILITY-MATRIX-R2-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 依据：R4 WBS S3/S3-W2 验收标准；创始人 2027-01-02 对 S3 最小真实业务工作流的补充指令；S3 正式验收提交 R2。
- 当前 WBS：S3 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`；S3-W2 `NOT_IMPLEMENTED`；均 `formally_accepted=false`。

## 一、WBS S3 验收标准

| 需求 | 证据/测试 | 结果 | 未决/边界 |
|---|---|---|---|
| S3-1 n8n 可在本地/批准环境实际运行；健康检查、端口与配置 | 既有 WF10 V2.2 运行证据（2026-12-31）：n8n 2.50.22、loopback、healthz 200、端口/配置快照；按创始人要求不重跑 S3-1 | 本地既有证据通过 | 本次 R2 未重新执行旧测试；没有持久化部署 |
| S3-2 至少一条核心工作流实际配置并可触发 | 新增 `WF01-WF04 文案任务自动执行 V1.0 候选`：真实业务请求 → 任务创建/分配 → 文案智能体真实 DeepSeek 调用 → completed/Output/TaskLog；既有 WF10 V2.2 保留为健康/运行监控工作流 | 新增真实业务闭环本地验证通过 | 仍需独立审查确认最低范围是否足够；不包含 AI 总经理拆解/汇总、质量审核、人工审批 |
| S3-3 调用 AIC-001 后端 API、响应与审计 | 既有 WF10 V2.2 健康 API 调用；新流程真实调用 `/api/v1/tasks`、`PATCH /tasks/{id}`、`/specialists/tasks/{id}/run`；任务/日志可回读 | 本地证据通过 | 新流程在隔离测试环境完成；未部署 |
| S3-4 可预期失败注入与失败记录 | 既有 WF10 V2.2 显式 503/404、未捕获 500 证据；新流程失败测试：质量审核角色不能直接执行 → 503、`error_http_code=409`、`failed_step=specialist_run`、任务保持 assigned、无成功事件 | 既有 + 新增失败证据通过 | 失败任务不自动回滚/置 failed；无自动重试 |
| S3-5 查询执行日志与健康状态 | 既有 WF10 V2.2 execution 日志与 SQLite 验证；新流程 2 次 n8n execution、2 条 execution_data、2 个 hidden marker；成功任务含 `specialist.run_started`/`specialist.run_completed`，失败任务没有完成事件 | 本地证据通过 | 原始 execution DB 不进入仓库；仅保存必要输出/摘要和哈希 |
| S3-6 执行阶段测试集、独立审查、创始人验收 | `AIC001_S3_FORMAL_TEST_SET_R2_20270102.md` 已整理并记录本轮新增测试结果；R2 报告/请求已准备 | **未完成阶段门** | ChatGPT 独立审查、创始人最终正式验收仍未完成；S1/S2 gate 待定 |

## 二、创始人补充业务闭环要求

| 要求 | 证据 | 结果 |
|---|---|---|
| 接收业务任务 | Header Auth Webhook 成功 POST 200；无/错 token 403；业务请求样例 | 已验证（隔离环境） |
| 调用实际业务 API 或智能体 | 真实任务/分配 API 调用；`specialist-copywriting` 经 `deepseek-flash` 真实调用，prompt 1019 / completion 744 / total 1763 tokens，cost_usd 0.001199 | 已验证 |
| 完成任务处理 | 任务 `TASK-20270102-0001` 最终状态 `completed`；智能体真实生成 `copywriting_deliverable` | 已验证 |
| 保存或记录任务状态及结果 | 任务状态、result_summary、Output ID 持久化；API 回读一致；TaskLogs 记录创建、状态变化、更新、开始/完成 | 已验证 |
| 返回可验证结果 | Webhook 响应含 task_id/task_number/task_status/result/model_call；回读任务与日志与该响应一致 | 已验证 |
| 提供执行日志和失败处理证据 | n8n SQLite execution_data；API TaskLogs；失败注入返回 503/409；失败任务 not completed；未被标为成功 | 已验证 |
| 不得用健康检查、模拟成功或固定文本替代真实业务处理 | 新流程调用真实 DeepSeek 专业智能体，实际返回结构化文案；模型调用用量/费用可核对；失败分支不调用模型且不返回成功 | 已验证 |
| 权限和安全检查 | 普通 member JWT 供 API 调用；Webhook 403、API 401；n8n 三个 HTTP 节点使用 `httpBearerAuth`；SQLite/证据 token 扫描 0 明文；临时环境清理 | 已验证 |
| 不重复既有通过测试 | S3-1/S3-3/S3-4 既有测试未重复执行；新流程单独测试并标注 | 已遵守 |

## 三、门禁、范围与未实施事项

| 事项 | 当前状态 | 说明 |
|---|---|---|
| S1 映射 | 未确认 | 不将 S4 的 S1 非阻断决定扩大适用于 S3；由创始人单独决定 |
| S2 最终验收 | 未确认 | 与 S1 一并作为独立前置 gate 提交创始人决定；本矩阵不自行豁免 |
| S3/S3-W2 WBS 状态 | S3 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`；S3-W2 `NOT_IMPLEMENTED` | 本轮未修改 WBS；是否/如何更新由创始人决定 |
| S3-W2 剩余工作 | 未实施 | 持久化部署/受支持分发、备份恢复、限流/日志访问管理等 |
| 完整十条工作流 | 未实现 | 本 R2 仅补足一条最小业务闭环；不宣称十全 |
| AI 总经理拆解/汇总、质量审核、人工审批 | 未纳入本最小流程 | WF10 V2.2 仅作健康/监控证据；R2 不扩大其范围 |
| 幂等/自动重试 | 未实现 | 任务创建无幂等键；当前不自动重试写操作，失败后可能需人工处理 |
| 模型调用与预算 | 单次调用实际 $0.001199；隔离任务上限 0.10 USD、隔离每日上限 1.00 CNY | 未新增付费服务；低于项目每日 100 CNY 上限；未扩大生产预算 |

**结论：** 本地候选已补齐一条真实、可验证的业务闭环，S3-1 至 S3-5 的证据链与 S3-6 测试集已整理。**S3 尚未正式验收**；S3-6 独立审查/创始人决定、S1/S2 gate、S3-W2 与部署运维范围仍待处理。
