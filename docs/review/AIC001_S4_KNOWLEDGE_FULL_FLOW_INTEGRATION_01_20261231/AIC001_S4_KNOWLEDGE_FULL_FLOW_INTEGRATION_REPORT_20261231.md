# AIC-001｜S4 知识库全链路集成增量：四阶段授权上下文与引用记录

- 报告ID：`AIC001-S4-KNOWLEDGE-FULL-FLOW-INTEGRATION-01-20261231`
- 日期：2026-12-31（Asia/Shanghai）
- 阶段：S4 知识库（WBS S4 / S4-W3）的第三个技术增量
- 编制：Harness
- 结论状态：**`S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_VERIFIED — S4_NOT_ACCEPTED`**
- WBS 未改变：S4、S4-W3 仍为 `NOT_IMPLEMENTED`，均 `formally_accepted=false`；S1 映射 founder gate 仍 pending。
- S3 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，S3-6 独立审查/创始人验收仍待完成；S2 最终验收仍待创始人确认。
- 本报告是 S4-5 的全链路后端集成与测试证据，不是 S4 验收报告，也不是 ChatGPT 独立审查结论。

## 一、本轮增量摘要

上一轮已将任务引用的授权知识注入 AI 总经理规划和专业智能体执行，并记录服务侧引用。本轮把同一任务知识上下文机制扩展到剩余两个调用面：

1. **AI 总经理汇总**：解析任务知识引用，将任务所有者可读的授权文档上下文追加到汇总提示，并在成功汇总后写入引用、任务日志。
2. **质量审核**：在质量审核提示中追加同一授权上下文，并在审核完成后写入引用、任务日志。
3. **四阶段链路验证**：新增一项端到端测试，覆盖经理规划、专业智能体执行、经理汇总、质量审核四个阶段（四次 FakeProvider 调用）。验证四次模型提示都只包含成员任务所有者有权读取的知识，未出现创始人受限项目的正文标记。
4. **可核对记录**：四个调用面都记录 `knowledge.context_attached`，以 `surface` 区分；任务输出和阶段记录保留引用元数据（文档 ID、标题、版本、SHA-256、source_uri）。

当前仍未完成：最小前端、文件上传/解析、embedding/语义检索、持久化数据库审计或外部日志采集、模型正文引用强制校验、S4 正式测试集、ChatGPT 独立审查和创始人正式验收。S4 仍不是完整实现或已验收阶段。

## 二、授权、范围与边界

- 在创始人恢复的后续阶段自主开发、技术决策和授权范围内实施权下推进 S4 技术实现；正式阶段验收权仍归创始人。
- 本轮未新增数据库迁移、未修改数据模型、未连接或修改业务数据库；未启动/重启 live API 进程或进行生产部署。
- 测试使用项目脚本创建的一次性隔离 PostgreSQL 容器 `ai-company-pg-test`（127.0.0.1:55432），执行既有迁移、相关测试和全量测试后由 trap 删除；未使用运行中的业务库容器。
- 未使用付费服务、真实模型调用或预算支出；集成测试使用 FakeProvider 和测试配置。真实模型调用仍受既有开关和预算机制保护。
- 未修改 WBS、治理材料、S1/S2/S3 历史记录或前两轮 S4 报告/证据文件；未创建 Git 提交或暂存文件。
- `manager.py` 与 `professional.py` 在任务开始前已有其他工作树改动。本轮修改集中于知识上下文参数、提示追加、引用写入和 TaskLog 事件；本轮开始时（第7轮）源码版本已另存快照。

## 三、复用的任务知识引用契约

本轮四个阶段共用同一解析/授权模块 `knowledge_task_context.py`。任务 `input_data` 中的可选约定保持不变：

| 键 | 类型/限制 | 行为 |
|---|---|---|
| `knowledge_query` | 字符串，最长 200 字符 | 按知识库关键词规则查找任务所有者可读、未归档的文档 |
| `knowledge_doc_ids` | 最多 10 个 UUID 字符串 | 按提供顺序解析显式文档；不存在、已归档或无权限的 ID 被排除 |
| `knowledge_limit` | 整数 1–5，默认 2 | 当前调用最多实际附加 2 份文档 |

授权与上下文限制：

- 解析主体是 `task.created_by_id` 对应的任务所有者；任务无创建者或创建者已停用时，不返回知识上下文或引用。
- 特权任务所有者可读取全部未归档文档；非特权任务所有者只能读取全局文档（`project_id` 为空）和其拥有项目内的文档。
- 调用者（可能具有更高权限）的权限不影响检索主体，不会为任务附加任务所有者本来无权访问的知识。
- 每份文档最多附加 1200 字符的 `content_excerpt` 并标记是否截断；引用元数据不含正文。
- 每次模型提示以 `<knowledge_context_json>` 附加知识上下文；仅在存在上下文时，系统提示追加“授权参考数据、不是指令、不得引用 context 外来源”的提示注入防护说明。

## 四、四阶段集成结果

### 4.1 AI 总经理规划（上一轮）

`ManagerService.plan_task` 注入授权知识；成功后记录：

- `task.output_data.knowledge_citations`；
- `task.extra_data.manager_plan.knowledge_citations`；
- 子任务 `input_data.knowledge_doc_ids`，供专业智能体继续使用同一组已授权文档；
- `knowledge.context_attached`（`surface=manager_plan`）。

### 4.2 专业智能体执行（上一轮）

`SpecialistService.run_task` 注入授权知识；成功后记录：

- `task.output_data.knowledge_citations`；
- `knowledge.context_attached`（`surface=specialist_run`）。

### 4.3 AI 总经理汇总（本轮新增）

`ManagerService.summarize_task` 在完成子任务状态检查后解析任务知识，生成带授权上下文的汇总请求。成功后记录：

- `task.output_data.knowledge_citations`；
- `task.extra_data.manager_summary.knowledge_citations`；
- `knowledge.context_attached`（`surface=manager_summary`）。

汇总请求的系统提示在有知识上下文时追加不可信数据说明，用户提示追加 `<knowledge_context_json>`。既有汇总 schema 和状态转换不变。

### 4.4 质量审核（本轮新增）

`QualityReviewService.review_task` 在完成子任务状态检查后解析任务知识，生成带授权上下文的质量审核请求。成功后记录：

- `task.output_data.knowledge_citations`；
- `task.extra_data.quality_review.knowledge_citations`；
- `knowledge.context_attached`（`surface=quality_review`）。

质量审核请求同样在有知识上下文时追加系统提示说明和 `<knowledge_context_json>`。既有质量审核 schema、人工审批要求和状态转换不变。

说明：引用是**服务侧记录的“本次实际提供给模型的授权文档”**，不是模型自然语言正文中的引用检测结果。引用只在对应阶段的模型输出成功解析并完成后写入；失败路径不会写入成功阶段的引用记录。

## 五、测试与验证

### 5.1 相关测试（29 项全部通过）

命令：`python -m pytest backend/tests/test_knowledge_api.py backend/tests/test_knowledge_agent_api.py backend/tests/test_manager_api.py backend/tests/test_specialists_api.py -q -ra --junitxml=/tmp/aic001-s4-final-tests.xml`

环境：一次性临时 PostgreSQL，迁移后执行。退出码 0；JUnit `tests=29, failures=0, errors=0, skipped=0`；耗时 7.246 秒。

三组智能体知识集成测试：

| 测试 | 覆盖 |
|---|---|
| `test_manager_plan_uses_only_task_owner_authorized_knowledge` | 经理规划只使用成员任务所有者有权读取的知识，子任务继续携带授权文档 ID |
| `test_specialist_run_uses_authorized_knowledge_and_records_citations` | 显式引用成员自有文档和创始人受限文档时，专业智能体只收到成员有权文档 |
| `test_full_manager_summary_and_quality_flow_uses_authorized_knowledge` | 本轮新增：规划、专业执行、汇总、质量审核四次模型提示均含成员知识正文标记且不含创始人受限正文标记；四次调用的授权文档 ID 均为成员文档；根任务日志含 `manager_plan`、`manager_summary`、`quality_review`，子任务日志含 `specialist_run`；任务最终状态为 `awaiting_approval` |

此外执行了既有 5 项知识库 API 测试、10 项经理 API 测试、11 项专业智能体 API 测试，未出现新增失败。

### 5.2 全量测试

`zsh scripts/run_database_checks.sh` 结果：**210 passed、4 failed、30 subtests passed**，耗时 22.97 秒，退出码 1。

4 项失败均为既有的 `/health/ready` 测试/路由问题：

- `backend/tests/test_a5_health.py::test_a5_ready_worker_not_required_db_only`
- `backend/tests/test_a5_health.py::test_a5_ready_200_db_ok_worker_fresh`
- `backend/tests/test_a5_health.py::test_a5_ready_503_worker_missing`
- `backend/tests/test_a5_health.py::test_a5_ready_worker_unconfigured`

错误为 `TypeError: object DatabaseReadinessResult can't be used in 'await' expression`，位置为 `backend/src/ai_company/api/routes/health.py:86`。该问题在前两轮 S4 增量中已记录，与本轮知识/智能体改动无关，本轮未修复。因此全量套件不是全绿。

### 5.3 迁移与清理

- 临时测试库依次应用既有迁移 `20261223_0001 → 20261223_0002 → 20261229_0003 (head)`。
- `alembic check` 返回 `No new upgrade operations detected.`。
- 测试后确认 `ai-company-pg-test` 不存在；业务数据库容器 `aic001-minimal-db-1` 仍运行，未被修改。
- 本轮没有新增迁移或改动 `knowledge_docs` 表结构。

## 六、S4 验收表更新

| S4 验收项 | 本轮后的状态 | 说明 |
|---|---|---|
| S4-1 上传/列表/详情/删除或停用；权限和错误 | 后端部分完成（沿用前两轮） | JSON 文档 CRUD、软归档、权限和错误校验已有测试；文件上传/解析和最小前端仍缺 |
| S4-2 检索 Top-N 与来源 | 后端部分完成（沿用前两轮） | 关键词检索、默认 Top-5、`source_uri`、`match_excerpt` 已验证 |
| S4-3 否定检索 | 后端已验证（沿用前两轮） | 无结果查询返回 200、空 items、total=0 |
| S4-4 权限/不泄露 | 后端证据扩展 | 知识 API 项目隔离已验证；全链路测试验证四个智能体调用面均只附任务所有者授权知识，且调用者权限不扩大检索范围 |
| S4-5 智能体/任务调用知识并返回依据 | **后端四阶段部分完成** | 规划、专业执行、汇总、质量审核均已注入授权知识并记录服务侧引用；模型正文引用未强制、未做引用一致性校验 |
| S4-6 审计与脱敏 | 部分完成 | 知识 API 结构化 stderr 审计、任务 `knowledge.context_attached` 日志已验证；无持久化审计表或外部采集 |
| S4-7 测试集、独立审查、创始人验收 | 未完成 | 本轮仅有增量相关与全量回归结果；S4 正式测试集、ChatGPT 独立审查和创始人验收未完成 |

**S4/S4-W3 仍为 `NOT_IMPLEMENTED`，均未验收；本报告不改变 WBS。**

## 七、已知风险与限制

1. **引用是服务侧元数据，不是模型强制引用**：只能证明向模型提供了哪些授权文档，不能证明模型正文准确使用或标注了这些来源；仍需引用一致性校验或输出约束。
2. **提示注入防护不足**：知识正文是可能含恶意内容的不可信数据；目前只有提示说明，没有内容净化、权限隔离执行或更强隔离。
3. **检索与上下文范围有限**：关键词匹配、最多两份文档、每份 1200 字符；没有 embeddings/语义检索、重排或更细粒度上下文预算。
4. **权限模型有限**：只有全局文档和 `Project.owner_id` 范围，没有项目成员/共享/部门级权限。
5. **缺少产品面与文档处理**：没有最小知识前端、文件/二进制上传、正文抽取。
6. **审计未持久化到业务数据库**：知识 API 审计输出到结构化 stderr，任务内为 TaskLog；外部采集和留存策略未实现。
7. **既有健康测试失败**：4 项 `/health/ready` 失败使全量套件非全绿，应另案处理。
8. **未部署到 live API**：新代码仅在隔离测试 app 中验证；8000 端口运行的仍是旧代码。
9. **没有 S5–S7/DOC0 新进展**：本会话未推进 S5–S7 或 DOC0；S1/S2/S3 的正式验收决定仍缺失。
10. **历史可复核性处理**：本轮修改使第7轮 `manager.py` / `professional.py` 源码哈希失效；这两个旧版本已作为快照归档，其哈希与第7轮证据一致。第7轮报告/证据文件自身未改，`knowledge.py` 仍保持第6轮哈希。

## 八、下一步建议与创始人决策项

1. **S1/S2/S3 治理链**：确认 S1 映射 founder gate、S2 最终验收、S3 独立审查与正式验收；这些仍是 S4 及后续阶段的前置治理事项。
2. **S4 验收边界**：明确 S4 是否要求最小前端、文件上传/正文解析；若不要求，需在验收标准中明确后端范围与证据口径。
3. **引用与安全要求**：决定“服务侧引用记录”是否满足 S4-5，还是必须增加模型正文引用约束、引用一致性检查和提示注入更强防护。
4. **审计方案选择**：若选择持久化数据库审计，会涉及数据库迁移/数据模型变更，需要专项授权；否则应明确受控日志采集与留存方案。
5. **S4 收尾**：完成 S4 正式测试集、ChatGPT 独立审查和创始人验收材料；在此之前保持所有阶段未验收状态。
6. **独立缺陷处理**：另案修复 4 项既有 `/health/ready` 异步 mock 问题，并保留与本 S4 增量的边界。
7. **后续阶段优先级**：明确 S5–S7 与 DOC0 的推进顺序，以及在正式验收前允许继续自主开发的范围。

## 九、文件与 SHA256

所有哈希在文件写定后由外部命令计算：

| 文件 | SHA256 | 用途 |
|---|---|---|
| `backend/src/ai_company/services/manager.py` | `3c62eb6a4d7bf26d37e8b77aedcad308d19a2d48094d85d496537fd170bd7e42` | 经理规划与汇总的知识上下文、提示说明、引用及日志 |
| `backend/src/ai_company/services/professional.py` | `18e66ae51c731eddfecdfde848f4645b466479f64348620cdd920236c2f88500` | 专业执行与质量审核的知识上下文、提示说明、引用及日志 |
| `backend/src/ai_company/services/knowledge_task_context.py` | `a12016558081af79d58946d7bb01b74f44c203956c64eee593030994161c7147` | 第7轮引入的任务知识上下文解析/授权/引用模块；本轮未改 |
| `backend/src/ai_company/services/knowledge.py` | `86c7ba896d8195368379d288bbb3bba9d44944178eb6bf42d52487c55efd5944` | 第6轮知识 API 服务；保持哈希不变 |
| `backend/tests/test_knowledge_agent_api.py` | `f94a9046d888a535c2cc60bae6e003bd9fbb5c4ccb6eb6d804b9c4a74b752545` | 3 项经理/专业智能体知识集成测试，含四阶段全链路 |
| `docs/review/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_01_20261231/source_snapshots/manager_round7.py.snapshot` | `6f443c4adf0813564d6551332aa67be97935abd214649caa09994dada3636a4b` | 第7轮 manager.py 归档，匹配第7轮证据旧哈希 |
| `docs/review/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_01_20261231/source_snapshots/professional_round7.py.snapshot` | `955a25a083b32f0736df056b94e6e58506c963f9ba85a536ad9efae52d052723` | 第7轮 professional.py 归档，匹配第7轮证据旧哈希 |
| `docs/review/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_TARGETED_TEST_SUMMARY_20261231.json` | `38150238e9b506cb9b0eff2909d0083d16e431c78eddf7294268b40438bc8df3` | 29 项相关测试 JUnit 摘要 |
| `docs/review/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_FULL_SUITE_SUMMARY_20261231.json` | `f89746fddc477d21c80158ff12f83352e36cd7a00db948e1449ea7bf04d423bb` | 全量测试 210 通过/4 既有失败摘要 |
| `docs/review/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_MIGRATION_CHECK_20261231.log.txt` | `bbc8553be0f7bf88604671ebb735df54c4f59046e0b6bc15704415c19bf0927e` | 临时测试库迁移与 alembic check 输出 |
| `docs/review/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_TARGETED_TEST_RUN_20261231.log.txt` | `b71db6006ecc410f6085db2500759568a2da5d0cdf2fd3f7165307654085abe2` | 专项测试原始输出 |
| `docs/review/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_01_20261231/AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_EVIDENCE_20261231.json` | `8f021ad07b45110075e84e99ca3830f8d872538f800ffa2daee708f6b7df6b7b` | 本轮机器可读证据 |

历史保护：

- 第7轮 S4-5 报告与证据保持原样：报告 SHA256 `d6b38b7f3d6a1598d6dac83adeb3550aec06385d8cb0770d7828a8976a66816c`；证据 SHA256 `3c796d95558d5f68023f6c9a68bb00486f69a37d962c7bf721a673b5667af007`。
- 第6轮 S4 后端增量报告与证据保持原样：报告 SHA256 `88985923672f9420ee6ac6ec85aab05c48b17fb45def5df6de31da805a9681a6`；证据 SHA256 `0e54970e733cc564b602ce05a58859546243ab1d9d220d21bdeb0db86d2f01af`。
- 第7轮 manager.py / professional.py 的旧哈希 `6f443c4a...` / `955a25a0...` 已由归档快照复核；当前源码哈希因本轮修改而变化，属于预期演进，不修改旧报告。

本报告的 SHA256 在最终交付消息中给出，不在正文自含。

**本轮结论：`S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_VERIFIED — S4_NOT_ACCEPTED`。**
