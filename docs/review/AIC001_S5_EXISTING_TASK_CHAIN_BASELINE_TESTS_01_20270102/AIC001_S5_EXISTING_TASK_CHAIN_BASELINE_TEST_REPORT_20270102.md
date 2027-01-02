# AIC-001｜S5 现有任务链与权限基线测试报告

- 报告 ID：`AIC001-S5-EXISTING-TASK-CHAIN-BASELINE-TESTS-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**S5_EXISTING_TASK_CHAIN_BASELINE_TESTS_EXECUTED — S5_NOT_ACCEPTED**
- 性质：S5-6 基线测试证据；对**现有任务链与权限守卫**在隔离测试库中执行既有测试；**不确认映射、不改产品代码、不改变任何阶段状态、不构成 S5 验收**。
- 依据：[S3 正式验收与 S5 进入记录](../AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_01_20270102/AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_RECORD_20270102.md)、[S5 入口与责任映射决策请求](../AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_ENTRY_AND_RESPONSIBILITY_MAPPING_DECISION_REQUEST_20270102.md)、[S5-W4 就绪评估与测试设计](../AIC001_S5_W4_READINESS_AND_TEST_DESIGN_01_20270102/AIC001_S5_W4_READINESS_AND_TEST_DESIGN_20270102.md)、[S5 测试矩阵草稿](../AIC001_S5_W4_READINESS_AND_TEST_DESIGN_01_20270102/AIC001_S5_W4_TEST_MATRIX_DRAFT_20270102.json)、[R4 WBS](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_FINAL_UNIFIED_WBS.json)、[验收标准 §6 / §6.1](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_ACCEPTANCE_CRITERIA.md)。

> **关键边界：** 本轮 7 条既有测试覆盖的是 **S5-3/4/5 的现有任务链基线**，使用现有种子与 FakeProvider；并非 S5-2 八部门责任映射，不代表八业务部门均可规划/执行，也不包含人工审批接口或 S5-6 独立审查/创始人验收。S5 仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`，S5-W4 仍为 `PARTIALLY_IMPLEMENTED`，`formally_accepted=false`；映射仍为 3 个候选、5 个未覆盖、8 行待确认。

## 一、范围与依据

- **覆盖：** 经理规划/分配（S5-3 基线）、专业智能体执行与 Output/用量/审计（S5-3 基线）、汇总与质量审核及 `awaiting_approval` 边界（S5-4 基线）、任务所有权/跨部门/未认证权限守卫（S5-5 基线）。
- **未覆盖：** S5-2 八部门责任主体映射；`strategy` 及其余五个无法被规划路由的业务部门；人工审批接口；S5-6 正式测试集、独立审查与创始人验收；生产部署；真实模型调用。
- 本轮仅执行既有测试，**未新增或修改测试代码，未修改产品代码**；测试文件哈希与上一轮 [S5-W4 组织基线测试证据](../AIC001_S5_W4_ORGANIZATION_BASELINE_TESTS_01_20270102/AIC001_S5_W4_ORGANIZATION_BASELINE_TEST_EVIDENCE_20270102.json) 中记录一致。

## 二、隔离测试环境

| 项目 | 值 |
|---|---|
| Python / pytest | Python 3.13.18；pytest 9.2.0 |
| 数据库 | 一次性隔离 PostgreSQL 容器（`ai-company-pg-test-s5-chain`，仅监听 `127.0.0.1:55443`，库 `ai_company_test`） |
| 迁移 | `alembic upgrade head` → `20261229_0003 (head)` |
| 模型 | **FakeProvider**；无真实模型/外部模型调用 |
| 服务 | 未启动独立 API 服务或 n8n；测试通过进程内 FastAPI TestClient |
| 既有环境 | 未修改既有 8000 API、既有 n8n 运行目录、既有数据库或任何生产服务 |
| 清理 | 测试后容器删除；端口 55443 已释放（见证据 JSON） |

## 三、执行的测试与结果

| 测试 | 覆盖 | 关键断言 / 结果 |
|---|---|---|
| `backend/tests/test_manager_api.py::test_plan_success_persists_subtasks_and_audit_usage` | S5-3 规划/分配基线 | **PASS**（0.410s）：经理规划到 `market_research`/`content_marketing` 两个子任务，根任务 `assigned` 给 AI 总经理；子任务 `assigned` 给部门主管；TaskLog 记录 `manager.plan_started`/`manager.plan_completed`；ModelUsage 落库；重复规划 409 且无额外 Provider 调用 |
| `backend/tests/test_manager_api.py::test_summary_requires_completed_children_and_persists_manager_summary` | S5-4 汇总基线 | **PASS**（0.292s）：子任务未完成时汇总 409；子任务完成后汇总成功，根任务 `reviewing`，汇总/审计/用量持久化；重复汇总 409 |
| `backend/tests/test_manager_api.py::test_manager_only_allows_task_owner_or_privileged` | S5-5 经理权限守卫 | **PASS**（0.311s）：非所有者 member 调用 403 且不触发模型；所有者允许；无认证 401 |
| `backend/tests/test_specialists_api.py::test_market_specialist_success_persists_output_usage_and_audit` | S5-3 专业执行/Output 基线 | **PASS**（0.260s）：`specialist-market-research` 执行成功，任务 `completed`；Output 落库（版本/校验和/大小）；用量与 TaskLog 记录；重复执行 409 |
| `backend/tests/test_specialists_api.py::test_full_specialist_summary_quality_flow_awaits_human_approval` | S5-4 全链路/状态边界基线 | **PASS**（0.471s）：规划 → 两个专业角色执行 → 汇总 → 质量审核 `pass`；根任务最终 **`awaiting_approval`**，未自动批准/发布；Output、ModelUsage、预算预留落库；重复质量审核 409 |
| `backend/tests/test_specialists_api.py::test_quality_review_can_fail_without_auto_approval` | S5-4 质量失败边界 | **PASS**（0.279s）：质量 `needs_revision` 使根任务 `failed`，ErrorRecord 为 `quality_review_not_passed`，无 Output；重复审核 409 |
| `backend/tests/test_specialists_api.py::test_specialist_department_and_owner_guards` | S5-5 跨部门/所有者守卫 | **PASS**（0.242s）：跨部门执行 409；非所有者 member 403；均不触发模型调用 |

**汇总：** 7 tests，7 passed，0 failures，0 errors，0 skipped；JUnit 总耗时 2.723s；无真实模型调用。

JUnit：[AIC001_S5_EXISTING_TASK_CHAIN_BASELINE_TESTS_JUNIT_20270102.xml](./AIC001_S5_EXISTING_TASK_CHAIN_BASELINE_TESTS_JUNIT_20270102.xml)（`hostname` 已替换为 `redacted-local-host`，其余结果未改）。

## 四、覆盖含义与限制

1. **只覆盖现有可规划部门：** 测试使用 `market_research` 与 `content_marketing`；在当前种子/路由中，这也是八业务部门中仅有的两个可被经理规划路由的部门（另一可规划部门 `technology_automation` 属支撑中心）。因此本轮证明的是**现有任务链可运行**，不是“八业务部门均可规划/执行”。
2. **运行时口径待创始人决定（D-S5-03）：** 若要求八业务部门全部可规划/执行，需额外实现/角色或路由规则变更并重新评估范围；本轮不实施、不预判。
3. **人工审批边界：** 测试验证质量 `pass` 只到 `awaiting_approval`，不自动批准/发布；没有实现人工审批接口。该限制与此前阶段披露一致。
4. **非 S5-6 正式测试集：** 本轮是 S5-6 目标测试矩阵中 S5-3/4/5 的既有基线执行；S5-2 映射、S5-T-02 等及最终阶段测试集/独立审查/创始人验收仍待完成。
5. 仅执行 7 条目标测试，未做全量回归；不声称全量无回归。

## 五、证据与完整性

- 测试快照：[test_manager_api.py](./source_snapshot/tests/test_manager_api.py)（SHA256 `e54dd2b806d7fb647c8390a337d57f3cfb6addd29aee2deb699d3940c6475aea`）、[test_specialists_api.py](./source_snapshot/tests/test_specialists_api.py)（`2bdf6d82ff38df89d970eeb32342d1dc909f8d614cc92ef5f3eeaac02746eb7c`）；两者与上一轮 S5 组织基线证据所记录哈希一致。
- 源码快照：[manager.py](./source_snapshot/services/manager.py)（`d4aa9dd916f2ef0e43bf7e8623cc22a47c175d818232d6d871d9d423c7bcedc1`，与已提交 S5 决策请求一致）、[professional.py](./source_snapshot/services/professional.py)（`b7d1d92471dfb8be6d3d25b0838c83c3d971c678b6b55dfb593725c0d0118459`）、[routes/manager.py](./source_snapshot/api/routes/manager.py)（`4a102f1d9d48204af5fad182316f5fe9bc9a373ca9d3c422b09fa1332ca22866`）、[routes/professional.py](./source_snapshot/api/routes/professional.py)（`49e942959d72e93599a43c954e1c88a6793376f4e1334aced7b5923bf7543f76`）；**产品代码本轮未变**。
- 测试日志：[AIC001_S5_EXISTING_TASK_CHAIN_BASELINE_TEST_LOG_20270102.txt](./AIC001_S5_EXISTING_TASK_CHAIN_BASELINE_TEST_LOG_20270102.txt)（无本机路径/令牌）。
- 机器证据：[AIC001_S5_EXISTING_TASK_CHAIN_BASELINE_TEST_EVIDENCE_20270102.json](./AIC001_S5_EXISTING_TASK_CHAIN_BASELINE_TEST_EVIDENCE_20270102.json)
- 完整性清单：[AIC001_S5_EXISTING_TASK_CHAIN_BASELINE_TESTS_SHA256SUMS_20270102.txt](./AIC001_S5_EXISTING_TASK_CHAIN_BASELINE_TESTS_SHA256SUMS_20270102.txt)（在包目录内 `shasum -a 256 -c` 校验；清单自身不在清单中）。

## 六、仍未覆盖 / 待决事项

- **创始人决定：** D-S5-01（S1 依赖）、D-S5-02（五部门责任映射）、D-S5-03（运行时口径）、D-S5-04（准备授权）仍待回复。
- **S5-2：** 八部门责任映射仍为 3 候选、5 未覆盖、8 行待确认；离线校验工具对当前草稿返回 `NOT_READY`。
- **S5-6：** 需要最终测试集（含映射完整性测试）、独立审查与创始人验收；本轮 7 条测试仅作基线证据，不替代阶段验收。
- 若后续新增角色、调整任务路由或扩大运行时口径，本轮相关测试需按决定更新/重跑。

## 七、本次边界

- 未修改产品代码、测试代码、角色、任务路由、数据库结构/权限、WBS 或任何验收状态；
- 未启动/修改既有 API、n8n、既有数据库或生产服务；仅使用一次性隔离 PostgreSQL 与进程内 TestClient；无真实模型调用、无付费服务、无密钥访问；
- 未宣称映射确认、S5 验收、S1/S2 状态变化或 S3-W2 纳入范围。
