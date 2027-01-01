# AIC-001｜S4 知识库正式阶段验收证据报告

- 报告 ID：`AIC001-S4-FORMAL-ACCEPTANCE-EVIDENCE-REPORT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 阶段：S4 知识库（S4-W3）
- 当前状态：**S4_FORMAL_ACCEPTANCE_EVIDENCE_PREPARED — PENDING INDEPENDENT REVIEW, OPEN DECISIONS AND FOUNDER FORMAL ACCEPTANCE**
- WBS 状态保持：`PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`、`formally_accepted=false`
- 性质：阶段验收证据与决策请求；不自行宣布 S4 验收通过。

## 一、验收依据

依据 R4 统一 WBS：

- S4 验收标准：`文档上传/管理、基本检索、智能体或任务调用；权限控制、审计、测试、独立审查与创始人验收`；
- S4-W3 验收标准：`知识库API/检索/调用测试通过并验收`；
- S4 依赖 S1；WBS 记录 `S1 mapping founder confirmation REQUIRED; currently pending`；
- S4-W3 剩余任务列明：模型引用校验、最小知识前端、文件上传/抽取、持久化审计（DB 迁移需专项授权）、正式测试集/独立审查/创始人验收、live API 部署与受控验收（需专项授权）；
- 本报告不修改 R4 已验收 WBS 文件及其状态。

## 二、当前完成情况（本地/隔离测试环境）

| WBS S4 要求 | 当前结果 | 证据 |
|---|---|---|
| 知识文档 CRUD/归档 API | 已实现本地；5 项知识 API 原始测试通过 | `AIC001_S4_KNOWLEDGE_BACKEND_INCREMENT_01_20261231` |
| 项目/全局权限隔离、跨用户拒绝 | 已实现并测试；成员全局上传 403、跨项目读取/搜索拒绝有测试；本轮 API E2E 再次覆盖成员全局创建拒绝 | 知识 API、模型引用、followup、E2E 包 |
| 关键词检索、Top-5、项目过滤 | 已实现并测试；上传正文可被检索；归档后不再返回 | 后端增量、上传抽取、E2E 包 |
| 智能体/任务调用与授权知识上下文 | manager plan/summary、specialist、quality 四阶段接入；29 项全流程原始测试通过 | `AIC001_S4_KNOWLEDGE_FULL_FLOW_INTEGRATION_01_20261231` |
| 模型知识引用强制校验 | 已实现；39/39 定向测试通过；不宣称语义真实性 | `AIC001_S4_MODEL_CITATIONS_VERIFICATION_01_20270101` |
| 文件上传/正文抽取 | 支持文本/HTML/PDF/DOCX；限制 10 MiB、200k 字符、200 PDF 页、DOCX 资源上限；22/22 测试通过 | `AIC001_S4_KNOWLEDGE_UPLOAD_EXTRACTION_01_20270101` |
| 上传来源 URI 安全修正 | 默认来源改为内容哈希；拒绝含凭据的 source_uri；22/22 相关回归通过 | `AIC001_FOLLOWUP_REMEDIATION_20270101` |
| 最小知识前端 | 登录/列表/检索/详情/新建/上传抽取/编辑/归档已实现；类型检查、前端测试、构建通过 | `AIC001_S4_KNOWLEDGE_FRONTEND_01_20270101` |
| 前端到 API、上传→检索→引用端到端 | 前端 API E2E 1/1；后端上传→检索→四阶段引用 1/1 | `AIC001_S4_FRONTEND_E2E_01_20270102` |
| 审计 | 结构化审计日志已实现；上传日志不含正文/原文件名/标题/source_uri；无 DB 持久化审计表 | 上传/引用/前端包 |

## 三、测试证据汇总（未重复执行已通过测试）

| 阶段/增量 | 结果 |
|---|---|
| 知识 API 初始增量 | 5 tests / 0 failures |
| 知识/智能体集成增量 | 28 tests / 0 failures |
| 全流程集成 | 29 tests / 0 failures |
| 模型引用校验 | 39/39 passed；后续未重复 |
| 文件上传/抽取 | 22/22 passed；后续未重复 |
| source_uri 修复后相关回归 | 22/22 passed |
| 前端默认 Vitest | 7 tests：6 passed、1 skipped（无 E2E 服务环境时跳过条件 E2E） |
| 前端 API E2E | 1/1 passed（真实临时 uvicorn + 隔离 PostgreSQL） |
| 后端上传→检索→四阶段引用 E2E | 1/1 passed |
| TypeScript / Vite 构建 | 通过 |
| Oxlint | exit 0，0 errors，3 条 effect 内 setState 提示性 warnings |

**全量后端测试最后一次记录**：264 tests（含 30 subtest 单元）、260 passed、4 failed、0 errors；4 项失败均为既有 `backend/tests/test_a5_health.py` 对 `/health/ready` 的异步 mock 问题（`health.py:86`）。后续 change 只涉及知识上传安全修正、前端和测试，未再重跑全量后端套件；该既有失败需由创始人/审查决定是否作为 S4 验收前置。

完整测试证据与原 JUnit/摘要位于上述各历史证据包及本轮 `AIC001_S4_EVIDENCE_INDEX_20270102.json`。

## 四、安全与数据完整性边界

- 知识库权限由后端强制执行，前端不绕过权限；
- 上传抽取有类型/大小/页数/字符/DOCX 资源限制；不引入杀毒/沙箱/OCR，作为冻结范围残余风险记录；
- 模型引用校验只验证文档 ID 与逐字引文属于提供的 `content_excerpt`，不是语义真实性验证；
- 上传/抽取/审计日志已做正文、文件名、标题、source_uri 脱敏；structured logger 不等于数据库审计表；
- 本地真实 `.env`、生产凭证、数据库和服务未被修改或公开；
- 未执行数据库结构/权限/认证/HBA、生产部署、不可逆操作、付费资源或新角色/Worker 创建。

## 五、阶段验收未决项

1. **持久化 DB 审计表**：当前仅有结构化日志；如作为 S4 必需要求，需专项批准数据库迁移/权限设计后实施。
2. **live API 部署与受控验收**：当前仅本地/隔离测试环境，未部署运行中 API；如作为 S4 验收范围，需专项批准部署。
3. **S1 映射 founder gate**：WBS 要求 S1 映射创始人确认；当前仍待确认。创始人需决定先确认映射后验收 S4，或明确记录其他合法验收路径。
4. **浏览器视觉 E2E**：当前没有浏览器自动化；已有 API E2E、前端单元测试、类型检查和生产构建。是否需要补浏览器视觉 E2E 由审查/创始人决定。
5. **既有 4 项 `/health/ready` 全量测试失败**：与 S4 知识库功能无关，但全量套件非全绿；是否要求修复后再计入 S4 验收由创始人/独立审查决定。

## 六、建议的验收范围选项

- **选项 A（本地/测试范围，建议供审查）：** 接受 S4 本地/隔离实现、权限、检索、调用、上传抽取、模型引用、最小前端、API E2E 与测试证据；明确排除持久化 DB 审计表、live API 部署、浏览器视觉 E2E、既有 health 测试失败；这些事项另行专项处理。此选项仍须 ChatGPT 独立审查和创始人正式验收，不能由本报告自行完成。
- **选项 B（更完整范围）：** 在选项 A 基础上先获得专项批准并完成 DB 审计表、live API 部署与受控验收、S1 映射确认，再提交最终阶段验收。此时 S4 保持 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，不计入正式进度。

## 七、证据入口

- [需求追踪矩阵](<./AIC001_S4_REQUIREMENT_TRACEABILITY_MATRIX_20270102.md>)
- [待决事项与专项授权清单](<./AIC001_S4_OPEN_DECISIONS_20270102.md>)
- [正式验收请求](<./AIC001_S4_FORMAL_ACCEPTANCE_REQUEST_20270102.md>)
- [机器可读证据索引](<./AIC001_S4_EVIDENCE_INDEX_20270102.json>)

**当前结论：S4 本地实现/测试证据已整理完成并提供审查入口；S4 正式验收尚待独立审查、未决专项事项决定和创始人正式决定。**
