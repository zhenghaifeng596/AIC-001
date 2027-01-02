# V3.1 技术中心升级 · 第 2 步：真实数据库模型和迁移报告

- 项目：AIC-001
- 日期：2026-12-23（Asia/Shanghai）
- 状态：**第 2 步已实现并通过本地隔离 PostgreSQL 测试；用户已于 2026-12-23 验收通过，按顺序进入第 3 步。本报告保留第 2 步交付证据。**
- 前置：用户已确认技术中心第 1 步验收通过；本轮未调用真实 API、未购买服务、未部署云端。

## 一、本步实际交付

- 在 `backend/src/ai_company/db/models.py` 增加 **18 张 V3 表**；原 15 张表和旧字段语义不变。
- 在 `backend/src/ai_company/db/enums.py` 新增 `MediaVersionStatus` 枚举（9 个值）。
- 新增 Alembic 增量迁移：`database/migrations/versions/20261223_0002_v3_media_and_tooling_schema.py`（父版本 `20261223_0001`）。
- 更新元数据测试和真实 PostgreSQL 集成测试；更新数据库文档与状态记录。
- 当前数据库表数：**33 张业务表 + `alembic_version`**，迁移头 **`20261223_0002`**。

### 10 张必需媒体表

`media_projects`、`media_versions`、`media_assets`、`media_generation_jobs`、`media_templates`、`media_brand_profiles`、`media_rights`、`media_reviews`、`media_approvals`、`media_publications`。

### 8 张支撑/审计表

`media_version_assets`、`media_cost_entries`、`media_budget_policies`、`media_budget_reservations`、`media_publish_targets`、`media_workflow_runs`、`media_publication_metrics`、`tool_executions`。

## 二、关键数据库约束（已建）

1. **V3 内容状态**：`media_versions.status` 使用 PostgreSQL 原生枚举 `media_version_status`，精确为 `draft / quality_check / awaiting_approval / revision_required / approved / publishing / published / rejected / publish_failed`。
2. **唯一当前版本**：部分唯一索引 `uq_media_versions_project_current`（`project_id WHERE is_current`）；每个项目最多一个当前版本。
3. **版本号**：`UNIQUE(project_id, version_no)`；`version_no > 0`；`manifest_sha256` 必须 64 位十六进制。
4. **审批唯一性**：部分唯一索引约束同一版本最多一个 pending、最多一个 approved；决定状态（approved/revision_required/rejected）必须同时有 approver_id 与 decided_at；revoked 必须有 revoked_at。
5. **发布防重复**：同一版本/目标只允许一个处于 publishing/published/needs_reconciliation 的发布记录；`idempotency_key` 全局唯一。
6. **生成作业幂等**：`media_generation_jobs.idempotency_key` 唯一；status/kind/cost_category 有 CHECK；成本非负。
7. **预算预占**：`media_budget_reservations` 必须且只能关联 job 或 publication 之一；settled 必须有 actual_usd 与 settled_at；actual 不得超过预占；state 为 held/settled/released。
8. **成本分类**：`media_cost_entries.category` 限定为图片生成、视频生成、配音、语音识别、视频处理、存储、发布接口七类；金额/币种/美元参考分开存。
9. **工作流**：`media_workflow_runs.workflow_code` 校验 `WF-MEDIA-01` 至 `WF-MEDIA-14`；含状态、尝试、重试上限、超时、成本、幂等键；可用 task_id 关联原任务日志。
10. **工具审计**：`tool_executions` 含 agent/task/user/approval 关联、权限决定（allowed/denied）、argv/结果摘要、退出码、耗时、成本；不设计保存密钥字段。
11. **所有新表**均有 UUID `id`、`created_at`、`updated_at`；不把媒体二进制存 PostgreSQL，仅存对象存储 bucket/key 与 SHA-256 等元数据。
12. **索引/外键**已按 V3 数据设计建立（项目、版本、任务、作业、provider job、审批、成本、发布时间、工作流超时等）。

## 三、实际迁移与测试结果

### 迁移闭环（真实 PostgreSQL 18.7）

- `alembic upgrade head`：从空库经 `20261223_0001` 到 **`20261223_0002`** 成功，创建 33 张表。
- `alembic check`：**No new upgrade operations detected**。
- `alembic downgrade base`：**业务表=0、枚举类型=0**。
- 再次 `upgrade head` 和 `check`：成功、无漂移。
- 临时 PostgreSQL 容器由 `scripts/run_database_checks.sh` 创建并在退出时清理；未留下长期运行数据库，未连接云端。

### 测试记录

- 静态检查：Ruff 格式化/检查通过（所有修改文件）。
- 元数据单元测试：`backend/tests/test_database_metadata.py` **8 passed**；确认 33 张表、每表 id/timestamps、`media_version_status` 九值、部分唯一索引和审批 CHECK 名称。
- 真实 PostgreSQL 集成测试：`backend/tests/test_database_integration.py` **10 passed**（其中新增 6 项 V3 测试）。
- 全套数据库脚本：`scripts/run_database_checks.sh` → **87 passed, 30 subtests passed in 6.40s**（含阶段 0–5、工具化与 V3 步骤 1 的回归）。
- 无数据库回归：`scripts/check.sh` → **50 passed, 37 skipped, 30 subtests passed in 1.71s**；Ruff 89 files formatted、前端检查通过。
- 测试类型：静态检查、元数据单元测试、真实数据库本地集成测试；**未执行真实 API 测试、云端部署测试或生产验收测试**。

### 新增 6 项真实 PostgreSQL 集成测试

1. 18 张 V3 表均可写入并读回，含 server default、枚举值、JSONB、外键与关联链。
2. 同一项目第二个 `is_current=true` 版本被部分唯一索引拒绝；非当前版本可创建。
3. 同一版本第二个 pending 审批、第二个 approved 审批被拒；approved 缺 approver/decided_at 被 CHECK 拒绝。
4. 同版本/目标第二个 active 发布被部分唯一索引拒绝；重复 job idempotency 被拒；failed 发布可保留。
5. 预算预占无 job/无 publication 被 CHECK 拒绝；关联 job 的合法预占可创建。
6. 非法 `WF-MEDIA-15` 工作流码被检查拒绝；`WF-MEDIA-14` 可创建；非法工具权限决定被 CHECK 拒绝。

## 四、发现问题与修复

- Alembic 自动生成的 downgrade 没有删除新枚举 `media_version_status`：第一次降级后业务表为 0 但枚举残留 1 个。**已修正迁移**在 downgrade 末尾执行 `DROP TYPE IF EXISTS media_version_status`，再跑升级/降级/再升级全部成功，最终零残留。
- 自动生成的迁移有长行/导入顺序不符合 Ruff；已格式化为等价约束，迁移语义未变，测试仍通过。
- 为避免 `media_generation_jobs` 与 `media_assets` 循环外键，作业输出通过 `media_assets.source_job_id` 关联；`output_asset_ids` JSONB 仅为辅助指针。此项与设计稿的差异已回写数据库设计记录。

## 五、未完成 / 不在本步（不得更早进入）

- 没有 FastAPI 媒体/任务接口（第 3 步）。
- 没有工具权限网关/身份授权/持久化审计写入（第 4 步）；`tool_executions` 表已建但尚无服务写入。
- 没有人工审批后台/API（第 5 步）、n8n（第 6 步）、媒体 Provider/FFmpeg/对象存储实现（第 7–9 步）。
- 没有自动撤销旧审批的触发器/业务事务；数据库约束已就绪，V3 新版本自动失效、发布前 hash/current 校验仍需服务层实现。 
- 没有技术中心五角色数据库种子，也没有媒体默认模板/品牌种子；这些属于后续业务实现范围。
- 未执行真实媒体生成/发布，未购买云资源。

## 六、证据与下一步

- 代码：`backend/src/ai_company/db/models.py`、`backend/src/ai_company/db/enums.py`、迁移 `database/migrations/versions/20261223_0002_v3_media_and_tooling_schema.py`。
- 测试：`backend/tests/test_database_metadata.py`、`backend/tests/test_database_integration.py`。
- 证据：`logs/v3_architecture/tech_center_step2_evidence.json`。
- **用户已确认第 2 步验收通过**，后续按顺序进入 **第 3 步 FastAPI 后端和任务管理**（见 [第 3 步报告](V3_TECH_CENTER_STEP3_REPORT.md)）。本轮不调用真实 API、不购买服务、不正式部署。
