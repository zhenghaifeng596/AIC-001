# AIC-001｜S4 知识库文件上传与正文抽取增量报告

- 报告 ID：`AIC001-S4-KNOWLEDGE-UPLOAD-EXTRACTION-REPORT-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- 工作方向：S4 知识库（S4-first）
- 当前状态：**S4_UPLOAD_EXTRACTION_INCREMENT_COMPLETED — PENDING INDEPENDENT REVIEW; S4 STAGE STILL PARTIALLY_IMPLEMENTED_NOT_ACCEPTED**
- 停止要求：按创始人最新指令，本增量完成后**立即暂停**，生成审核报告交创始人与 ChatGPT 审核；不进入最小前端或其他后续开发。

## 一、已完成内容

### 1.1 新增上传 API

新增：

`POST /api/v1/knowledge/docs/upload`

- `multipart/form-data`；
- `file`：单个待抽取文件，必填；
- `project_id`：可选，项目归属；
- `title`：可选，覆盖默认标题；
- `tags`：可选，可重复传递；
- `source_uri`：可选，覆盖默认来源；
- 返回与现有知识文档一致的 `KnowledgeDocRead`，状态码 201。

默认行为：

- 标题取文件名 stem，最长 240 字符；
- 来源默认 `upload://<URL 编码文件名>`；
- 抽取文本写入既有 `KnowledgeDoc.content`；
- 版本为 1，`uploaded_by_id` 为当前用户；
- checksum 为抽取后文本的 SHA256。

### 1.2 正文抽取

新增 `backend/src/ai_company/services/knowledge_extraction.py`：

| 类型 | 支持扩展名 | 方式 |
|---|---|---|
| 纯文本 | `.txt`、`.md`、`.markdown`、`.csv`、`.tsv`、`.json`、`.log`、`.yaml`、`.yml`、`.xml` | UTF-8/UTF-16/GB18030 解码、换行/空白规范化 |
| HTML | `.html`、`.htm` | 标准库 HTMLParser，仅提取可见文本，跳过 script/style/noscript/template |
| PDF | `.pdf` | `pypdf 7.4.2` 抽取文本，记录页数；加密 PDF 拒绝 |
| DOCX | `.docx` | `python-docx 1.2.0` 抽取段落和表格单元格 |

### 1.3 抽取安全上限

- 上传字节上限：10 MiB；
- 抽取文本上限：200,000 字符（与知识文档现有内容上限一致）；
- PDF 页数上限：200 页；
- DOCX 压缩包：最多 2,000 个成员、单成员解压上限 20 MiB、总解压上限 50 MiB；
- 拒绝：空文件、二进制内容伪装文本、不支持的扩展名、加密 PDF、损坏 DOCX、抽取不到文本；
- HTML 的脚本和样式内容不进入知识正文；
- **不执行**上传内容；不运行宏；不使用 OCR。

### 1.4 权限与审计

- 复用与创建知识文档一致的权限模型：
  - 未归属项目的文档仅创始人/管理员可创建；
  - 项目文档仅项目所有者或创始人/管理员可创建；
  - 无权限请求在读取文件内容前被拒绝；
- 所有成功/失败/拒绝均使用既有结构化审计记录器，动作 `upload`；
- 审计详情仅记录版本、内容长度、checksum、标签数、源字节数、抽取字符数、抽取器、扩展名和 PDF 页数；
- **不记录文档正文、原始文件名或标题到审计日志**；
- 保留现有 CRUD/搜索/权限行为；`create_knowledge_doc` 已抽取共享辅助函数，既有 API 测试通过。

### 1.5 依赖变更

- `pyproject.toml` 增加：
  - `python-multipart>=0.0.37,<1`（实际安装 `0.0.37`）
  - `pypdf>=7.4,<8`（实际安装 `7.4.2`）
  - `python-docx>=1.2,<2`（实际安装 `1.2.0`，传递依赖 `lxml 6.2.1`）
- 无付费服务、无外部云存储、无新数据库表/列。

## 二、文件变更与 SHA256

| 文件 | 变更前 | 变更后 |
|---|---|---|
| `backend/src/ai_company/services/knowledge.py` | `86c7ba896d8195368379d288bbb3bba9d44944178eb6bf42d52487c55efd5944` | `a00c49b29feade1b171bc9dc2607aca53bc4625571cf9f7bc2dcbb56284c9265` |
| `backend/src/ai_company/api/routes/knowledge.py` | `02c40b58ca9b02c7484e29cae52860b79f66868c7861d5fd7129af975f85e964` | `dbdb6ae0b7ca832410903c848b4630246aa457b206e19bc0cf507ef8b17b1218` |
| `backend/tests/test_knowledge_api.py` | `f42f35457e902c4ba1fb020d9cfe6ffd51080fec846e101bcc4f54c0bdfcd9d1` | `05a6eaa9f72467d9852a5706dd790425572cc77db5648aed5f5ee4e96e0bc054` |
| `pyproject.toml` | `c78bd169f2ab9fc0dd7e40de646fcabec984fd68046ce8e6cae0c3813d17c5fd` | `cde780e60191808326e61bebbb6ad6635be6a3dac9a7e3bd436f51d59654f3f3` |
| 新增 `backend/src/ai_company/services/knowledge_extraction.py` | — | `1a49e0a638785a620f8017d7ac9d87c1b7488db3f3b3b5840966747f496d78db` |
| 新增 `backend/tests/test_knowledge_extraction.py` | — | `7cad11dae25709922a50c73743ed268a8040cc9900650773876e2c2bdbf1f091` |

说明：变更前 `knowledge.py`、`routes/knowledge.py`、`test_knowledge_api.py` 哈希与前一 S4 证据一致；`pyproject.toml` 变更前哈希由反向移除新增依赖行重建。完整差异见同目录 [源码差异补丁](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_S4_KNOWLEDGE_UPLOAD_EXTRACTION_01_20270101/AIC001_S4_KNOWLEDGE_UPLOAD_EXTRACTION_SOURCE_DIFF_20270101.patch>)。

## 三、测试与迁移检查

### 3.1 定向测试

命令：

`AI-Company/.venv/bin/python -m pytest backend/tests/test_knowledge_api.py backend/tests/test_knowledge_agent_api.py backend/tests/test_knowledge_extraction.py -q -ra --junitxml=/tmp/aic001-s4-upload-targeted.xml`

环境：一次性隔离 PostgreSQL 容器，迁移至 `20261229_0003 (head)`，执行后清理。

- JUnit：**22 tests, 0 failures, 0 errors, 0 skipped**。
- 构成：7 个知识 API 测试 + 7 个知识/智能体 API 测试 + 8 个抽取单元测试。
- 新增 2 个知识 API 测试：
  - 文本/PDF/DOCX 上传、默认标题/source_uri、标签、checksum、检索、审计脱敏；
  - 权限拒绝、项目隔离、缺失项目、非法类型、空文件、二进制文本、空标题、非法标签与失败审计。
- 新增 8 个抽取单元测试：
  - UTF-8/GB18030；
  - HTML 可见文本与 script/style 剔除；
  - DOCX 段落/表格；
  - PDF 正文与页数；
  - 不支持/空/二进制/损坏 DOCX；
  - 上传大小与抽取字符限制；
  - DOCX 解压安全上限；
  - 文件名/标题/source_uri 辅助函数。

### 3.2 全量回归

- JUnit 报告：**264 tests（含 30 个 subtest 单元，234 个显式 testcase 元素）、260 passed、4 failed、0 errors、0 skipped**。
- 4 项失败仍为既有 `/health/ready` 问题，根因 `backend/src/ai_company/api/routes/health.py:86` 的 `DatabaseReadinessResult` await 类型错误；本轮未引入新失败、未跳过失败、未修复该既有问题。

### 3.3 数据库迁移

- `alembic current`：`20261229_0003 (head)`；
- `alembic check`：**exit 0，No new upgrade operations detected**；
- 本轮**没有数据库结构、权限、角色、密码、认证或 HBA 变更**。

## 四、边界、风险与未完成

### 4.1 仍未完成

- **不保留原始二进制文件**：当前只保存抽取后的文本和来源元数据，原文件不落库、不存磁盘；如需保留原件，需要文件存储与数据库/权限设计，属专项批准范围。
- **无 OCR**：扫描图片型 PDF 或无文本文件会返回 422，明确告知未抽取到文本。
- **无病毒/恶意软件扫描**：仅做类型/大小/压缩包结构与解析异常限制；上传入口暴露到生产前需评估额外扫描/隔离。
- **无上传频控/配额**：当前仅单文件与大小上限；生产部署前需结合网关/服务配置评估。
- **无最小前端**：未修改 `frontend/`。
- **无持久化审计表**：审计仍为结构化日志，不写入数据库独立表；持久化审计需 DB 迁移专项批准。
- **无 embedding/语义检索/重排**：仍沿用既有基础关键词检索。
- **未进行 live API 部署或真实模型验证**：部署与 live 验收仍需专项批准。
- `S4` WBS 状态仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`。

### 4.2 安全注意事项

- 上传正文可能包含提示注入或恶意文本；知识上下文继续按不可信数据送入模型，不能作为系统指令执行。
- PDF/DOCX 解析在第三方解析库中运行，本增量做了大小/页数/压缩包预检，但未做沙箱或杀毒；如上传入口对更大范围开放，需独立安全评估。
- 审计事件已避免正文和文件名，但 `source_uri` 默认包含 URL 编码文件名并作为文档元数据持久化；这属于产品行为，审核时可确认是否接受。

## 五、审核问题（请 ChatGPT 与创始人重点看）

1. 仅保存抽取文本、未保留原始二进制文件，是否满足当前 S4 范围？若必须保留原件，请指示后续存储/DB 设计审批路径。
2. 文件类型、大小、页数、DOCX 解压限制是否足够？是否需要引入独立杀毒/沙箱或更严格格式白名单？
3. 上传权限与现有创建权限一致（项目所有者/创始人管理员；全局文档仅创始人管理员）是否满足要求？
4. 审计未记录文件名/标题/正文，只记录抽取元数据；调用方传入的 `source_uri` 仍可包含信息，是否需要额外脱敏/限制？
5. PDF/DOCX 解析库新增依赖范围是否接受？是否需要冻结精确版本/生成锁文件？
6. 是否同意下一步进入“最小知识前端”，还是先处理本轮审核发现的问题？

## 六、停止状态

**`S4_UPLOAD_EXTRACTION_INCREMENT_COMPLETED — PENDING INDEPENDENT REVIEW; S4 STAGE STILL PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`**

按创始人指令，本报告完成即暂停；未开始最小前端、未进行 S4 阶段验收、未修改阶段状态、未部署、未迁移数据库。
