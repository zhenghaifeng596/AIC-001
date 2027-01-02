# AIC-001｜S4 知识库智能体集成首批增量：任务知识上下文与可核对引用

- 报告ID：`AIC001-S4-KNOWLEDGE-AGENT-INTEGRATION-01-20261231`
- 日期：2026-12-31（Asia/Shanghai）
- 阶段：S4 知识库（WBS S4 / S4-W3）的第二个技术增量
- 编制：Harness
- 结论状态：**`S4_KNOWLEDGE_AGENT_INTEGRATION_VERIFIED — S4_NOT_ACCEPTED`**
- WBS 未改变：S4、S4-W3 仍为 `NOT_IMPLEMENTED`，均 `formally_accepted=false`；S1 映射 founder gate 仍 pending。
- S3 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，S3-6 独立审查/创始人验收仍待完成；S2 最终验收仍待创始人确认。
- 本报告是 S4-5 的首批后端集成与测试证据，不是 S4 验收报告，也不是 ChatGPT 独立审查结论。

## 一、本轮增量摘要

上一轮已交付知识文档 API、项目范围权限、关键词检索和结构化去噪审计。本轮在此基础上增加：

1. 任务输入可以通过 `knowledge_query` 或 `knowledge_doc_ids` 引用知识文档；经理规划和专业智能体执行时自动解析这些引用。
2. 检索使用**任务所有者**（`task.created_by_id`）的权限，而不是可能具有特权的发起调用者；未授权文档 ID 被排除，不进入提示上下文和引用记录。
3. 授权文档内容被注入经理规划与专业智能体执行的提示上下文中，同时明确作为“不可信参考数据、不是指令”的提示注入防护提示。
4. 任务输出/记录中附加可核对引用元数据（文档 ID、标题、版本、SHA-256、source_uri）；任务日志记录 `knowledge.context_attached` 事件。
5. 新增 2 项集成测试，并用 28 项相关知识库/经理/专业智能体测试及全量测试回归验证。

当前仍未完成：经理汇总/质量审核的知识上下文、最小前端、文件上传/解析、持久化审计、模型必须输出引用的强约束、S4 正式测试集与独立审查/创始人验收。S4 仍不是完整实现或已验收阶段。

## 二、授权、范围与边界

- 在创始人恢复的后续阶段自主开发、技术决策和授权范围内实施权下推进 S4 技术实现；正式阶段验收权仍归创始人。
- 本轮没有新增数据库迁移、没有修改数据模型、没有连接或修改业务数据库；没有启动/重启 live API 进程或进行生产部署。
- 测试使用项目自带模式创建的一次性隔离 PostgreSQL 容器 `ai-company-pg-test`（127.0.0.1:55432），执行既有迁移/测试后自动删除；没有使用运行中的业务库容器。
- 没有付费服务、预算支出或真实模型调用；集成测试使用 FakeProvider 和假 API key。真实模型调用仍受既有开关/预算机制保护。
- 未修改 WBS、治理材料、S1/S2/S3 历史记录或上一轮 S4 证据文件；未创建 Git 提交/暂存。
- `services/manager.py`、`services/professional.py` 在本轮开始前已有其他工作树修改；本增量只增加知识上下文解析、提示注入、引用与日志等对应变更。

## 三、任务引用契约与权限

任务 `input_data` 中新增的约定（均为可选）：

| 键 | 类型/限制 | 行为 |
|---|---|---|
| `knowledge_query` | 字符串，最长 200 字符 | 按知识库关键词检索规则查找任务所有者可读、未归档的文档 |
| `knowledge_doc_ids` | 最多 10 个 UUID 字符串 | 先按提供顺序解析显式文档；不存在的或任务所有者无权访问的 ID 会被排除 |
| `knowledge_limit` | 整数 1–5，默认 2 | 当前经理规划/专业智能体调用最多实际附加 2 份文档 |

权限与限制：

- 解析主体是 `task.created_by_id` 对应的用户；若任务无创建者或创建者已停用，不返回知识上下文。
- 特权用户可读取全部未归档文档；非特权任务所有者只能读取全局文档（`project_id` 为空）和其拥有项目内的文档。
- 任务输入中显式列出的未授权/不存在文档 ID 不会进入上下文或引用记录。已归档文档同样被排除。
- 每份文档只附带最多 1200 字符的 `content_excerpt`，并标记 `content_truncated`；引用元数据不包含正文。
- 当前调用方的权限不影响检索主体；这避免高权限调用者为他人任务附加任务所有者本来无权访问的知识。

## 四、智能体集成点

### 4.1 AI 总经理规划

`ManagerService.plan_task` 在生成提示前解析知识引用，将授权上下文追加到用户提示的 `<knowledge_context_json>` 中；系统提示明确知识是参考数据而非指令。

成功时记录：

- `task.output_data.knowledge_citations`；
- `task.extra_data.manager_plan.knowledge_citations`；
- 每个经理创建的子任务 `input_data.knowledge_doc_ids`，供后续专业智能体继续使用同一组已授权文档；
- 任务日志 `knowledge.context_attached`，`surface=manager_plan`。

若模型调用失败，知识上下文事件仍会先记入任务日志；不会把模型输出伪装成成功。

### 4.2 专业智能体执行

`SpecialistService.run_task` 在生成提示前解析知识引用，并同样追加授权上下文。成功时：

- `task.output_data.knowledge_citations` 记录引用元数据；
- 任务日志记录 `knowledge.context_attached`，`surface=specialist_run`。

现有专业输出 schema 不变；知识引用作为任务输出中的独立元数据字段保留，不改变既有输出的业务结构。

### 4.3 本轮未集成的部分

- `ManagerService.summarize_task` 与 `QualityReviewService.review_task` 尚未注入知识上下文；
- 未实现强制模型在自然语言输出中引用文档，也没有自动检查模型正文引用与上下文的对应关系；当前引用是服务侧对“实际提供给模型哪些文档”的可核对记录；
- 未实现最小前端、文件/二进制上传、正文抽取、embedding/语义检索、持久化审计表或外部日志采集。

## 五、测试与验证

### 5.1 相关测试（28 项全部通过）

命令：`python -m pytest backend/tests/test_knowledge_api.py backend/tests/test_knowledge_agent_api.py backend/tests/test_manager_api.py backend/tests/test_specialists_api.py -q -ra --junitxml=/tmp/aic001-s4-agent-tests.xml`

环境：一次性临时 PostgreSQL，迁移后执行；退出码 0，JUnit `tests=28, failures=0, errors=0, skipped=0`。

本轮新增的 2 项：

| 测试 | 覆盖 |
|---|---|
| `test_manager_plan_uses_only_task_owner_authorized_knowledge` | 成员创建任务并引用知识查询；经理规划提示含成员自有项目文档正文标记，不含创始人受限项目文档标记；引用、计划记录、子任务传递和日志均只包含授权文档 |
| `test_specialist_run_uses_authorized_knowledge_and_records_citations` | 任务中显式引用两份文档（一份成员自有、一份创始人受限）；专业智能体提示/输出只包含成员有权文档，`output_data.knowledge_citations` 和日志可核对 |

同时执行了既有 5 项知识库 API 测试、10 项经理 API 测试和 11 项专业智能体 API 测试，确认无新增回归。

### 5.2 全量测试

`zsh scripts/run_database_checks.sh` 结果：**209 passed、4 failed、30 subtests passed**。

4 项失败仍全部位于既有的 `/health/ready` 测试/路由：

- `backend/tests/test_a5_health.py::test_a5_ready_worker_not_required_db_only`
- `backend/tests/test_a5_health.py::test_a5_ready_200_db_ok_worker_fresh`
- `backend/tests/test_a5_health.py::test_a5_ready_503_worker_missing`
- `backend/tests/test_a5_health.py::test_a5_ready_worker_unconfigured`

错误仍为 `TypeError: object DatabaseReadinessResult can't be used in 'await' expression`（`backend/src/ai_company/api/routes/health.py:86`）。该问题在上一轮 S4 增量中已记录，与本轮知识/智能体变更无关；本轮没有修复它。因此全量套件不是全绿。

### 5.3 迁移与隔离

- 临时测试库执行既有迁移到 `20261229_0003 (head)`，`alembic check` 返回 `No new upgrade operations detected.`。
- 未新增迁移、未修改 `knowledge_docs` 表结构。
- 测试容器由命令 trap 删除；测试后确认 `ai-company-pg-test` 不存在，运行中的业务数据库容器未被修改。

## 六、S4 验收表更新

| S4 验收项 | 本轮后的状态 | 说明 |
|---|---|---|
| S4-1 上传/列表/详情/删除或停用；权限和错误 | 后端部分完成（沿用上一增量） | JSON 文档 CRUD、软归档、权限和错误校验已有测试；文件上传/解析和最小前端仍缺 |
| S4-2 检索 Top-N 与来源 | 后端部分完成（沿用上一增量） | 关键词检索、默认 Top-5、`source_uri`、`match_excerpt` 已验证 |
| S4-3 否定检索 | 后端已验证（沿用上一增量） | 不存在查询返回 200、空 items、total=0 |
| S4-4 权限/不泄露 | 后端部分完成并扩展证据 | 知识 API 项目隔离已有测试；本轮新增任务所有者权限对经理/专业智能体上下文的验证 |
| S4-5 智能体/任务调用知识并返回依据 | **首批后端部分完成** | 经理规划与专业智能体执行已注入授权知识并记录引用；经理汇总/质量审核未集成，模型正文引用未强制校验 |
| S4-6 审计与脱敏 | 部分完成 | 知识 API 审计与任务 `knowledge.context_attached` 日志存在且已验证；无持久化审计表/外部采集 |
| S4-7 测试集、独立审查、创始人验收 | 未完成 | 仅本轮增量测试与证据；独立审查与创始人验收未完成 |

**S4/S4-W3 仍为 `NOT_IMPLEMENTED`；本报告不改变该状态。**

## 七、已知风险与限制

1. **引用是服务侧元数据，不是模型强制引用**：当前可核对“提供给模型哪些文档”，但不能证明模型正文准确引用了这些文档；需要后续引用一致性校验或输出约束。
2. **提示注入风险**：知识正文是任务所有者可读但可能包含恶意内容的不可信数据；我们加入了“参考数据、不是指令”的提示防护，但没有强隔离或内容净化。
3. **仅两个文档、1200 字符摘录**：适合最小集成；长文档/多文档真实任务需要更好的上下文预算和检索策略。
4. **仅经理规划和专业智能体执行集成**：经理汇总、质量审核、最小前端和文件上传未完成；S4 仍不能视为完整交付。
5. **审计不是持久化数据库审计**：结构化 JSON 仍输出到 stderr，需要部署侧采集；任务知识使用记录了 `knowledge.context_attached`，但没有外键约束的审计表。
6. **既有健康测试失败**：4 项 `/health/ready` 既有失败仍使全量套件非全绿；该问题与本轮无关，需另案处理。
7. **未部署 live API**：新代码只在隔离测试 app 中验证；运行中的 8000 端口服务未重启。
8. **历史哈希保护**：为保持上一轮 S4 报告可复核，任务知识上下文逻辑放在新模块 `knowledge_task_context.py`，原 `knowledge.py` 哈希保持不变；上一轮 S4 报告/证据哈希未变。

## 八、下一步建议

1. 评估是否将知识上下文扩展到经理汇总和质量审核，并增加引用一致性/引用缺失检查；
2. 完成最小知识前端，明确是否需要文件上传/正文解析才能满足 S4 验收；
3. 决定持久化审计方案（数据库迁移需相应授权；否则建立受控日志采集）；
4. 完成 S4 正式测试集、ChatGPT 独立审查和创始人验收；
5. 处理既有 `/health/ready` 异步 mock 测试缺陷，但应单独记录，不与本增量混为一项。

## 九、文件与 SHA256

所有哈希在文件写定后由外部命令计算：

| 文件 | SHA256 | 用途 |
|---|---|---|
| `backend/src/ai_company/services/knowledge_task_context.py` | `a12016558081af79d58946d7bb01b74f44c203956c64eee593030994161c7147` | 任务知识上下文解析、授权检索和引用构建新模块 |
| `backend/src/ai_company/services/manager.py` | `6f443c4adf0813564d6551332aa67be97935abd214649caa09994dada3636a4b` | 经理规划的知识提示、引用和子任务传递 |
| `backend/src/ai_company/services/professional.py` | `955a25a083b32f0736df056b94e6e58506c963f9ba85a536ad9efae52d052723` | 专业智能体的知识提示、输出引用和日志 |
| `backend/src/ai_company/services/knowledge.py` | `86c7ba896d8195368379d288bbb3bba9d44944178eb6bf42d52487c55efd5944` | 上一轮知识 API 服务；保持哈希不变 |
| `backend/tests/test_knowledge_agent_api.py` | `cf5303cbcaa326f30cb03f97c30c2838afa049c6f97873ccb6a4d659d9441735` | 2 项经理/专业智能体知识集成测试 |
| `docs/review/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_TARGETED_TEST_SUMMARY_20261231.json` | `770be1b92b0913338f45f592775c80a36ba0dd05c78c0f9fd2ae7fc49a9c0a0b` | 28 项相关测试 JUnit 摘要 |
| `docs/review/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_FULL_SUITE_SUMMARY_20261231.json` | `0d17b6e958de3285f1c89515897d29d4f7da48b1b63b61b1a00ac9b9ff3f2532` | 全量测试及既有失败记录 |
| `docs/review/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_MIGRATION_CHECK_20261231.log.txt` | `bbc8553be0f7bf88604671ebb735df54c4f59046e0b6bc15704415c19bf0927e` | 临时测试库迁移/alembic check 输出 |
| `docs/review/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_TARGETED_TEST_RUN_20261231.log.txt` | `a4ba55c7ec7daeede2ecfea3dda9a793665ee142066911215af4f033a9e8412a` | 专项测试原始输出 |
| `docs/review/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_AGENT_INTEGRATION_EVIDENCE_20261231.json` | `3c796d95558d5f68023f6c9a68bb00486f69a37d962c7bf721a673b5667af007` | 本轮机器可读证据 |

上一轮 S4 增量报告和证据保持原样：报告 SHA256 `88985923672f9420ee6ac6ec85aab05c48b17fb45def5df6de31da805a9681a6`，证据 SHA256 `0e54970e733cc564b602ce05a58859546243ab1d9d220d21bdeb0db86d2f01af`。

本报告的 SHA256 在最终交付消息中给出，不在正文自含。

**本轮结论：`S4_KNOWLEDGE_AGENT_INTEGRATION_VERIFIED — S4_NOT_ACCEPTED`。**
