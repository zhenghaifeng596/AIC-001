# AIC-001｜S4 引用校验与文件上传/正文抽取最终状态

- 记录 ID：`AIC001-S4-CITATIONS-UPLOAD-FINAL-STATUS-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- 性质：增量审查结论落实与必要修正记录；不构成 S4 阶段最终验收。

## 一、S4 模型知识引用校验

- 本轮增量审查结论：**通过**。
- 保留既有 **39/39** 定向测试证据；不重复执行。
- 继续沿用：
  - 授权 `knowledge_context` 文档范围；
  - `knowledge_citations` 文档 ID/逐字引文校验；
  - 四阶段（manager plan/summary、specialist run、quality review）服务端校验、失败路径和 TaskLog；
  - 既有服务侧引用记录。
- **不得宣传为完整语义真实性验证**：逐字匹配只证明引文出现在提供的 `content_excerpt` 中，不证明模型推理或全部结论语义真实。

## 二、S4 文件上传与正文抽取（附条件通过）

### 2.1 已有能力与证据

- `POST /api/v1/knowledge/docs/upload`：multipart 上传；
- 支持文本/HTML/PDF/DOCX 正文抽取；
- 权限复用知识文档创建权限，项目隔离与跨用户读取隔离已有测试；
- 既有 **22/22** 定向测试证据保留。

### 2.2 安全边界评估

| 边界 | 评估与处理 | 状态 |
|---|---|---|
| 文件解析库恶意文件风险 | 不引入杀毒系统/沙箱；依赖白名单扩展名、大小/页数/字符上限、拒绝加密 PDF/损坏 DOCX；解析库版本固定声明 | 当前冻结范围可接受，记录残余风险 |
| PDF/DOCX 资源限制 | 上传上限 10 MiB；抽取 200,000 字符；PDF 最多 200 页；DOCX 最多 2,000 成员、单成员 20 MiB、总解压 50 MiB | 已有防护满足当前范围 |
| `source_uri` 敏感信息风险 | **发现真实缺陷并修复**：默认值不再含原文件名，改为 `upload://sha256/<抽取文本 SHA256>`；创建/更新/上传统一拒绝含用户名/密码（userinfo）的 `source_uri` | 已修复并回归测试 |
| 上传权限/跨用户/项目隔离 | 全局文档仅创始人/管理员；项目文档仅项目所有者或创始人/管理员；已测试其他成员读取 403、搜索 0 命中 | 已验证 |
| 正文/元数据持久化与审计 | 抽取文本、mime、来源、checksum、tags、project、uploaded_by 持久化；审计 action=upload，仅记录长度、checksum、抽取元数据，不记录正文、原文件名、标题、`source_uri` | 已验证 |

### 2.3 本轮必要修正

1. `source_uri` 默认值由 `upload://<原文件名>` 改为 `upload://sha256/<抽取文本 SHA256>`，避免将原文件名写入来源元数据；
2. 统一校验 `source_uri`：存在 `scheme://user:pass@host` 等 userinfo 时返回 422，覆盖创建、上传、更新；
3. 增加/更新测试断言：默认来源 URI 无原文件名、凭据来源 URI 被拒绝、审计不记录 `source_uri`；
4. 不引入新基础设施、付费服务、杀毒系统或沙箱。

### 2.4 源码变更与哈希

| 文件 | 变更前 | 变更后 |
|---|---|---|
| `backend/src/ai_company/schemas/knowledge.py` | `15d91cdebba5085ad5dc76a60633ece29c3b637d21a85e21f5cf98f44b49b294` | `9c1c7593c5f049f82e9571c30ac79e5e59e2c5d9fe2d78a7acd667c3dafd7293` |
| `backend/src/ai_company/services/knowledge_extraction.py` | `1a49e0a638785a620f8017d7ac9d87c1b7488db3f3b3b5840966747f496d78db` | `08c825bffd2413d0e84a4cf18c24a2f90f69738d63a1110d02832889ebd5e74e` |
| `backend/src/ai_company/services/knowledge.py` | `a00c49b29feade1b171bc9dc2607aca53bc4625571cf9f7bc2dcbb56284c9265` | `55f72aeab294a1f76209a4d6de8c3cde31b73f095fa7d4c74094fca6d69a4529` |
| `backend/tests/test_knowledge_api.py` | `05a6eaa9f72467d9852a5706dd790425572cc77db5648aed5f5ee4e96e0bc054` | `5ccdc1cb6e1050de8a37fb93a6d5f28dc2ec8a9ab5533e4e55e90e6f358adca8` |
| `backend/tests/test_knowledge_extraction.py` | `7cad11dae25709922a50c73743ed268a8040cc9900650773876e2c2bdbf1f091` | `0b7f45f8257953628d57e058484bd7a69ce2b7e18f2881d6d6d212c1027338b9` |

完整差异见 [source_uri 修复差异](<./AIC001_FOLLOWUP_SOURCE_URI_FIX_DIFF_20270101.patch>)。

### 2.5 回归测试结果

- 因实际修改了 `source_uri` 相关代码，重新执行相关 **22 项**测试：
  - 7 个知识 API 测试；
  - 7 个知识/智能体 API 测试；
  - 8 个抽取单元测试。
- 结果：**22 tests, 0 failures, 0 errors, 0 skipped**。
- 未重复执行已通过的 39 项引用测试；未无理由重跑无关全量套件；未新增数据库迁移。

## 三、未解决/风险边界（不阻塞当前冻结范围）

- 不保留原始二进制文件；仅持久化抽取文本与元数据；
- 无 OCR；扫描图片型 PDF/无文本文件会被拒绝；
- 无杀毒/沙箱；生产级更广泛开放前需独立安全评估；
- 无上传频控/配额（单文件限制已存在）；生产暴露前需网关/服务评估；
- 无最小知识前端；无持久化数据库审计表（需 DB 迁移专项批准）；无语义检索；
- live API 部署与 S4 阶段最终验收仍未完成。

**S4 增量状态：引用校验通过；文件上传/抽取附条件通过，必要修正完成；S4 阶段仍为 PARTIALLY_IMPLEMENTED_NOT_ACCEPTED。**
