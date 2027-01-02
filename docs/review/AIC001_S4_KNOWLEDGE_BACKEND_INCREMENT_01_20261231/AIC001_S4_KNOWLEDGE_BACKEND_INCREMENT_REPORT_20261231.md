# AIC-001｜S4 知识库后端首批增量：文档管理、项目范围权限与基础检索

- 报告ID：`AIC001-S4-KNOWLEDGE-BACKEND-INCREMENT-01-20261231`
- 日期：2026-12-31（Asia/Shanghai）
- 阶段：S4 知识库（WBS S4 / S4-W3）的首个技术增量
- 编制：Harness
- 结论状态：**`S4_KNOWLEDGE_BACKEND_INCREMENT_VERIFIED — S4_NOT_ACCEPTED`**
- WBS 未改变：S4 仍为 `NOT_IMPLEMENTED`，S4-W3 仍为 `NOT_IMPLEMENTED`、`in_current_denominator=false`，均 `formally_accepted=false`。
- S3 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，S3-6 的独立审查与创始人验收仍待完成；S2 最终验收仍待创始人决定。本报告不改变这些状态。
- 本报告是 S4 的后端技术增量与测试证据，不是 S4 验收报告，也不是独立审查结论。

## 一、授权与边界

- 在创始人恢复的后续阶段自主开发、技术决策和授权范围内实施权下，本轮推进 S4 的首批后端实现。
- WBS 的 S4/S4-W3 仍标注 S1 映射确认前置条件；该 gate 当前仍为 pending。本轮不将技术实现视为正式阶段验收。
- 未修改 WBS、治理材料、S1/S2/S3 历史记录或任何历史验收材料；未创建 Git 提交/暂存。
- 未连接正在运行的业务数据库或 live API 进程；未执行业务数据库迁移或数据变更。
- 测试使用项目自带模式创建**一次性隔离 PostgreSQL 容器** `ai-company-pg-test`（127.0.0.1:55432），在临时测试库执行既有迁移和测试，结束后容器已删除。没有使用运行中的业务库容器。
- 没有付费服务或预算支出；没有外部网络调用。

## 二、本轮范围与实现

S4 现有 `knowledge_docs` 表已经包含在既有迁移 `database/migrations/versions/20261223_0001_initial_schema.py` 中。本轮只在既有表上增加 schema、service 与 route，**未修改数据模型、未新增迁移**。临时测试库执行 `alembic upgrade head` 后 `alembic check` 返回 `No new upgrade operations detected.`

### 2.1 API 端点

| 方法与路径 | 行为 |
|---|---|
| `POST /api/v1/knowledge/docs` | 创建知识文档；支持 title/content/source_uri/tags/mime_type/project_id；默认版本 1，计算 SHA-256 |
| `GET /api/v1/knowledge/docs` | 列出当前用户可读、未归档的文档摘要；支持 project_id、limit、offset |
| `GET /api/v1/knowledge/docs/{doc_id}` | 查看文档详情（含 content）；有权限的已归档文档仍可由管理者读取 |
| `PATCH /api/v1/knowledge/docs/{doc_id}` | 更新 title/content/excerpt/source_uri/mime_type/tags/project_id；内容变化时版本 +1、校验和更新 |
| `DELETE /api/v1/knowledge/docs/{doc_id}` | 软停用：设置 `is_archived=true`，返回 204 |
| `GET /api/v1/knowledge/search` | 可读且未归档文档的关键词检索；默认 Top-5，支持 project_id、limit、offset |

以上路径已通过 OpenAPI 路由发现确认（证据文件中的 `OPENAPI_PATHS`）。

### 2.2 权限模型（首版）

- 特权角色与现有系统一致：`founder`、`admin`。
- **项目文档**：只有创始人/管理员或该项目 `owner_id` 对应用户可读、可管理；非所有者显式访问或按 `project_id` 检索时返回 403，且不返回文档内容或元数据。
- **未归属项目的文档**：任意已认证用户可读；只有创始人/管理员可创建；管理权归创始人/管理员（或仍是原上传者的特权/曾特权用户）。
- 普通项目所有者可在自己的项目中创建文档；不能向其他项目上传或创建未归属项目的全局文档。
- `project_id` 的变更只允许创始人/管理员，避免普通用户通过改归属绕过项目范围。
- 列表与检索始终排除未授权的项目文档和已归档文档；已归档文档不再出现在列表/检索中。

### 2.3 基础检索

- 当前为 PostgreSQL `ILIKE` 关键词匹配，不引入向量数据库或新索引。
- 查询按空白分词，最多 8 个词、单词最多 64 字符；要求所有词分别在 title/content/source_uri/excerpt 中命中。
- 用户输入中的 LIKE 通配符会被转义；查询参数由 SQLAlchemy 绑定。
- 排序分数：title 命中权重 3，content/source_uri/excerpt 命中权重 1；同分按 updated_at/id 排序。
- 默认 `limit=5`（最大 20），返回 `source_uri`、文档 id、版本、标签和 `match_excerpt`。
- 不存在的词返回 HTTP 200、`items=[]`、`total=0`，不编造结果、不报 500。

### 2.4 审计事件

新增独立 logger `ai_company.audit.knowledge`，向 stderr 输出每事件一行 JSON，schema 为 `aic001.knowledge.audit/1.0`：

- 记录 action：create、read、search、update、archive；拒绝路径记录 outcome=denied 和 reason。
- 字段：事件 ID、事件时间、actor_user_id、doc_id、project_id、动作、结果、details。
- 不记录文档 title/content/excerpt、检索 query 原文、密码或密钥。details 只含长度、校验和、版本、变更字段名、标签数量、结果数、过滤条件和拒绝原因。
- 已通过测试验证实际日志记录被发出，且临时唯一 token、文档正文和标题不出现在审计记录中。
- 当前审计只进入应用日志流，**尚未落库**，也无日志配置/采集器保证；需要后续部署侧日志收集或数据库审计表。

## 三、实测与测试结果

### 3.1 S4 专项测试（5 项全部通过）

命令：`python -m pytest backend/tests/test_knowledge_api.py -q -ra --junitxml=/tmp/aic001-s4-knowledge-tests.xml`

测试环境：一次性临时 PostgreSQL 容器，执行全部既有迁移后运行；退出码 0。

| 测试 | 覆盖 |
|---|---|
| `test_founder_document_lifecycle_search_and_audit` | 创建、校验和、列表、详情、检索、Top-5、否定检索、更新版本、归档、直接 DB 核对、审计字段和脱敏 |
| `test_project_scope_permissions_and_denials` | 项目所有者/成员隔离、403、列表与检索过滤、越权上传/修改/删除拒绝、成员自有项目 |
| `test_validation_authentication_and_missing_project` | 未认证 401、缺失项目 404、空标题/正文、非法 mime_type、空标签、空/超长检索词、空/置空更新 422 |
| `test_search_default_top_five` | 6 个匹配文档时默认返回 5、total=6 |
| `test_audit_logger_emits_structured_redacted_lines` | 真实审计日志记录可被捕获，含 create/read/search，正文/标题/token 不进入日志 |

JUnit 结果：`tests=5, failures=0, errors=0, skipped=0`，约 1.4 秒。

### 3.2 全量测试与既有失败

命令：`zsh scripts/run_database_checks.sh`（一次性临时 PostgreSQL，跑迁移、全量 pytest、降级和清理）。

结果：**207 passed，4 failed，30 subtests passed**。4 项失败均在既有 `backend/tests/test_a5_health.py`：

- `test_a5_ready_worker_not_required_db_only`
- `test_a5_ready_200_db_ok_worker_fresh`
- `test_a5_ready_503_worker_missing`
- `test_a5_ready_worker_unconfigured`

失败原因：`backend/src/ai_company/api/routes/health.py:86` 对 `check_database_readiness(settings)` 使用 `await`，但这些既有测试 monkeypatch 了同步函数 `_db_ok`，导致 `TypeError: object DatabaseReadinessResult can't be used in 'await' expression`。

该 `/health/ready` 工作树差异和 `test_a5_health.py` 均不在本增量修改范围内；本轮未修复它们。**因此不能声称全量测试全绿。** S4 的实现验证以专项 5 项测试通过和全量测试无其他新增失败为依据。

### 3.3 迁移与隔离

- 临时测试库迁移日志显示从空库升级到 `20261229_0003 (head)`；`alembic check` 返回 `No new upgrade operations detected.`
- 容器名 `ai-company-pg-test` 运行后由命令 trap 删除；最终已确认不存在该临时容器。
- 运行中的业务数据库容器和 live API 服务没有被重启、修改或用于本轮测试。

## 四、S4 验收表对照

| S4 验收项 | 本轮覆盖 | 当前判定 |
|---|---|---|
| S4-1 上传/列表/详情/删除或停用；权限和失败错误 | JSON 文本文档 API、列表、详情、软归档、校验和、401/403/404/422；归档后列表/检索不可见 | **后端部分完成**；multipart/文件上传、内容抽取、最小界面未实现 |
| S4-2 检索相关文档进入 Top-N、来源可识别 | 关键词检索、默认 Top-5、`source_uri`、`match_excerpt`；测试通过 | **后端已验证** |
| S4-3 否定检索空结果、不报 500 | `AIC-KB-NEGATIVE-999` 返回 200、空 items、total=0 | **后端已验证** |
| S4-4 未授权/低权限拒绝且不泄露内容 | 项目范围权限、403、检索排除、越权上传/修改/删除、审计拒绝记录 | **后端部分完成** |
| S4-5 智能体/任务引用知识并返回依据 | 无代理/任务调用集成 | **未实现** |
| S4-6 审计可追溯、不记录敏感原文 | 结构化脱敏应用日志；实际日志与脱敏断言通过；无持久化审计表/外部采集 | **部分完成** |
| S4-7 阶段测试集、独立审查、创始人验收 | 仅有本轮增量测试与证据；独立审查和创始人验收未完成 | **未完成** |

最小前端、文件/二进制上传、文件解析、embedding/语义检索、代理/任务调用、持久化审计以及正式验收均未完成。S4 继续是 NOT_IMPLEMENTED / 未验收。

## 五、已知风险与限制

1. **全局文档可读范围**：未归属项目的文档对所有已认证用户可读；没有文档级 ACL 或项目成员表。项目范围权限是当前唯一限制机制。
2. **项目归属模型有限**：Project 当前只有 owner_id，没有成员/共享；项目所有者权限模型需要后续与项目/组织权限设计对齐。
3. **审计持久性不足**：审计通过 stderr JSON 输出，若部署日志没有采集或轮转，事件可能丢失；不能替代数据库审计表。
4. **检索质量有限**：仅关键词匹配，不支持语义检索；但确定性、权限过滤、来源和空结果行为已测试。
5. **文件上传未实现**：当前是 JSON 文本文档；S4-1 的“上传”若要覆盖二进制文件、抽取正文和 MIME 处理，需要后续增量。
6. **既有健康测试失败**：`test_a5_health.py` 的 4 项既有失败未修复，导致全量套件不是全绿；该问题应另案由健康检查负责人评估，不能算作 S4 增量缺陷。
7. **阶段状态未变**：S4/S4-W3 仍为 NOT_IMPLEMENTED，S1 founder gate 仍 pending，不能以本增量替代独立审查和创始人验收。
8. **未部署到 live API**：运行中的 8000 端口 API 进程未重启，仍运行旧代码；新增知识库路由只在测试用的独立 app/TestClient 中验证。上线前需要单独授权的部署/重启步骤。

## 六、下一步建议

1. 在进入 S4 正式验收前，由创始人明确 S1 映射与 S4 范围；若需要最小前端、文件上传或代理调用，应作为后续增量。
2. 实现代理/任务知识检索集成与可追溯引用（S4-5），并补最小前端。
3. 决定审计持久化方案：新增 DB 审计表需要相应数据库授权；否则需建立并验证受控的应用日志采集与保存。
4. 完成 S4 正式测试集、独立审查和创始人验收；在此之前保持 WBS 状态不变。
5. 对既有 `/health/ready` 测试异步 mock 问题进行单独缺陷处理，不要混入本 S4 增量。

## 七、文件与 SHA256

所有哈希在文件写定后由外部命令计算：

| 文件 | SHA256 | 用途 |
|---|---|---|
| `backend/src/ai_company/schemas/knowledge.py` | `15d91cdebba5085ad5dc76a60633ece29c3b637d21a85e21f5cf98f44b49b294` | 知识文档 Pydantic schema |
| `backend/src/ai_company/services/knowledge.py` | `86c7ba896d8195368379d288bbb3bba9d44944178eb6bf42d52487c55efd5944` | CRUD、项目范围权限、检索、结构化审计 |
| `backend/src/ai_company/api/routes/knowledge.py` | `02c40b58ca9b02c7484e29cae52860b79f66868c7861d5fd7129af975f85e964` | 知识库 API 路由 |
| `backend/src/ai_company/api/router.py` | `9376c80957e74dcf6306806f2aba675c25d7a156be347c0afc6268c400c41c34` | 注册 knowledge 路由；文件另有任务前既有的工作树修改 |
| `backend/tests/test_knowledge_api.py` | `f42f35457e902c4ba1fb020d9cfe6ffd51080fec846e101bcc4f54c0bdfcd9d1` | 5 项知识库集成测试 |
| `docs/review/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_01_20261231/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_TARGETED_TEST_SUMMARY_20261231.json` | `95c29e23b7589d6bc6a4c4be8e3fec8aec8ba07724e5469f9aa0749ba9a291e8` | S4 专项测试 JUnit 摘要 |
| `docs/review/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_01_20261231/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_FULL_SUITE_SUMMARY_20261231.json` | `b32891e4a7b0fa16726705473885a2e009a269a9f97ac11b0541b0fca778cde1` | 全量测试结果与既有健康测试失败记录 |
| `docs/review/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_01_20261231/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_MIGRATION_CHECK_20261231.log.txt` | `bbc8553be0f7bf88604671ebb735df54c4f59046e0b6bc15704415c19bf0927e` | 临时测试库迁移/alembic check 输出 |
| `docs/review/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_01_20261231/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_TARGETED_TEST_RUN_20261231.log.txt` | `4d2df7a96ce4a667da3ccf295f2d16c728a65ed0e861a3baa919f7bb469b02b5` | S4 专项测试原始输出 |
| `docs/review/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_01_20261231/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_OPENAPI_PATHS_20261231.json` | `454ca357f9a22cadd48084d29a0fafc62c7da5b9c0ab2cc4e85e1b214efd250c` | OpenAPI 路由发现结果 |
| `docs/review/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_01_20261231/AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_EVIDENCE_20261231.json` | `0e54970e733cc564b602ce05a58859546243ab1d9d220d21bdeb0db86d2f01af` | 本轮机器可读证据 |

本报告的 SHA256 在最终交付消息中给出，不在正文自含。

**本轮结论：`S4_KNOWLEDGE_BACKEND_INCREMENT_VERIFIED — S4_NOT_ACCEPTED`。S4/S4-W3 的 WBS 状态和正式验收状态保持不变。**
