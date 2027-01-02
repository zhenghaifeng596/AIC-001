# AIC-001｜技术中心 T2 `ApprovalService.consume()` 事务边界修复报告

- 报告 ID：`AIC001-TECH-CENTER-T2-APPROVAL-CONSUME-FIX-REPORT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T2_APPROVAL_CONSUME_FIX_SUBMITTED_FOR_REVIEW — T2_NOT_ACCEPTED — T3/T4_NOT_STARTED — S5_PAUSED**
- 性质：T2 独立审查问题修复交付；不是 T2 正式验收，不改变原 T2 实施提交或历史 RT-01/RT-02 证据。
- 依据：ChatGPT 对 T2 交付包的独立审查结论（总体实施与真实 E2E 证据通过；`ApprovalService.consume()` 事务边界问题需修复，T2 正式验收暂缓）及创始人本次修复指令。
- 父 T2 分支：`tech-center-t2-implementation-20270102`，提交 `bd506a6eaf7137c2a07b6c78a419783a1f2db859`。
- 修复分支：`tech-center-t2-approval-consume-fix-20270102`。
- 修复提交：`037768141a8c2f74091f32137b1f59db09179c13`。
- 交付索引：[源码差异](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_SOURCE_DIFF_20270102.diff)、[源码清单](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_SOURCE_MANIFEST_20270102.json)、[审批专项 JUnit](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_APPROVAL_JUNIT_20270102.xml)、[审批专项日志](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_APPROVAL_TEST_LOG_20270102.txt)、[完整回归 JUnit](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_REGRESSION_JUNIT_20270102.xml)、[完整回归日志](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_REGRESSION_TEST_LOG_20270102.txt)、[机器证据](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_EVIDENCE_20270102.json)、[SHA256SUMS](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_SHA256SUMS_20270102.txt)。
- 原 T2 交付包仍见 [T2 实施与测试报告](../AIC001_TECH_CENTER_T2_IMPLEMENTATION_01_20270102/AIC001_TECH_CENTER_T2_IMPLEMENTATION_AND_TEST_REPORT_20270102.md) 与 [T2 验收申请](../AIC001_TECH_CENTER_T2_IMPLEMENTATION_01_20270102/AIC001_TECH_CENTER_T2_ACCEPTANCE_APPLICATION_20270102.md)；本次修复不修改这些文件及 RT-01/RT-02 历史证据。

## 一、问题原因

修复前的 `ApprovalService.consume()` 在把 `approval.payload` 标记为已消费、写入 `approval.consumed` TaskLog 后执行 `self.db.commit()`，随后再 `refresh()` 并返回。这与该方法自身要求的“审批消费和受保护操作处于同一个事务”不一致：

1. 消费标记和审计日志在受保护操作执行之前就已经提交；如果后续受保护操作失败，调用方回滚也无法撤销消费，审批不能重试。
2. `consume()` 调用的 `_load_for_action()` 在审批过期路径上还会执行 `self.db.commit()`；因此即使最终因过时而抛出 `ApprovalConflict`，`consume()` 仍可能提前提交调用方事务。
3. 调用方无法把“审批消费＋审批消费 TaskLog＋受保护操作结果”作为一个原子事务统一提交或回滚。

原 `consume()` 的 docstring 已写明应由受保护操作在同一事务中调用，但实现中的提交行为与之矛盾。修复前的具体代码见[源码差异](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_SOURCE_DIFF_20270102.diff)中 `approvals.py` 的 `-` 行。

## 二、修复说明

只修改 `backend/src/ai_company/services/approvals.py` 及审批测试，未新增数据库表、字段、迁移、路由、工具、生产受保护操作或 T3/T4 能力。

1. `consume()` 删除内部 `self.db.commit()`、`refresh()`；在写入消费标记与 TaskLog 后只执行 `self.db.flush()`，不提交、不回滚、不结束调用方事务。
2. `consume()` 的 docstring 明确：调用方只有在受保护操作成功后提交，失败时回滚整个事务（含消费标记及其 TaskLog）。
3. `_load_for_action()` 增加 `commit_on_expired: bool = True` 参数，默认值保持 `get/list/decide/withdraw` 的既有过期提交行为；`consume()` 传入 `commit_on_expired=False`，使 `consume()` 的过期路径也不自行提交。
4. 保留既有约束：审批人/访问权限、`approval.task_id`/任务绑定、`operation_type`、payload SHA256、审批人必须是 founder/admin、任务必须 `awaiting_approval`、审批必须 `approved` 且未消费、过期/撤回/拒绝冲突、`SELECT ... FOR UPDATE` 与 `populate_existing` 并发锁语义。
5. 原有数据库结构与约束不变；未新增迁移（head 仍为 `20261229_0003`）。

### 修改文件清单

| 文件 | 状态 | 内容 |
|---|---|---|
| `backend/src/ai_company/services/approvals.py` | 修改 | `consume()` 不再提交；`_load_for_action()` 支持调用方控制过期提交；docstring 明确事务契约 |
| `backend/tests/test_approvals_api.py` | 修改 | 原单次消费/并发测试改为由调用方显式提交；保留 payload、重复消费与并发断言，新增提交后重复消费检查 |
| `backend/tests/test_approval_consume_atomicity.py` | 新增 | 4 项事务原子性、可见性、过期/撤回/拒绝、非特权审批测试 |

源码差异与 SHA256：[源码差异](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_SOURCE_DIFF_20270102.diff)、[源码清单](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_SOURCE_MANIFEST_20270102.json)。

## 三、修复前后事务行为对比

| 场景 | 修复前 | 修复后 |
|---|---|---|
| 审批消费成功、受保护操作随后成功 | `consume()` 先提交消费标记；受保护操作提交是后续独立提交 | `consume()` 只 flush；调用方在同一事务中执行受保护操作后统一 commit，消费、TaskLog、操作结果同时生效 |
| 消费后受保护操作失败 | 消费标记已提交；调用方回滚只能撤销受保护操作，审批仍显示已消费、不能重试 | 调用方 rollback 撤销消费标记、`approval.consumed` TaskLog 与受保护操作；审批仍可重新消费 |
| 消费后、调用方提交前在其他会话查看 | 已能看到“已消费” | 其他会话仍看到旧的“已批准未消费”；调用方 commit 后才显示已消费 |
| 对过期审批调用 `consume()` | `_load_for_action()` 在过期路径先提交过期状态/日志，再抛出冲突 | 不提交；过期状态、任务取消及 TaskLog 留在调用方事务内，调用方 rollback 时一起撤销；仍抛出 `ApprovalConflict`，不能消费 |
| 单次消费/并发 | 依赖 `consume()` 内部提交使其他会话看到新状态 | 依赖数据库行锁持有到调用方 commit/rollback；并发调用只有一个成功，其他得到冲突；已有测试验证 |
| 撤回、拒绝、payload 不匹配、非 founder/admin 批准 | 保持既有拒绝逻辑 | 保持既有拒绝逻辑，未放宽任何校验 |

## 四、测试环境与命令

| 项目 | 值 |
|---|---|
| 日期 | 2027-01-02（Asia/Shanghai） |
| Python / pytest | 3.13.18 / 9.2.0 |
| 数据库 | 一次性隔离容器 `ai-company-pg-test-t2`，PostgreSQL 镜像 `8b91ad9fee48`，仅监听 `127.0.0.1:55444`，库 `ai_company_test` |
| 迁移 | `alembic -c database/alembic.ini upgrade head` → `20261229_0003 (head)`；无新增迁移 |
| 模型 | FakeProvider，无真实模型调用；本次修复不产生新的真实模型成本 |
| 沙箱 | 既有本地镜像 `aic001-t2-sandbox:pytest-9.2.0`，固定 ID `sha256:573ba68059641653a8d902a6ebae6bdf03040557d01964a113b279a0ae63ec8c`（仅用于既有回归测试） |
| 隔离 | 一次隔离测试库；测试后销毁；未操作生产数据库/服务、密钥或真实系统 |

审批专项命令（脱敏）：

```bash
export AI_COMPANY_TEST_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:55444/ai_company_test"
.venv/bin/python -m pytest \
  backend/tests/test_approvals_api.py \
  backend/tests/test_approval_consume_atomicity.py \
  -ra --junitxml=<approval-junit.xml>
```

完整非 live 回归命令：原有 13 个测试模块（91 项）＋新增 `test_approval_consume_atomicity.py`（4 项）：

```bash
.venv/bin/python -m pytest \
  backend/tests/test_technology_center_policy.py \
  backend/tests/test_technology_center_api.py \
  backend/tests/test_technology_center_t2_api.py \
  backend/tests/test_technology_center_t2_sandbox.py \
  backend/tests/test_approvals_api.py \
  backend/tests/test_approval_consume_atomicity.py \
  backend/tests/test_manager_api.py \
  backend/tests/test_specialists_api.py \
  backend/tests/test_s5_organization_baseline.py \
  backend/tests/test_tool_gateway_api.py \
  backend/tests/test_a4_model_budget.py \
  backend/tests/test_database_metadata.py \
  backend/tests/test_schemas.py \
  backend/tests/test_tooling.py \
  -ra --junitxml=<regression-junit.xml>
```

静态检查：`ruff check` 与 `ruff format --check` 对 3 个修改/新增 Python 文件通过。

## 五、测试结果

| 范围 | 项数 | 结果 | 关键信息 |
|---|---:|---|---|
| 审批专项（`test_approvals_api.py` 5 项＋新增 4 项） | 9 | **PASS** | 9 passed in 3.27s（JUnit 3.271s，0 failures/errors/skipped） |
| 完整非 live 回归（原 91 项＋新增 4 项） | 95 | **PASS** | 95 passed in 24.32s（JUnit 24.311s，0 failures/errors/skipped） |

- 审批专项 JUnit：[AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_APPROVAL_JUNIT_20270102.xml](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_APPROVAL_JUNIT_20270102.xml)（hostname 已脱敏为 `redacted-local-host`）。
- 审批专项日志：[AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_APPROVAL_TEST_LOG_20270102.txt](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_APPROVAL_TEST_LOG_20270102.txt)（`9 passed in 3.27s`）。
- 完整回归 JUnit：[AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_REGRESSION_JUNIT_20270102.xml](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_REGRESSION_JUNIT_20270102.xml)（95 tests，hostname 已脱敏）。
- 完整回归日志：[AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_REGRESSION_TEST_LOG_20270102.txt](./AIC001_TECH_CENTER_T2_APPROVAL_CONSUME_FIX_REGRESSION_TEST_LOG_20270102.txt)（`95 passed in 24.32s`）。

回归模块计数：

| 模块 | 项数 |
|---|---:|
| `test_approval_consume_atomicity.py`（新增） | 4 |
| `test_approvals_api.py`（原有 5 项） | 5 |
| `test_technology_center_policy.py` | 6 |
| `test_technology_center_api.py` | 4 |
| `test_technology_center_t2_api.py` | 9 |
| `test_technology_center_t2_sandbox.py` | 4 |
| `test_manager_api.py` | 10 |
| `test_specialists_api.py` | 11 |
| `test_s5_organization_baseline.py` | 2 |
| `test_tool_gateway_api.py` | 7 |
| `test_a4_model_budget.py` | 10 |
| `test_database_metadata.py` | 8 |
| `test_schemas.py` | 9 |
| `test_tooling.py` | 6 |
| **合计** | **95** |

原 91 项非 live 测试集合（即上述 13 个模块的原有测试）全部继续通过；新增 4 项后合计 95 项。**其中原 `test_consume_is_single_use_and_checks_payload_and_concurrency` 已按新契约由调用方显式提交**；其 payload 不匹配拒绝、同事务重复消费拒绝、提交后重复消费拒绝、并发仅一个成功的断言保留并加强。该测试重写属于预期的契约适配，不是放宽验证。

## 六、新增事务原子性测试与要求映射

新文件：`backend/tests/test_approval_consume_atomicity.py`（4 项）。

| 测试 | 验证内容 |
|---|---|
| `test_consume_rolls_back_with_failed_protected_operation_and_can_be_retried` | 在 `consume()` 调用上监听 `after_commit`，断言 consume 不提交；在 consume 后模拟受保护操作失败并 rollback；验证审批仍 `approved` 且未消费、无 `approval.consumed`/模拟失败 TaskLog；随后重新 consume 成功并提交，最终恰好一条 `approval.consumed` 日志 |
| `test_consume_is_visible_only_after_caller_commits` | 调用方在同一事务内 consume 并写入模拟受保护操作成功标记；独立会话在 commit 前仍看不到消费标记和两条 TaskLog；调用方 commit 后才看到已消费及两条日志 |
| `test_consume_rejects_expired_withdrawn_and_rejected_approvals` | 过期、已撤回、已拒绝审批调用 consume 均被拒绝；过期路径监听 `after_commit` 确认 consume 不提交；rollback 后审批仍 `approved`/未消费、任务仍 `awaiting_approval`、无 `approval.expired`/`approval.consumed` 日志；撤回与拒绝不消费 |
| `test_non_privileged_user_cannot_approve` | 普通成员在服务层调用 `decide()` 被 `ApprovalForbidden` 拒绝；审批仍 pending、任务仍 `awaiting_approval` |

配合原有审批测试（已重新通过）：

- 批准后可以正确消费：`test_consume_is_single_use_and_checks_payload_and_concurrency`（更新后）与上述新测试。
- payload 不匹配拒绝：原测试保留。
- 重复消费拒绝：原测试在同事务与提交后均检查。
- 并发消费只有一个成功：原测试的两个线程在成功路径 commit、冲突路径 rollback，结果 `["conflict", "consumed"]`。
- 过期、撤回、拒绝不能消费：原测试（GET/决策路径）＋新测试（consume 路径）。
- 非 founder/admin 不能批准：原 API 测试（成员 403）＋新服务层测试。

## 七、范围披露、行为说明与未解决事项

1. **没有生产受保护操作/公开消费接口**：`consume()` 仍是内部 gate，没有新增公开 consume API，也没有把任何生产部署、外部发布、云/付费、T3/T4 能力接入审批。本次原子性通过“模拟受保护操作（测试 TaskLog 标记）”验证；没有真实生产受保护操作可供集成测试。
2. **过期路径的提交时机变化**：`consume()` 不再自行提交过期状态。对过期审批调用 consume 会抛出冲突，但过期状态/任务取消/`approval.expired` TaskLog 留在调用方事务内；调用方回滚时这些也会撤销，审批可能暂时仍以 `approved` 状态存在（`expires_at` 已过期，任何后续 consume 仍拒绝）。现有 `get`/`decide`/`withdraw` 路径仍按默认 `commit_on_expired=True` 在读取/决定时持久化过期状态。新测试已锁定“consume 过期路径不提交、rollback 不留下过期/消费日志”的行为；请复审确认该行为符合预期。
3. **测试契约适配**：`test_approvals_api.py` 中原消费测试新增调用方 `commit()`/`rollback()`，因为 `consume()` 不再代替调用方提交。生产行为变化仅针对 `consume()`；其他 ApprovalService 方法默认提交行为未变。此变更在报告中明确披露。
4. **未解决/待复审**：T2 仍暂缓正式验收；需 ChatGPT 复审本修复并由创始人作出正式决定。未恢复 S5、原持续自动任务、未进入 T3/T4。没有新增数据库迁移、字段、表或生产配置。
5. **历史证据保持不变**：本修复分支以 `bd506a6` 为父，不修改 `AIC001_TECH_CENTER_T2_IMPLEMENTATION_01_20270102` 下的原 T2 报告/证据；RT-01、RT-02 证据文件未改变。本次修复未进行新的真实 DeepSeek 调用，无新增模型成本。
6. **隔离边界**：仅使用一次性隔离 PostgreSQL、临时工作区与既有本地 Docker 沙箱；未触碰生产数据库/服务、密钥、真实 n8n、云资源或仓库可见性/访问/分支保护。

## 八、清理与受保护状态

- 一次性测试库 `ai-company-pg-test-t2` 在测试完成后删除；端口 `55444` 释放。
- 既有 8000 API 与 55433 数据库继续监听、未被启停；沙箱容器无残留；临时测试工作区已清理。
- S5 保持 `S5_PAUSED_PENDING_TECH_CENTER_CORE_ACCEPTANCE`；原自动任务保持 paused/disarmed（Goal revision 23、轮次 23/24、schedules 0）。
- 修复提交后停止；等待 ChatGPT 复审与创始人正式决定；T2 未正式验收。
