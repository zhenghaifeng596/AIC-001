# AIC-001｜S3 自动化工作流中心正式阶段测试集（R2）

- 测试集 ID：`AIC001-S3-FORMAL-TEST-SET-R2-20270102`
- 版本：`v1.0-R2`，2027-01-02（Asia/Shanghai）
- 适用阶段：S3 自动化工作流中心；本地/隔离候选范围。
- 状态：**测试集已整理并执行本轮新增测试；待 ChatGPT 独立审查与创始人正式验收决定。**
- 性质：S3-6 正式阶段测试集记录；不是 S3 验收通过记录，不代表 WBS S3/S3-W2 已变更。

## 一、测试范围

本次 S3 验收候选由两部分组成：

1. **WF10 V2.2 Auditable**（既有候选，保留）：健康检查、认证、API 连接、错误处理和执行日志证据；按创始人 2027-01-02 指令，**S3-1、S3-3、S3-4 既有测试不重复执行**，沿用此前证据。
2. **WF01-WF04 内容营销文案任务自动执行 V1.0 候选**（本次补充）：真实业务闭环——接收文案任务、创建任务、分配文案智能体、真实 DeepSeek 智能体执行、保存任务状态/Output/TaskLog、返回结果；真实成功与失败路径。

不在本测试集范围：S3-W2 剩余实施、完整十条工作流、AI 总经理拆解/汇总、质量审核、人工审批、自动发布、持久化部署、备份恢复、限流、外部监控、生产运行。

## 二、执行约定

- 测试仅使用本地隔离环境与临时数据库；不修改既有 8000 API、既有 `/tmp/aic001-n8n-run`、生产数据库或既有临时 encryption.key；
- 本轮真实模型调用受控：测试任务 1 次真实 DeepSeek `deepseek-flash` 调用；失败分支在模型调用前被业务规则拒绝；
- S3-1/S3-3/S3-4 旧证据不重复执行；本轮仅为新流程启动隔离服务并做连通性前置检查，不将其计作旧测试重跑；
- 测试输入为合成业务 brief，不含真实客户数据/密钥；
- 所有测试结束后清理临时服务/凭据/数据库。

## 三、测试用例与结果

| 测试 ID | 对应要求 | 测试/证据 | 结果 |
|---|---|---|---|
| `S3-FTS-R2-01` | S3-1 运行基础 | 既有 WF10 V2.2 运行快照与复核报告（2026-12-31），n8n 2.50.22、loopback、healthz 200；未重跑 | **PASS（沿用既有证据）** |
| `S3-FTS-R2-02` | S3-2 至少一条核心工作流 | WF10 V2.2 保留为健康/监控工作流；新增文案任务真实业务闭环补足核心业务工作流要求 | **PASS（既有证据 + 新增真实业务闭环）** |
| `S3-FTS-R2-03` | S3-3 API 连接/响应 | 既有 WF10 V2.2 HTTP API 健康调用；以及本轮任务/智能体 API 调用的记录 | **PASS（既有证据 + 本轮连接记录）** |
| `S3-FTS-R2-04` | S3-4 失败注入 | 既有 WF10 V2.2 显式 503/404、未捕获 500 证据；本轮业务流程失败分支 | **PASS（既有证据 + 本轮业务失败）** |
| `S3-FTS-R2-05` | S3-5 日志/健康 | 既有 WF10 执行日志/健康检查证据；本轮 n8n 执行日志与 API TaskLog | **PASS（既有 + 本轮）** |
| `S3-FTS-R2-06` | 业务任务接收（创始人补充要求） | 成功 POST：webhook 正确 token 200；无/错 token 403；任务 API 无认证 401 | **PASS（本轮实际执行）** |
| `S3-FTS-R2-07` | 真实业务处理/智能体调用 | `specialist-copywriting` 经真实 DeepSeek `deepseek-flash` 调用成功；输出 `copywriting_deliverable` | **PASS（本轮实际执行；1763 tokens，$0.001199）** |
| `S3-FTS-R2-08` | 完成任务处理并保存状态/结果 | 任务 `TASK-20270102-0001` 最终 completed；Output 持久化并返回；TaskLogs 含 `task.created`、`specialist.run_started`、`specialist.run_completed` | **PASS（本轮实际执行）** |
| `S3-FTS-R2-09` | 返回可验证结果 | 响应返回 task_id/task_number/task_status/result/output；随后 GET 任务与日志核对一致 | **PASS（本轮实际执行）** |
| `S3-FTS-R2-10` | 失败处理 | `specialist-quality-review` 非任务执行角色：webhook 503、failed_step=specialist_run、error_http_code=409；任务保持 assigned，无 `specialist.run_completed`，未伪成功 | **PASS（本轮实际执行）** |
| `S3-FTS-R2-11` | 权限与安全 | Webhook headerAuth 403；n8n API 节点使用 `httpBearerAuth` 凭据；2 条 execution_data 有 hidden marker；SQLite 无 webhook token/member JWT 明文；证据令牌扫描 20 文件 0 泄漏 | **PASS（本轮实际执行）** |
| `S3-FTS-R2-12` | 清理与隔离 | 临时 n8n/API/PostgreSQL/凭据删除；端口 5678/5679/18081/55441 释放；既有 8000 API 与旧 n8n 目录未修改 | **PASS（本轮实际执行）** |
| `S3-FTS-R2-13` | S3-6 正式测试集、独立审查、创始人验收 | 本测试集、R2 报告、矩阵与证据索引已准备；ChatGPT 独立审查、创始人正式验收决定尚未完成 | **PENDING（阶段门）** |
| `S3-FTS-R2-14` | S3-W2 剩余工作 | 持久化部署、备份恢复、限流、受支持分发等未实施 | **NOT IN THIS SCOPE / NOT IMPLEMENTED** |
| `S3-FTS-R2-15` | S1/S2 前置 gate | WBS 的 S1 映射与 S2 最终验收前提未确认；本测试集不自行解除 | **OPEN — 创始人单独决定** |

## 四、关键实测摘要

- 真实业务成功链路：POST webhook → 创建任务 → assigned → specialist run → completed；
- 真模型调用：`deepseek-flash`，prompt 1019 / completion 744 / total 1763 tokens；cost_usd 0.001199；latency 3813 ms；
- 失败分支：webhook 503、error_http_code 409、failed_step specialist_run；未产生 `specialist.run_completed`；
- 权限：API 无 token 401，webhook 无/错 token 403；服务端 API 使用 member JWT；
- 证据索引：[R2 公开证据索引](./AIC001_S3_PUBLIC_EVIDENCE_INDEX_R2_20270102.json)（生成后包含完整文件哈希）。

## 五、判定与限制

- 本轮新增业务闭环保留真实任务、输出、日志、失败和权限证据；没有用健康检查/固定文本替代业务处理；
- 既有 S3-1、S3-3、S3-4 的证据继续有效，未在本轮重复执行；
- 本测试集版本为 R2 待审版本，**不构成独立审查结论或创始人正式验收**；
- 尚未满足的正式阶段门：S3-6 独立审查与创始人验收、S1 映射与 S2 最终验收前置、S3-W2/部署运维范围决策；
- 本测试集不改变 WBS、S0/S1/S2 历史状态、R4 已验收材料或 S3/S3-W2 当前记录。

**当前结论：S3 最小本地候选（WF10 V2.2 + 文案任务真实业务闭环）的新增测试均通过；S3 正式验收仍须独立审查、创始人决定及 S1/S2 等 gate 处理。**
