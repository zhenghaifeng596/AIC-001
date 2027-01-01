# 最小知识库前端

本目录是 AI-COMPANY 的 React + TypeScript 前端。本轮已接入 **S4 最小知识库工作区**：

- 使用已有账号登录（`/api/v1/auth/login`），令牌仅保存在 `sessionStorage`；
- 列出授权范围内的知识文档、关键词检索、项目 UUID 过滤；
- 查看文档详情、正文、标签、来源、版本、校验和与时间；
- 新建文本知识文档、上传并抽取文本/HTML/PDF/DOCX、编辑标题/正文/摘要/标签、归档；
- 401/403/404/413/415/422 等错误在界面上直接显示；
- 不创建创始人、不绕过权限、不提供用户管理界面。

当前仍是 S4 阶段的**增量前端**，不代表 S4 已通过独立审查或创始人验收；任务、审批、自动化工作流、业务部门、管理后台等页面尚未实现。

- 框架：React 19 + TypeScript 7
- 构建：Vite 8
- Lint：Oxlint
- 测试：Vitest

## 常用命令

在项目根目录执行（或用 `source scripts/dev-env.sh` 激活环境）：

```zsh
cd frontend
npm run dev
npm run lint
npm run typecheck
npm test
npm run build
```

开发服务器将 `/api` 代理到 `http://127.0.0.1:8000`。生产构建默认使用同源 `/api/v1`；可通过 `VITE_API_BASE_URL` 指定其他 API 基础地址。

当前最小工作区不引入新前端依赖，不修改后端权限模型或数据库结构。
