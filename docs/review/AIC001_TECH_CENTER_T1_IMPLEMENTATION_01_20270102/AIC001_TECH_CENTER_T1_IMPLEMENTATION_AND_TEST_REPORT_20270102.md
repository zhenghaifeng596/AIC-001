# AIC-001｜技术与自动化中心 T1 实施与测试报告

- 报告 ID：`AIC001-TECH-CENTER-T1-IMPLEMENTATION-AND-TEST-REPORT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T1_IMPLEMENTATION_COMPLETE_FOR_INDEPENDENT_REVIEW — T1_NOT_ACCEPTED — T2_NOT_STARTED**
- 性质：T1 实施、测试与交付索引；T1 未验收、T2 未开始。
- 依据：创始人 T0 审查决定（T0 通过、进入 T1、T2 两角色不批准）与 T1 实施指令。
- 交付索引：[组织章程](./AIC001_TECH_CENTER_T1_ORGANIZATION_CHARTER_20270102.md)、[六域×八部门矩阵与 RACI](./AIC001_TECH_CENTER_T1_SERVICE_MATRIX_AND_RACI_20270102.md)、[服务目录与复用方案](./AIC001_TECH_CENTER_T1_SERVICE_CATALOG_AND_REUSE_PLAN_20270102.md)、[工具治理](./AIC001_TECH_CENTER_T1_TOOL_PERMISSION_AND_ISOLATION_DESIGN_20270102.md)、[T2 人工审批设计](./AIC001_TECH_CENTER_T1_T2_HUMAN_APPROVAL_DESIGN_20270102.md)、[风险/专项请求](./AIC001_TECH_CENTER_T1_RISKS_AND_SPECIAL_APPROVAL_REQUESTS_20270102.md)、[T1 验收申请](./AIC001_TECH_CENTER_T1_ACCEPTANCE_APPLICATION_20270102.md)。

## 一、T1 执行结果摘要

- 已建立独立、可核验的 T1 源码基线，并在其之上完成 T1 最小架构实现与测试。
- T1 实现：技术中心机器可读组织/职责/服务目录/六域×八部门服务矩阵/RACI/流程/边界；AI 总经理规划提示注入技术中心可用服务；技术中心子任务强制绑定 `technology_service_id`；执行入口强制只能由服务指定的专业角色运行。
- 源码变更：**3 个文件修改 + 3 个文件新增**，无数据库模型/迁移、无路由新增、无认证/权限/HBA 变更、无工具/工作区/工具授权变更、无角色新增。
- 测试：**62 passed / 0 failures / 0 errors / 0 skipped**；FakeProvider + 一次性隔离 PostgreSQL；测试后容器已删除、端口已释放。
- T1 没有调用真实模型、未启用产品工具工作区、未创建产品 AgentTool 授权、未执行产品真实技术任务。
- T1 尚未经 ChatGPT 独立审查、尚未经创始人正式验收；**不自动进入 T2**。

## 二、源码基线与提交

| 项目 | 值 |
|---|---|
| T1 基线分支 | `tech-center-t1-baseline-20270102` |
| 基线源码提交 | `c300bb022bcbfa0b8d86ff5c93c0516226c82cb6` |
| 基线记录提交 | `27a8c88c60d4b811a416b0f0de3c804a40272e14` |
| 基线纳入源码 | 128 个明确列出文件；1,161,314 字节；仅新增、无覆盖；密钥扫描 0 |
| T1 分支 | `tech-center-t1-20270102` |
| T1 代码提交 | `335098ced6a9e3037b8184865ef0aef6e06b69bc` |
| T1 代码提交父 | 基线记录提交 `27a8c88c…` |
| 代码差异 | [源码差异文件](./AIC001_TECH_CENTER_T1_SOURCE_DIFF_20270102.diff)（+1378/-6，含测试） |

[基线报告](../AIC001_TECH_CENTER_T1_SOURCE_BASELINE_01_20270102/AIC001_TECH_CENTER_T1_SOURCE_BASELINE_REPORT_20270102.md)与[基线机器清单](../AIC001_TECH_CENTER_T1_SOURCE_BASELINE_01_20270102/AIC001_TECH_CENTER_T1_SOURCE_BASELINE_MANIFEST_20270102.json)记录完整 128 文件 SHA256、排除项、扫描与远程核验。T1 代码差异仅涉及以下 6 个文件。

## 三、T1 实际代码变更

| 文件 | 类型 | 变更内容 |
|---|---|---|
| `backend/src/ai_company/services/technology_center.py` | 新增 | 机器可读 T1 策略：3 个现有角色、6 项技术职责、2 个可用设计服务、5 个规划中服务、8×6 业务服务矩阵、18 行 RACI、8 阶段流程、未授权清单与一致性校验 |
| `backend/src/ai_company/services/manager.py` | 修改 | 在可用部门包含技术中心时注入服务目录；对技术中心子任务校验服务 ID；将服务绑定存入子任务 `input_data`；TaskLog 记录 `technology_service_id` |
| `backend/src/ai_company/schemas/manager.py` | 修改 | `ManagerSubtask` 增加可选 `technology_service_id`（格式约束）；其他部门省略 |
| `backend/src/ai_company/services/professional.py` | 修改 | 对带 `technology_service` 绑定的任务校验执行专业角色；错误角色返回 409 `specialist_service_assignment_mismatch`，不触发模型调用 |
| `backend/tests/test_technology_center_policy.py` | 新增 | 5 项纯策略测试：角色/服务/矩阵/RACI/规划上下文/绑定规则 |
| `backend/tests/test_technology_center_api.py` | 新增 | 4 项集成测试：技术方案全链路、自动化绑定、无效服务拒绝、工具默认禁用/无默认授权 |

**未变更/未新增：** 数据库模型、37 张表、3 个迁移（head 仍 `20261229_0003`）、54 个路由操作、11 个部门、11 个智能体、7 个专业定义、技术中心 3 个成员、工具网关/工具库代码、AgentTool 默认授权、工具工作区配置、n8n、部署、认证/HBA/数据库权限、付费服务。

**接口影响：** 无新 API 路径；现有 `POST /manager/tasks/{id}/plan` 响应/计划结构增加可选 `technology_service_id`，且对技术中心子任务强制校验。属已授权的普通应用代码范围；真实模型对该字段的遵循性需 T2 验证。

## 四、测试环境与命令

| 项目 | 值 |
|---|---|
| 日期 | 2027-01-02（Asia/Shanghai） |
| Python / pytest | 3.13.18 / 9.2.0 |
| 数据库 | 一次性隔离容器 `ai-company-pg-test-t1`，PostgreSQL 镜像 `8b91ad9fee48`，仅监听 `127.0.0.1:55444`，库 `ai_company_test` |
| 迁移 | `alembic -c database/alembic.ini upgrade head` → `20261229_0003 (head)` |
| 模型 | **FakeProvider**；无真实模型调用；无付费调用 |
| 服务 | 仅进程内 FastAPI TestClient；未启停 8000 API、55433 既有库或 n8n |
| 清理 | 测试后删除容器；55444 端口已释放；既有 8000/55433 未变 |

测试命令（脱敏）：

```bash
export AI_COMPANY_TEST_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:55444/ai_company_test"
.venv/bin/python -m pytest \
  backend/tests/test_technology_center_policy.py \
  backend/tests/test_technology_center_api.py \
  backend/tests/test_manager_api.py \
  backend/tests/test_specialists_api.py \
  backend/tests/test_s5_organization_baseline.py \
  backend/tests/test_tool_gateway_api.py \
  backend/tests/test_tooling.py \
  backend/tests/test_database_metadata.py \
  backend/tests/test_schemas.py \
  -ra --junitxml=<junit.xml>
```

静态检查：`ruff format`/`ruff check` 对 T1 变更文件全部通过。

## 五、测试结果与覆盖

| 测试模块 | 项数 | 结果 |
|---|---:|---|
| `test_technology_center_policy.py`（新增） | 5 | PASS |
| `test_technology_center_api.py`（新增） | 4 | PASS |
| `test_manager_api.py`（受影响回归） | 10 | PASS |
| `test_specialists_api.py`（受影响回归） | 11 | PASS |
| `test_s5_organization_baseline.py`（组织不变性） | 2 | PASS |
| `test_tool_gateway_api.py`（既有工具网关补充回归） | 7 | PASS |
| `test_tooling.py`（既有工具库补充回归） | 6 | PASS |
| `test_database_metadata.py`（表/约束不变性） | 8 | PASS |
| `test_schemas.py`（schema 兼容） | 9 | PASS |
| **合计** | **62** | **62 passed, 0 failed, 0 errors, 0 skipped** |

- JUnit：[AIC001_TECH_CENTER_T1_TARGETED_JUNIT_20270102.xml](./AIC001_TECH_CENTER_T1_TARGETED_JUNIT_20270102.xml)（`hostname` 已替换为 `redacted-local-host`，记录 62 tests、0 failures/errors/skipped，13.739s）
- 测试日志：[AIC001_TECH_CENTER_T1_TEST_LOG_20270102.txt](./AIC001_TECH_CENTER_T1_TEST_LOG_20270102.txt)（`62 passed in 13.74s`）
- 机器证据：[AIC001_TECH_CENTER_T1_IMPLEMENTATION_EVIDENCE_20270102.json](./AIC001_TECH_CENTER_T1_IMPLEMENTATION_EVIDENCE_20270102.json)

### 5.1 新增测试证明的能力

1. **技术中心三角色不变**：只使用现有 head + technology-planning + automation-engineering；无新执行角色；服务输出类型与既有定义一致。
2. **六域×八部门矩阵完整**：6 个技术职责、8 个业务部门、每部门 6 个服务示例/可用服务；每项职责仅映射当前两项设计服务或明确子集。
3. **RACI 完整且唯一问责**：18 行（12 项流程/治理活动 + 6 项技术职责），每行唯一 A，至少一个 R，8 个角色均登记；未来规划角色未被写成已创建。
4. **服务目录只暴露可用设计服务**：AI 总经理上下文只包含 TC-SVC-01/02，不包含 T2/T3 规划服务，并明确禁止代码/工具/部署/数据库/密钥/发布相关任务分配给技术中心。
5. **技术需求全链路（FakeProvider）**：技术需求→AI 总经理规划→技术中心主管子任务→服务绑定→正确专业角色执行→Output/TaskLog→经理汇总→质量审核 pass→`awaiting_approval`；最终未生成 Approval 行、无 AgentTool 授权、无自动执行。
6. **服务执行角色约束**：选择错误技术中心专业角色返回 409 且不调用模型；正确角色成功；自动化设计同样只允许其绑定角色。
7. **无效服务拒绝**：技术中心子任务缺失服务 ID 或选择规划中服务，返回 502 `manager_output_invalid`、无子任务；既有非技术部门计划不受影响。
8. **工具默认禁用**：catalog 仍 9 个工具、grants 0、`/tools/execute` 因 `TOOL_WORKSPACE_ROOT` 未配置返回 503、AgentTool 表 0。

### 5.2 T1 测试范围的透明披露

62 项中 **49 项为核心/受影响测试**，另 **13 项为既有工具网关/工具库测试**。后者在测试夹具的隔离测试数据库、临时工作区和受控子进程中运行既有工具路径（包括 `tests.run`）；T1 没有在产品环境启用工作区、创建 AgentTool 授权或对项目源码/生产数据执行工具。该口径是否属于 T1 授权的“受控测试资产”已列为 `T1-SCOPE-01`，详见[风险与专项请求](./AIC001_TECH_CENTER_T1_RISKS_AND_SPECIAL_APPROVAL_REQUESTS_20270102.md) §三。

## 六、T1 验收结论状态

- **已完成（提交审查）**：T1 代码、策略、测试、组织/服务/RACI 文档、工具/审批设计、基线、差异、JUnit、日志、风险和验收申请。
- **未完成**：ChatGPT 独立审查、创始人 T1 正式确认。
- **未开始**：T2 两角色、工具工作区/AgentTool、LLM 工具编排、真实模型调用、T2 审批 API、T2 执行、S5 恢复、自动任务恢复。
- **不自称**：T1 已验收、技术中心已独立运行、真实工具/模型已验证、生产可部署、S5 可恢复。
- **停止规则**：本包提交后 T1 停止；不自动进入 T2。T2 须经独立审查/创始人确认 T1 通过后，重新提交指定范围专项申请。
