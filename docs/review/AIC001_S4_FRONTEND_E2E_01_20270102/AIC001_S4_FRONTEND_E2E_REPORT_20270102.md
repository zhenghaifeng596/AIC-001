# AIC-001｜S4 最小知识前端与端到端缺口测试报告

- 报告 ID：`AIC001-S4-FRONTEND-E2E-REPORT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 工作方向：S4 知识库（S4-first）
- 当前状态：**S4_FRONTEND_E2E_GAP_TESTS_COMPLETED — PENDING INDEPENDENT REVIEW**
- 性质：增量实施/测试补充报告；不是 S4 阶段最终验收。

## 一、本轮范围

本包补充并复核最小知识前端与后端知识 API 的端到端缺口测试，覆盖：

1. 前端 API 客户端到真实知识 API；
2. 文件上传 → 正文抽取/持久化 → 检索 → 模型知识引用四阶段链路；
3. 用户权限、错误响应、归档/检索一致性、`source_uri` 安全边界。

最小前端 UI 实现报告见前一提交中的：

[S4 最小知识库前端增量报告](../AIC001_S4_KNOWLEDGE_FRONTEND_01_20270101/AIC001_S4_KNOWLEDGE_FRONTEND_REPORT_20270101.md)

本包不修改 UI 生产代码，只新增端到端测试与 Vite 环境类型声明。

## 二、端到端测试

### 2.1 后端：上传文件 → 检索 → 四阶段模型引用

新增测试：

`backend/tests/test_knowledge_agent_api.py::test_uploaded_file_flows_to_search_and_cited_agent_chain`

实际执行链路：

1. 创始人通过 `POST /api/v1/knowledge/docs/upload` 上传文本文件并抽取正文；
2. 成员通过 `GET /api/v1/knowledge/search` 检索并命中该文档；
3. 成员创建带 `knowledge_query` 的根任务；
4. AI 总经理规划 → 专业智能体执行 → AI 总经理汇总 → 质量审核；
5. 四个阶段均返回引用已上传文档 ID 和逐字引文；
6. 断言阶段级 `model_knowledge_citations`、TaskLog `knowledge.model_citations_verified`、任务 `knowledge_doc_ids` 和服务侧 `knowledge_citations`。

测试结果：**1 passed，0 failures，0 errors**。

### 2.2 前端 API 客户端 → 真实知识 API

新增测试：

`frontend/src/knowledge.e2e.test.ts`

测试使用临时隔离 PostgreSQL + 临时 uvicorn 后端（未触碰生产服务/生产数据库），通过前端 API 客户端实际执行：

1. 创始人登录、`/auth/me`；
2. 创建文本文档；
3. 上传文件并抽取正文，验证默认 `source_uri` 为 `upload://sha256/<content hash>` 且不含原文件名；
4. 列表、检索、详情；
5. 编辑标题/正文/摘要/标签，版本递增；
6. 归档，检索不再返回；
7. 非法扩展名上传返回 415；
8. 含 userinfo 的 source_uri 返回 422；
9. 创建普通成员，成员可读全局文档，但不能创建全局文档（403）；
10. 错误信息由前端 API 客户端格式化为可读文本。

测试结果：**1 passed，0 failures，0 errors**。

## 三、最终前端检查结果

| 检查 | 结果 |
|---|---|
| Oxlint | exit 0，0 errors，3 advisory warnings（effect 内同步 setState 提示） |
| TypeScript | `tsc -b --pretty false` 通过 |
| 默认 Vitest | 7 tests，6 passed，1 skipped（无 E2E 服务环境时跳过条件 E2E） |
| 前端 API E2E | 1 passed |
| 后端 E2E | 1 passed |
| Vite 生产构建 | `tsc -b && vite build` 成功，21 个模块 |

没有重复执行此前已通过的 39 项引用测试和 22 项 source_uri 修复回归测试；这是对新增端到端链路的补充验证。

## 四、变更文件与哈希

| 文件 | 类型 | 当前 SHA256 |
|---|---|---|
| `backend/tests/test_knowledge_agent_api.py` | 增加一个端到端测试 | 见本包 `source_snapshot/` 与 `AIC001_S4_FRONTEND_E2E_EVIDENCE_20270102.json` |
| `frontend/src/knowledge.e2e.test.ts` | 新增条件 E2E 测试 | 见同上 |
| `frontend/src/vite-env.d.ts` | 新增 Vite 环境变量类型 | 见同上 |

完整差异：

- `AIC001_S4_FRONTEND_E2E_BACKEND_TEST_DIFF_20270102.patch`
- `AIC001_S4_FRONTEND_E2E_FRONTEND_TEST_DIFF_20270102.patch`

## 五、安全与边界

- 未修改后端生产代码、API、权限模型、数据库、CORS、认证或部署；
- 未触碰生产服务/生产数据库；临时测试服务和临时 PostgreSQL 均在测试后关闭/删除；
- 未新增前端依赖、付费服务或外部基础设施；
- 前端 token 仍仅保存在 `sessionStorage`，未保存密码；
- 未请求或打印真实生产凭证；测试使用的 JWT/密钥均为临时测试值；
- 未修改 R4 交付、既有待审分支或历史提交。

## 六、未完成/限制

- 未执行真实浏览器视觉/E2E（本环境无浏览器自动化访问；API 客户端 E2E 已执行）；
- 项目 UUID 仍需手动输入（当前无项目列表 API）；
- S4 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，尚未完成正式 S4 验收材料、独立审查与创始人验收；
- 持久化 DB 审计表（若需要）、生产部署仍需专项批准。

## 七、审查重点

请 ChatGPT/创始人重点确认：

1. 后端上传→检索→四阶段引用链路覆盖是否足够；
2. 前端 API E2E 是否覆盖最小管理功能的关键路径与错误路径；
3. 权限隔离中“成员可读全局文档但不可创建全局文档”的预期是否符合现有权限模型；
4. 无浏览器视觉 E2E 的当前限制是否可接受，或是否需在 S4 正式验收前补做。
