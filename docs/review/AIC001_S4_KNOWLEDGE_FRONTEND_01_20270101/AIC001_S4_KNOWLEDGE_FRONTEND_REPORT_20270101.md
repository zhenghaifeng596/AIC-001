# AIC-001｜S4 最小知识库前端增量报告

- 报告 ID：`AIC001-S4-KNOWLEDGE-FRONTEND-REPORT-20270101`
- 日期：2027-01-01（Asia/Shanghai）/ 构建与测试记录跨至 2027-01-02 00:02（Asia/Shanghai）
- 工作方向：S4 知识库（S4-first）
- 当前状态：**S4_KNOWLEDGE_FRONTEND_INCREMENT_COMPLETED — PENDING INDEPENDENT REVIEW**
- 性质：增量实施与测试报告；不是 S4 阶段最终验收。

## 一、已完成内容

前端已从阶段 1 占位页升级为可用的**最小知识库工作区**，复用现有后端认证和知识文档 API，不修改后端权限模型、数据库或服务配置。

### 1.1 已实现功能

1. **登录/退出**
   - 使用 `/api/v1/auth/login` 登录；
   - `/api/v1/auth/me` 恢复会话；
   - access token 仅保存在 `sessionStorage`（关闭标签页清除），不保存密码；
   - 页面不提供“创建创始人账号”或权限绕过入口。
2. **知识文档浏览与检索**
   - 授权范围内的文档列表、关键词检索；
   - 可选项目 UUID 过滤；
   - 检索结果展示相关度与 `match_excerpt`；
   - 分页（每页 20 条）。
3. **文档详情**
   - 标题、标签、摘要、正文、项目、版本/状态、MIME、来源、上传者、更新时间、内容 SHA256；
   - 正文使用 React 文本节点渲染，不使用 `dangerouslySetInnerHTML`。
4. **新建文本知识文档**
   - 标题、正文、项目 UUID（可选）、标签、MIME（text/plain / text/markdown）。
5. **上传文件并抽取正文**
   - 支持 `.txt/.md/.markdown/.csv/.tsv/.json/.log/.yaml/.yml/.xml/.html/.htm/.pdf/.docx`；
   - 表单包含文件、可选标题、项目 UUID、标签、来源 URI；
   - 不做前端本地抽取，完全复用后端白名单/资源限制/权限校验/审计；
   - 明确提示最大 10 MiB、仅保存抽取文本与元数据，不保留原始二进制文件。
6. **编辑与归档**
   - 编辑标题、正文、摘要、标签；
   - 归档前浏览器确认；归档后从普通列表移除并清空当前详情。
7. **错误处理**
   - 展示登录、列表、详情、创建、上传、编辑、归档的 API 错误；
   - 兼容字符串、Pydantic 校验数组和 `{message}` 错误结构；
   - 加载/空状态/禁用按钮状态明确。

### 1.2 前端与后端契约

- API 基础地址：`VITE_API_BASE_URL`，未设置时使用同源 `/api/v1`；
- 开发服务器：`vite.config.ts` 将 `/api` 代理到 `http://127.0.0.1:8000`，**未修改后端 CORS 配置**；
- 所有权限判断仍由后端执行；成员项目/全局文档权限不足时界面展示后端 403；
- 没有新增前端依赖，没有新增后端 API。

## 二、代码文件变更

| 文件 | 变更类型 | 当前 SHA256 |
|---|---|---|
| `frontend/src/App.tsx` | 修改 | `bac74cd7f0dbf23e6db1f64f3dffbd6bed3452ccd898fd829fc380070ec8001f` |
| `frontend/src/App.css` | 修改 | `06a7f62171216b46f0180d20e234a6daaad5795b677d669502df4498640547b5` |
| `frontend/src/appStatus.ts` | 修改 | `97468f655de2f1821204e0b736fabf07f68cabda77522f1754b38b6af3104a27` |
| `frontend/src/appStatus.test.ts` | 修改 | `94f15eb15215c9f94995147fc076bd80204cf37d0c116972c0fab49afcfd7cf2` |
| `frontend/src/knowledge.ts` | 新增 | `1afe811813640467baed6323f7e599604da094bab256bd924af588b3d02cfea4` |
| `frontend/src/knowledgeApi.ts` | 新增 | `b90b555a895419cd0907aa641e020ab899381f33cc36f225ed6b3041e4a8d28d` |
| `frontend/src/KnowledgeWorkspace.tsx` | 新增 | `2ee9fa557d90897b777d971573916391392c681b1ab8fdce2c3dc7f490fd1281` |
| `frontend/src/knowledge.test.ts` | 新增 | `df90ab3ea4ec40f8630508f34ead1fe7c8a7f6a90c9ff9d7129f4d71da65f960` |
| `frontend/vite.config.ts` | 修改 | `a10d3ea2ef02a9fe6164579adf7cd2b372950edf6be513edbb1c6a41f76994cc` |
| `frontend/README.md` | 修改 | `478646553071a7a449b8725ae2403f7fb90637e22f5d4bb24d7ff3c2e085a991` |

完整差异见 [前端源码差异补丁](./AIC001_S4_KNOWLEDGE_FRONTEND_SOURCE_DIFF_20270101.patch)；当前源码只读快照在 `source_snapshot/`。


## 三、验证结果

| 检查 | 命令 | 结果 |
|---|---|---|
| Oxlint | `npm run lint` | **exit 0，0 errors，3 advisory warnings**（React effect 内同步 setState 提示，位于列表/详情加载 effect） |
| TypeScript | `npm run typecheck` | **exit 0** |
| Vitest | `npm test -- --reporter=junit --outputFile=...` | **6 tests，0 failures，0 errors**（2 个应用状态测试 + 4 个知识辅助逻辑测试） |
| 生产构建 | `npm run build` | **exit 0**；`tsc -b && vite build` 成功，21 个模块转换 |

新增前端测试覆盖：

- 中英文逗号标签解析与去重；
- API 字符串/数组/对象错误格式化；
- 日期与短 ID 格式化；
- 上传表单构造：不伪造来源 URI，空字段不发送，标签重复传递。

**未执行真实浏览器视觉/E2E 测试**：本环境没有可用浏览器自动化访问，后端集成测试与前端构建/单元检查已执行；视觉交互和跨浏览器表现留给独立审查/后续受控前端验证。未因本次前端改动重复执行后端 S4 测试。

### 3.1 Oxlint 提示说明

3 条 warning 均为 `react(set-state-in-effect)` 提示，不是错误，未影响 TypeScript、Vitest 或生产构建。它们来自列表/详情异步加载 effect 中的 loading/error 状态初始化；功能已验证，未为了消除提示进行无关重构。

## 四、安全与边界

- 不新增后端 CORS、认证、角色、数据库、服务或部署配置；
- 不保存密码到 storage；token 使用 `sessionStorage`；
- 正文以文本节点显示，不渲染 HTML；
- 上传/抽取/来源 URI/权限/审计安全边界继续由后端执行；
- 不新增依赖、不引入付费服务、不修改生产环境；
- 前端权限不足/错误由后端返回，前端不做权限降级或绕过；
- 未修改 R4 交付、既有待审证据或历史提交。

## 五、未完成/限制

- 无真实浏览器 E2E/截图证据（环境限制）；
- 项目列表 API 尚未提供，项目过滤/归属通过手动填写项目 UUID；
- 无任务、审批、用户管理、自动化工作流、业务部门、管理后台界面；
- 无前端视觉回归测试框架；
- 无后端 CORS 变更；生产需要同源反向代理或由部署方案统一处理；
- S4 阶段仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，尚需正式 S4 验收证据、独立审查、创始人验收；持久化 DB 审计、live 部署仍需专项批准。

## 六、复审建议

请独立审查重点检查：

1. 最小知识工作区是否覆盖知识列表/检索/详情/上传/创建/编辑/归档的预期使用路径；
2. 登录 token 仅存 `sessionStorage`、不提供 bootstrap 是否满足当前安全边界；
3. 错误提示是否可能泄露内部信息；
4. 项目 UUID 手动输入是否可接受为当前最小实现，还是应在后续项目 API 中补齐选择器；
5. 前端与后端权限/审计边界是否保持清晰；
6. 下一阶段 S4 正式验收是否需要补充真实浏览器 E2E 或受控部署验证。
