# V3.1 技术中心升级 · 第 3 步：FastAPI 后端和任务管理报告

- 项目：AIC-001
- 日期：2026-12-23（Asia/Shanghai）
- 状态：**原第 3 步已实现并曾用户验收；2026-12-23 按负责人指令补充审查，修复输入边界/NaN 422 缺陷并新增测试，已完成本地补审、等待 ChatGPT 独立审查与负责人批准。本报告保留原第 3 步交付证据，补充交付见 [STEP_03_TEXT_HANDOFF](review/STEP_03_TEXT_HANDOFF.md) 与 [STEP_03_AUDIT](review/STEP_03_AUDIT.md)。**
- 前置：用户已确认第 2 步验收通过；本轮不调用真实模型/媒体 API，不采购服务，不部署云端。

## 一、本步实际交付

新增媒体后端路由 `/api/v1/media`（共 **13 个新路径、16 个操作**；OpenAPI 从 16/19 增至 **29/35**），沿用现有 JWT、用户角色、Session、Task 编号和 TaskLog：

### 项目与版本 API

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | `/media/projects` | 创建媒体项目 + 初始 `draft` 版本 `v1`（项目号自动 `MEDIA-YYYYMMDD-NNNN`）；可关联可访问的来源 Task |
| GET | `/media/projects` | 分页列表；founder/admin 全部，其他用户只看自己拥有的媒体项目 |
| GET | `/media/projects/{project_id}` | 项目详情 + 当前版本 |
| GET | `/media/projects/{project_id}/versions` | 版本历史（倒序） |
| POST | `/media/projects/{project_id}/versions` | 新建 `draft` 版本；父版本=旧 current；旧 current 取消；旧 pending/approved 审批自动失效；hash 重新计算 |
| GET | `/media/versions/{version_id}` | 版本详情（通过所属项目权限检查） |

- 项目创建时 `owner_id`、`created_by_id` 为当前用户；非 owner 非特权用户读/写都会被 403 拒绝。
- `manifest` 限制为可规范化的 JSON object（≤1,000,000 字节）；`manifest_sha256` 由服务端按 `sort_keys + 紧凑分隔符 + UTF-8` 计算，与 Mock 契约一致。
- 创建新版本时锁定项目行再分配 `version_no`；用数据库唯一部分索引保证每项目仅一个 current。旧 pending/approved 审批设为 `revoked`（写 `revoked_at`），保留历史。
- 本轮没有审批 API/审批 UI（第 5 步）；测试通过数据库行验证自动撤销，不宣称审批功能已完成。

### 工作流运行与任务管理 API

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | `/media/workflow-runs` | 创建 WF-MEDIA-01..14 运行（默认使用当前版本），自动关联新建 Task + TaskLog；幂等键重复同输入返回同一运行（200） |
| GET | `/media/workflow-runs` | 列表与筛选：workflow_code、project_id、version_id、status、分页；非特权只看自己项目 |
| GET | `/media/workflow-runs/{run_id}` | 运行详情 |
| GET | `/media/workflow-runs/{run_id}/logs` | 关联 Task 的 TaskLog 列表 |
| POST | `/media/workflow-runs/{run_id}/start` | queued → running；attempt_count +1；关联 Task→running |
| POST | `/media/workflow-runs/{run_id}/complete` | running → succeeded；写 output_summary/cost_usd；关联 Task→completed |
| POST | `/media/workflow-runs/{run_id}/fail` | running → failed；写错误；关联 Task→failed |
| POST | `/media/workflow-runs/{run_id}/timeout` | running → timed_out（error_code=workflow_timeout）；关联 Task→failed |
| POST | `/media/workflow-runs/{run_id}/cancel` | queued/running → cancelled；关联 Task→cancelled |
| POST | `/media/workflow-runs/{run_id}/retry` | failed/timed_out → queued（受 max_retries 限制）；关联 Task→pending |

状态机约束：

```text
queued → running → succeeded
                  ├→ failed ──(retry 限额内)→ queued
                  ├→ timed_out ──(retry 限额内)→ queued
                  └→ cancelled
queued → cancelled
succeeded/cancelled 为终态；非法转换返回 409
```

- 运行创建会给每条 run 自动创建一个 `tasks` 行（编号 `TASK-YYYYMMDD-NNNN`）并写 `media.workflow_run.created` 日志；每次状态转换同步 Task 状态并写对应 TaskLog。
- 创建幂等键相同但输入不同返回 409；重复创建不重复建 Task；调用方只能访问自己有权限项目的 run。
- `attempt_count` 在 start 时累加；`max_retries=1` 时最多初始尝试 + 1 次重试，超过后 retry 返回 409。
- 本步只实现 **任务生命周期/状态管理**。14 条工作流背后的真实媒体生成、质量审核、发布、成本扣减等尚未执行，不能因 run 能标记 succeeded 就称媒体能力通过。

## 二、新增/修改文件

- 新增 `backend/src/ai_company/schemas/media.py`：Pydantic 请求/响应模型、工作流码与运行时状态 Literal、manifest 验证。
- 新增 `backend/src/ai_company/services/media.py`：项目编号、manifest SHA-256、版本创建/审批失效、工作流运行状态机、Task/TaskLog 同步。
- 新增 `backend/src/ai_company/api/routes/media.py`：13 路径/16 操作。
- 修改 `backend/src/ai_company/api/router.py`：注册 media 路由。
- 新增 `backend/tests/test_media_api.py`：7 项真实 PostgreSQL API 集成测试。
- 修改状态/数据库/API 文档与证据；没有修改旧 15 张表、旧 API 或旧测试语义。

## 三、测试类型与结果

### 实际执行

```text
.venv/bin/ruff format backend/src/ai_company/... backend/tests/test_media_api.py
.venv/bin/ruff check ...
scripts/check.sh
scripts/run_database_checks.sh
```

- 静态代码检查：Ruff 通过；`scripts/check.sh` 94 files formatted、前端 oxlint 0/typecheck/2 Vitest/Vite build 通过。
- 无数据库：**50 passed, 44 skipped, 30 subtests passed in 1.66s**（7 项新媒体 API 集成测试按环境跳过）。
- 真实 PostgreSQL 18.7 全套：**94 passed, 30 subtests passed in 7.59s**（比第 2 步的 87 增加 7 项媒体 API 测试）。
- 迁移闭环：`alembic check` 无漂移；`downgrade base` 后业务表 0、枚举 0；再次升级成功；临时容器已清理。
- Mock：原 10 项 + 安全 12 项仍全部通过。
- 真实模型/媒体 API 调用：**0**；购买/充值：**0**；云部署：**0**。

### 7 项新 API 集成测试

1. 创建项目/初始版本、列表/详情、非 owner 403、无认证 401、成员项目隔离。
2. 新版本自动：旧 current=false、父版本正确、旧 pending+approved 审批全部 revoked、版本历史排序。
3. manifest hash 规范化（键顺序不同 hash 相同）、deadline 必须带时区、来源 Task 不存在 404、非法 workflow code 422。
4. 创建 run 自动 Task/TaskLog、幂等重复返回同一 run（200）、同 key 不同输入 409、列表过滤、日志读取、非 owner 403。
5. 成功生命周期：start → complete → succeeded，attempt_count/时间/成本/output_summary 与 Task 状态同步；重复 start、完成后 retry 均 409。
6. 失败/重试：fail → retry → 第二次 fail → 超过 max_retries 的 retry 409；timeout 与 cancel 的状态及 Task 状态。
7. 错误版本归属 409、queued 直接 complete 409、fail 缺请求体 422、不存在 run 404。

### 发现并修复

- 首次测试有 7 项在 `_bootstrap` 阶段失败：测试邮箱用了 Pydantic EmailStr 不接受的保留域 `example.test`。已改为 `example.com` 后重跑，94 项全部通过。该问题属于测试数据问题，未通过/未记入前未宣称通过。
- 无代码数据库迁移变化（仍 `20261223_0002`）；无真实外部调用。

## 四、尚未完成 / 本轮边界

- 第 4 步工具权限网关：身份+AgentTool 授权、沙箱/网络隔离、工具审计持久写入；本轮 `tool_executions` 表仍无服务写入。
- 第 5 步人工审批后台/审批 API；本轮只在测试中直接写审批行验证自动撤销，未提供审批接口。
- 第 6 步 n8n，第 7–9 步 Provider/FFmpeg/对象存储，第 10 步系统集成。
- 未实现实际媒体生成/发布、成本台账写入、质量审核；workflow run 的 succeeded 仅表示人工/管理接口标记的状态，不代表媒体生产成功。
- 无审批触发器；新版本撤销在服务层事务中实现并有 API 测试。并发竞争靠项目行锁/数据库唯一约束。
- 未调用真实模型/媒体 API、未采购服务、未部署云端。

## 五、下一步

**用户已确认第 3 步验收通过**，后续按顺序进入 **第 4 步：工具权限网关**（见 [第 4 步报告](V3_TECH_CENTER_STEP4_REPORT.md)），仍受不采购/不调用真实 API 约束。

证据：[tech_center_step3_evidence.json](../logs/v3_architecture/tech_center_step3_evidence.json)
