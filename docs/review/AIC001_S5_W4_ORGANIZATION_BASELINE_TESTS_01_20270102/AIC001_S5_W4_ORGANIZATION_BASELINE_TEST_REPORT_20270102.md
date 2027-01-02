# AIC-001｜S5-W4 组织基线测试报告

- 报告 ID：`AIC001-S5-W4-ORGANIZATION-BASELINE-TESTS-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**S5_W4_ORGANIZATION_BASELINE_TESTS_EXECUTED — S5_NOT_ACCEPTED**
- 性质：S5-6 基线测试证据；**不确认八部门责任映射、不修改任何阶段状态、不构成 S5 验收记录**。
- 依据：[S3 正式验收与 S5 进入记录](../AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_01_20270102/AIC001_S3_FORMAL_ACCEPTANCE_AND_S5_ENTRY_RECORD_20270102.md)、[S5 入口与责任映射决策请求](../AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_ENTRY_AND_RESPONSIBILITY_MAPPING_DECISION_REQUEST_20270102.md)、[S5-W4 就绪评估与测试设计](../AIC001_S5_W4_READINESS_AND_TEST_DESIGN_01_20270102/AIC001_S5_W4_READINESS_AND_TEST_DESIGN_20270102.md)、[R4 WBS](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_FINAL_UNIFIED_WBS.json)、[验收标准 §6 / §6.1](../AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/AIC001_ACCEPTANCE_CRITERIA.md)。

> **关键边界：** 本次通过的是组织种子基线测试（S5-1 / S5-W4 种子完整性），不是 S5-2 的八部门责任映射，也不是 S5 阶段验收。当前映射仍为 3 个候选、5 个未覆盖、8 行待创始人确认；S5 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`、S5-W4 `PARTIALLY_IMPLEMENTED`、`formally_accepted=false` 均未改变。

## 一、本次范围

- **覆盖：** S5-1（八个业务部门存在且可枚举、代码/名称/描述可查）；S5-W4 的默认种子完整性、无额外角色与幂等基线。
- **未覆盖：** S5-2（八部门责任主体映射 8/8 与创始人确认）；S5-3/4（任务分配/执行/汇总/质量审核运行时）；S5-5（权限/越权）；S5-6（独立审查与创始人验收）。
- 选择先跑基线的原因：上述基线测试不依赖待决的映射、S1 依赖或运行时口径，可在不新增角色、不改任务路由、不改数据库结构/权限、不改验收状态的前提下，为后续 S5-6 正式测试集积累可核验的前期证据。

## 二、隔离测试环境

| 项目 | 值 |
|---|---|
| Python / pytest | Python 3.13.18；pytest 9.2.0 |
| 数据库 | 一次性隔离 PostgreSQL 容器（`ai-company-pg-test-s5-baseline`，仅监听 `127.0.0.1:55442`，库 `ai_company_test`） |
| 迁移 | `alembic upgrade head` → `20261229_0003 (head)` |
| 服务 | 未启动独立 API 服务或 n8n；目录测试使用进程内 FastAPI TestClient |
| 模型 | 无真实模型调用；测试不依赖真实 Provider |
| 既有环境 | 未修改既有 8000 API、既有 n8n 运行目录、既有数据库或任何生产服务 |
| 清理 | 测试后容器删除；端口 55442 已释放（见证据 JSON） |

## 三、执行的测试与结果

| 测试 | 对应要求 | 结果 |
|---|---|---|
| `backend/tests/test_s5_organization_baseline.py::test_eight_business_departments_exist_and_are_enumerable` | S5-1 | **PASS**（0.183s） |
| `backend/tests/test_s5_organization_baseline.py::test_default_seed_roster_is_complete_and_idempotent` | S5-1 / S5-W4 基线 | **PASS**（0.104s） |
| `backend/tests/test_manager_api.py::test_organization_seed_is_idempotent` | S5-W4 幂等种子基线（既有） | **PASS**（0.109s） |
| `backend/tests/test_specialists_api.py::test_specialist_catalog_seed_has_professional_roles` | S5-1 专业角色目录基线（既有） | **PASS**（0.227s） |

**汇总：** 4 tests，4 passed，0 failures，0 errors，0 skipped；JUnit 总耗时 1.115s。

JUnit：[AIC001_S5_W4_ORGANIZATION_BASELINE_TESTS_JUNIT_20270102.xml](./AIC001_S5_W4_ORGANIZATION_BASELINE_TESTS_JUNIT_20270102.xml)（原始 JUnit 的 `hostname` 属性已替换为 `redacted-local-host`，其余测试计数/名称/耗时未改）。测试命令行（脱敏后）：

```bash
export AI_COMPANY_TEST_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:55442/ai_company_test"
export DATABASE_URL="$AI_COMPANY_TEST_DATABASE_URL"
.venv/bin/alembic -c database/alembic.ini upgrade head
.venv/bin/python -m pytest \
  backend/tests/test_s5_organization_baseline.py \
  backend/tests/test_manager_api.py::test_organization_seed_is_idempotent \
  backend/tests/test_specialists_api.py::test_specialist_catalog_seed_has_professional_roles \
  -q -ra --junitxml=<junit.xml>
```

## 四、断言覆盖

1. **八大业务部门存在且可枚举：** 种子后 `departments` 恰为 11 个；八个业务部门（`strategy`、`market_research`、`content_marketing`、`sales_customer_service`、`product_rd`、`operations`、`finance`、`hr_admin`）的代码、名称、描述非空、`is_active=true` 均有断言；三中心（`technology_automation`、`data_knowledge`、`security_quality`）同时存在；部门集合与 `DEFAULT_DEPARTMENTS` 一致。
2. **默认智能体名册（无额外角色）：** 11 个智能体 = 1 个 `executive`（`ai-general-manager`）+ 3 个 `department_head`（`head-market-research`、`head-content-marketing`、`head-technology-automation`）+ 6 个 `specialist` + 1 个 `reviewer`（`specialist-quality-review`）。7 个专业角色定义 = 6 个执行型 `specialist` + 1 个质量审核型 `reviewer`；未新增任何 S5 映射角色。
3. **幂等：** 第一次种子创建 11 部门/11 智能体；第二次种子创建 0 部门/0 智能体；部门 ID 与智能体 slug 集合稳定。
4. **专业角色目录（既有测试）：** 7 个专业角色 slug 与 kind 全部在目录中，且输出类型非空。

**测试迭代记录：** 新测试初稿错误地断言“7 个专业角色的 `agent_type` 均为 `specialist`”，实际源码中质量审核角色为 `reviewer`（6 specialist + 1 reviewer）。已按源码定义修正为按 `agent_type` 精确断言，最终 4/4 通过。该失败是测试断言错误，不是产品代码缺陷；迭代记录保留在此以如实说明。

## 五、证据与完整性

- 测试源码快照：[test_s5_organization_baseline.py](./source_snapshot/tests/test_s5_organization_baseline.py)（SHA256 `893170a682b10018683d870ac445142fb3e98162aa2d2e1a6f904500fc875835`）
- 种子源码快照：[organization.py](./source_snapshot/services/organization.py)（`9e6ecd02be3f48d6ab36ca0d6b313f6bf210103e4c0355f5e27c195b88178249`）、[specialist_catalog.py](./source_snapshot/services/specialist_catalog.py)（`dc82e787aa45c71b0d0fdc8f1ae8e2d0a110d174788bea2ec7da08f9606605a9`）；两者哈希与已提交的 S5 映射决策请求所记录一致，**产品源码本次未变**。
- 测试日志：[AIC001_S5_W4_ORGANIZATION_BASELINE_TEST_LOG_20270102.txt](./AIC001_S5_W4_ORGANIZATION_BASELINE_TEST_LOG_20270102.txt)（无本机路径/令牌）。
- 机器证据：[AIC001_S5_W4_ORGANIZATION_BASELINE_TEST_EVIDENCE_20270102.json](./AIC001_S5_W4_ORGANIZATION_BASELINE_TEST_EVIDENCE_20270102.json)
- 完整性清单：[AIC001_S5_W4_ORGANIZATION_BASELINE_TESTS_SHA256SUMS_20270102.txt](./AIC001_S5_W4_ORGANIZATION_BASELINE_TESTS_SHA256SUMS_20270102.txt)（在包目录内执行 `shasum -a 256 -c` 校验；清单自身不包含在清单中）。
- 本次仅新增一个测试文件；未修改产品代码、角色、路由、数据库结构/权限、WBS 或验收状态。仅运行 4 条目标测试，未运行全量回归，不声称全量无回归。

## 六、仍未覆盖 / 待决事项

- **S5-2 映射：** [八部门映射草稿](../AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_EIGHT_DEPARTMENT_MAPPING_DRAFT_20270102.json) 仍 3 个候选、5 个未覆盖、8 行待确认；离线校验工具（[说明](../AIC001_S5_W4_MAPPING_CHECK_TOOL_01_20270102/AIC001_S5_W4_MAPPING_CHECK_TOOL_README_20270102.md)）对当前草稿正确返回 `NOT_READY`。
- **创始人决定：** D-S5-01（S1 依赖）、D-S5-02（五部门责任映射）、D-S5-03（运行时口径）、D-S5-04（准备授权）仍待回复。
- **后续测试：** S5-T-02 映射完整性、S5-T-04 任务分配/执行、S5-T-05 汇总/质量审核、S5-T-06 权限/越权、S5-T-07 边界核验尚未执行；S5-6 独立审查与创始人验收未进行。
- **验收状态：** S5 仍未正式验收；本基线测试通过不改变 S5/S5-W4 状态，也不替代创始人决定。

## 七、本次边界

- 未修改 WBS、产品代码、角色、任务路由、数据库结构/权限或任何验收状态；
- 未启动/修改既有 API、n8n、既有数据库或生产服务；仅使用一次性隔离 PostgreSQL 容器与进程内 TestClient；
- 未调用真实模型、未新增付费服务、未访问/读取/删除/轮换任何密钥；
- 未宣称 S5 验收或映射确认；S3 已验收状态、S1 仅对 S3 非阻断、S2 独立待验收、S3-W2 范围外均保持不变。
