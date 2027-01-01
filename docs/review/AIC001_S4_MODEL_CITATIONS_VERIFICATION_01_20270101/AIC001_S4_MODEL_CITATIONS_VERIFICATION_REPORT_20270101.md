# AIC-001｜S4 知识库模型引用强制校验增量报告

- 报告 ID：`AIC001-S4-MODEL-CITATIONS-VERIFICATION-REPORT-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- 工作包方向：S4 知识库（S4-first 路线）
- 状态：**S4_MODEL_CITATIONS_INCREMENT_COMPLETED — S4 REMAINS PARTIAL / PENDING FULL S4 TESTING, INDEPENDENT REVIEW AND FOUNDER ACCEPTANCE**
- 性质：普通实施与测试报告；不是 S4 阶段验收，不改变 WBS 阶段状态。

## 一、已完成内容

本轮在不改变知识权限隔离和服务侧引用记录的前提下，新增“模型必须返回可核验知识引用”的强制校验，并接入四个智能体阶段：

1. AI 总经理任务规划 `manager_plan`；
2. AI 总经理结果汇总 `manager_summary`；
3. 专业智能体执行 `specialist_run`；
4. 质量审核 `quality_review`。

### 1.1 引用结构

新增 `ModelKnowledgeCitation`：

- `document_id: UUID`；
- `quote: str`，长度 8–240；
- 允许字段严格限制为 `document_id`、`quote`，`extra="forbid"`；
- 引用字段在输出模型中使用 `exclude=True`，不进入对外的 `plan` / `result` / `review` 业务 JSON。

### 1.2 服务端校验

新增 `validate_model_knowledge_citations`：

- 有 `knowledge_context` 时必须返回 1–4 条引用，无引用即拒绝；
- 无 `knowledge_context` 时任何非空引用都被拒绝；
- `document_id` 必须在本次实际提供给模型的授权上下文内，拒绝上下文之外的文档；
- `quote` 必须在对应 `content_excerpt` 中逐字匹配（规范化空白、casefold 后做子串检查）；模型改写、虚构引用或省略号改写不通过；
- 去除完全重复的引用；
- 返回的已核验元数据包含：`document_id`、`title`、`version`、`checksum_sha256`、`source_uri`、`quote`、`verified_against="provided_content_excerpt"`。

### 1.3 提示词与失败路径

- 有知识上下文时，四个阶段的提示词追加引用指令，并在 manager 的 JSON 示例中加入 `knowledge_citations`；
- 无知识上下文时提示模型不要返回非空 `knowledge_citations`；
- 校验失败走既有输出无效错误路径：
  - manager plan/summary：`ManagerOutputInvalid` → HTTP 502 `manager_output_invalid`；
  - specialist：`SpecialistOutputInvalid` → HTTP 502 `specialist_output_invalid`；
  - quality：`QualityReviewOutputInvalid` → HTTP 502 `quality_review_output_invalid`；
- 失败仍记录 `ModelUsage(success=False)`、费用、`ErrorRecord` 和 task 失败状态，不产生阶段业务输出；
- manager plan 与 specialist 的失败测试还验证了随后重试成功与调用次数递增。

### 1.4 审计与持久化

成功时：

- 阶段级 `model_knowledge_citations` 写入：
  - `task.extra_data.manager_plan.model_knowledge_citations`；
  - `task.extra_data.manager_summary.model_knowledge_citations`；
  - `task.extra_data.specialist_run.model_knowledge_citations`；
  - `task.extra_data.quality_review.model_knowledge_citations`；
  - specialist 的 `output.extra_data.model_knowledge_citations`。
- `task.output_data.model_knowledge_citations` 记录**最近一次成功阶段**的已核验引用；更早阶段保留在各自阶段记录/子任务中。失败不会清除上次成功记录。
- 新增 TaskLog 事件 `knowledge.model_citations_verified`，记录 `surface`、`citation_count`、`document_ids`；不把引用正文写入普通日志。
- 既有服务侧引用（`knowledge.context_attached`、`knowledge_citations`、`TaskLog`）保持不变，与服务端“实际提供哪些文档”的记录明确区分。

## 二、修改文件与前后 SHA256

| 文件 | 变更前 SHA256 | 变更后 SHA256 |
|---|---|---|
| `backend/src/ai_company/services/manager.py` | `3c62eb6a4d7bf26d37e8b77aedcad308d19a2d48094d85d496537fd170bd7e42` | `d4aa9dd916f2ef0e43bf7e8623cc22a47c175d818232d6d871d9d423c7bcedc1` |
| `backend/src/ai_company/services/professional.py` | `18e66ae51c731eddfecdfde848f4645b466479f64348620cdd920236c2f88500` | `b7d1d92471dfb8be6d3d25b0838c83c3d971c678b6b55dfb593725c0d0118459` |
| `backend/src/ai_company/schemas/manager.py` | `ffbb2d37f5041f9a53f75ad5d123543e9636511634c77a6fda88ca815cbe31e6` | `11f20b03852bb3ea389dab6d3d6f8f22945b24a6501df49ba5b46e3ed0716030` |
| `backend/src/ai_company/schemas/specialists.py` | `ccbcef755b4a0f883b1e6a7a4974cc83624e316993305da44a7d56b496c29569` | `a446e5775f56684477a900788ef4af7bfbdf74014fcbda6c99ad7780b8652c64` |
| `backend/tests/test_knowledge_agent_api.py` | `f94a9046d888a535c2cc60bae6e003bd9fbb5c4ccb6eb6d804b9c4a74b752545` | `8b3becbb7a68d7f77ae001def8ac984f92927876457b402776367f58437ce351` |
| `backend/src/ai_company/services/knowledge_task_context.py` | `a12016558081af79d58946d7bb01b74f44c203956c64eee593030994161c7147` | 未变 |
| 新增 `backend/src/ai_company/schemas/knowledge_citations.py` | — | `20c221135151ddd2cfe9910725ecb64ef127e02560efa3b596552e5109fb7c0a` |
| 新增 `backend/src/ai_company/services/knowledge_model_citations.py` | — | `31f40d524d82442ea334b69ea8ee0ec549226b63c633f9b58c4577102091001c` |
| 新增 `backend/tests/test_knowledge_model_citations.py` | — | `b6b07a56b41602d2345ab6d238cf967ef152f276c1b4ddc5599a95c31afa1ad3` |

来源差异见同目录 [源码差异补丁](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_S4_MODEL_CITATIONS_VERIFICATION_01_20270101/AIC001_S4_MODEL_CITATIONS_SOURCE_DIFF_20270101.patch>) 与 [目标测试摘要](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_S4_MODEL_CITATIONS_VERIFICATION_01_20270101/AIC001_S4_MODEL_CITATIONS_TARGETED_TEST_SUMMARY_20270101.json>)。

## 三、测试结果

### 3.1 定向测试

命令在一次性隔离 PostgreSQL 容器上执行，迁移至 `20261229_0003 (head)`；容器由 trap 清理。

- JUnit：**39 tests, 0 failures, 0 errors, 0 skipped**，退出码 0。
- 构成：5 知识库 API + 7 知识/智能体 API + 10 经理 API + 11 专业智能体 API + 6 引用纯校验单元测试。
- 新增 4 个拒绝测试分别覆盖：
  - manager plan 返回虚构引用 → 502，无子任务，失败用量/错误记录，随后重试成功；
  - specialist 返回虚构引用 → 502，无 Output，失败用量/错误记录，随后重试成功；
  - manager summary 返回虚构引用 → 502，无 manager_summary，已有成功阶段引用保留；
  - quality review 返回虚构引用 → 502，无 quality_review，失败用量/错误记录。
- 原 3 个知识上下文测试更新为模型返回真实引用，并断言阶段级 `model_knowledge_citations`、TaskLog 与既有服务侧引用均存在。

### 3.2 全量测试

- JUnit 报告 **254 tests（含 30 个 subtest 单元，224 个显式 testcase 元素）、250 passed、4 failed、0 errors、0 skipped**，退出码 1。
- 4 项失败全部为既有 `/health/ready` 异步 mock 问题：
  - `backend/tests/test_a5_health.py::test_a5_ready_worker_not_required_db_only`
  - `backend/tests/test_a5_health.py::test_a5_ready_200_db_ok_worker_fresh`
  - `backend/tests/test_a5_health.py::test_a5_ready_503_worker_missing`
  - `backend/tests/test_a5_health.py::test_a5_ready_worker_unconfigured`
  - 根因仍是 `backend/src/ai_company/api/routes/health.py:86`：`TypeError: object DatabaseReadinessResult can't be used in 'await' expression`。
- 该问题在本轮改动前已存在；本轮未修复、未跳过。全量套件不是全绿。

证据：同目录 `AIC001_S4_MODEL_CITATIONS_TARGETED_JUNIT_20270101.xml`、`AIC001_S4_MODEL_CITATIONS_FULL_SUITE_JUNIT_20270101.xml` 及对应 summary JSON。

## 四、边界与未完成

本轮**没有**完成/声称完成：

- 文件/二进制上传、正文抽取与解析管线；
- 最小前端知识库交互；
- embedding/语义检索、重排；
- 独立持久化审计表或外部日志采集；
- 真实 provider 的端到端 S4 真实验证；
- S4 阶段最终验收。

**质量边界：**引用匹配是“在本次提供给模型的 `content_excerpt` 中做规范化逐字子串核验”，不是语义蕴含验证，也不能证明模型的所有结论都仅来自该引文；模型仍可能产生与引文不一致的推理。该限制需在后续独立审查和 S4 完成度评估中保留。

**既有 S4 旧证据未修改**，本报告是新目录增量；WBS 的 S4 状态未因本轮变更为验收通过，项目仍按 S4-first 继续但未达到阶段交付条件。

## 五、复核建议

请独立审查者重点检查：

1. 引用校验是否可能被提示注入绕过，以及 `exclude=True` 是否确实保持对外业务 JSON 不变；
2. 引用元数据是否应同时保留“上下文摘要截断”标记（当前仅校验 `content_excerpt`，不校验被截断的全文）；
3. `task.output_data.model_knowledge_citations` 的“最近成功阶段”语义是否满足后续前端/审计需求；
4. 既有 4 项 `/health/ready` 失败是否应在 S4 阶段验收前单独修复。
