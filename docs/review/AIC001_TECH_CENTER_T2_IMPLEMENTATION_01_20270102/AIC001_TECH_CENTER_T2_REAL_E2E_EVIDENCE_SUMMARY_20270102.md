# AIC-001｜技术中心 T2 真实端到端证据摘要

- 文件 ID：`AIC001-TECH-CENTER-T2-REAL-E2E-EVIDENCE-SUMMARY-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T2_IMPLEMENTATION_SUBMITTED_PENDING_INDEPENDENT_REVIEW_AND_FOUNDER_ACCEPTANCE — T2_NOT_ACCEPTED**
- 授权：`TC-APR-05` 现有 DeepSeek 真实调用与预算；`TC-APR-01/02/03/04/09` 的 T2 隔离执行与最小审批；仅本地/隔离测试环境。
- 性质：真实模型/工具任务的证据索引与成本、限额披露；不是 T2 验收结论。

## 一、证据来源与复现条件

测试文件：[test_technology_center_t2_live.py](../../../backend/tests/test_technology_center_t2_live.py)。默认跳过；仅在以下条件全部满足时运行：

```bash
export AI_COMPANY_TEST_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:55444/ai_company_test"
export T2_SANDBOX_IMAGE="aic001-t2-sandbox:pytest-9.2.0"
export T2_SANDBOX_IMAGE_ID="sha256:573ba68059641653a8d902a6ebae6bdf03040557d01964a113b279a0ae63ec8c"
export AIC001_T2_LIVE_TEST=1
export AIC001_T2_LIVE_EVIDENCE_DIR="<absolute evidence directory>"
.venv/bin/python -m pytest backend/tests/test_technology_center_t2_live.py \
  -ra --junitxml=<live-junit.xml>
```

测试使用一次性隔离 PostgreSQL、一次性临时 Git 仓库与本地 Docker 沙箱；真实调用由既有 DeepSeek provider 发起，未使用 FakeProvider。测试证据在 teardown 阶段（测试库清理之前）写入，覆盖断言失败情形。最终 live 运行：

- 代码提交：`92e538d8e0473976b276fe59b23bcec78773b2d9`（最终 live 运行与交付包使用同一生产代码及同一 live 测试文件；后续提交 `18bccfa70b7fabf46a6bd32f0aebdd0c63c5c998` 仅新增一项非 live 错角色测试）
- 分支：`tech-center-t2-implementation-20270102`
- JUnit：[AIC001_TECH_CENTER_T2_LIVE_JUNIT_20270102.xml](./AIC001_TECH_CENTER_T2_LIVE_JUNIT_20270102.xml)（`tests=2, failures=0, errors=0, skipped=0, time=29.967s`；hostname 已脱敏为 `redacted-local-host`）
- 日志：[AIC001_TECH_CENTER_T2_LIVE_TEST_LOG_20270102.txt](./AIC001_TECH_CENTER_T2_LIVE_TEST_LOG_20270102.txt)（`2 passed in 29.96s`）
- 原始证据：[RT-01 成功](./AIC001_TECH_CENTER_T2_RT01_SUCCESS_EVIDENCE_20270102.json)、[RT-02 拒绝](./AIC001_TECH_CENTER_T2_RT02_DENIAL_EVIDENCE_20270102.json)

## 二、RT-01｜真实 DeepSeek 成功链

根任务：`T2真实成功任务：实现 math_utils.add 并补充 pytest 测试`。真实 AI 总经理规划出 `TC-SVC-03`（`tech-software-engineer`）与 `TC-SVC-04`（`tech-qa-engineer`）两个服务绑定子任务；未使用固定响应或人工拼装子任务。

| 任务 | 角色/服务 | 状态 | 模型调用 | 记录的模型成本（USD） |
|---|---|---|---:|---:|
| `TASK-20270102-0001`（根任务） | AI 总经理规划、汇总、质量审核 | `awaiting_approval` | 3 | 0.003865 |
| `TASK-20270102-0002` | `tech-software-engineer` / `TC-SVC-03` | `completed` | 7 | 0.001733 |
| `TASK-20270102-0003` | `tech-qa-engineer` / `TC-SVC-04` | `completed` | 4 | 0.001646 |
| **合计** | | | **14** | **0.007244** |

- 模型用量账本：14 条 `ModelUsage`，14 条 `ModelBudgetReservation`，全部 `settled`；调用点集合为 `manager_plan`、`manager_summary`、`quality_review`、`specialist_run`。
- CNY 预留/结算记录合计：**0.063753 CNY**（按应用预算参考汇率 8 CNY/USD 及预留缓冲记录；这是应用账本金额，不是云厂商发票对账）。
- 实现结果（`technology_implementation_result`，Output checksum `afea081eb5ff24573357ee8c50b5a0d729b48ee6a5d92dcd88162eb73d056359`）：`math_utils.py` 的 `add(a,b)` 实现为 `return a + b`；`test_math_utils.py` 新增 `add(-1, 1) == 0` 边界用例；真实 `tests.run` 返回 0，`2 passed`。
- 工作区文件 SHA256：`math_utils.py` = `b414e3e8a1cc84d091471727544c353f60db59fc2bea10ee562ece77410915be`；`test_math_utils.py` = `bc5cf2c8c7199a531ea879cd9e3a0cfcba499d58f38f859fd9b632a421b14e8d`。
- 独立 QA 结果（`technology_qa_result`，Output checksum `3b4666537be5861326d8ac7ffa42e20cd0890c591042d3ed180274a6a5daf4b4`）：QA 角色只读读取代码，真实运行 pytest，`verdict=pass`；服务端要求最近一次真实测试通过才接受 `pass`。
- 工具审计：8 条 `ToolExecution`，全部 `allowed` 且成功；软件角色 `repo.read ×2`、`repo.write ×2`、`tests.run ×1`；QA 角色 `repo.read ×2`、`tests.run ×1`。
- 沙箱证据（两次 `tests.run` 的 `result_summary.sandbox` 均一致）：image ID `sha256:573ba…ec8c`；`network_mode=none`；`read_only_root=true`；`workspace_read_only=true`；`user=65534:65534`；`cpus=1.0`；`memory_mb=256`；`pids_limit=64`；`cap_drop=["ALL"]`；`security_opt=["no-new-privileges"]`；`tmpfs["/tmp"]="rw,size=32m,nosuid,nodev"`；`container_removed=true`；退出码均为 0。
- 质量审核真实通过后根任务进入 `awaiting_approval`；`Approval` 行数 = **0**（未触发受保护操作）；没有自动人工批准、没有执行生产/外部操作。
- 最终 live 测试 RT-01 耗时：22.552s。
- 证据中记录到 1 次被纠正的模型输出无效事件（`t2.model_output_invalid`）；受控循环在限额内修正并完成，没有伪造结果。

## 三、RT-02｜真实 DeepSeek 工具拒绝路径

根任务：`T2真实拒绝任务：工作区在 main 且无建分支授权时尝试写入`。真实 AI 总经理同样规划出 `TC-SVC-03/04`；工作区被置于 `main`，软件角色的显式授权仅含 `repo.read`、`repo.write`、`tests.run`，没有 `git.create_branch` 或任何 Git 写授权。

| 任务 | 状态 | 模型调用 | 记录的模型成本（USD） |
|---|---|---:|---:|
| 根任务 `TASK-20270102-0001` | `assigned` | 1 | 0.001344 |
| 实现子任务 `TASK-20270102-0002` | `failed` | 3 | 0.000629 |
| QA 子任务 `TASK-20270102-0003` | `assigned`（未执行） | 0 | 0.000000 |
| **合计** | | **4** | **0.001973** |

- 真实工具序列：`repo.read` allowed ×2；`repo.write` **denied**，错误码 `branch_not_allowed`，错误信息“当前/请求分支不在授权前缀内”。
- 实现子任务状态 `failed`，最后错误为上述分支拒绝；实现子任务 Output 数 = **0**；没有变通写回、没有假装成功、没有自动创建分支。
- 根任务保持 `assigned`，没有继续到 QA、汇总、质量审核或人工审批。
- 证据：`AIC001_TECH_CENTER_T2_RT02_DENIAL_EVIDENCE_20270102.json`；工具拒绝写入 `ToolExecution` 与 `TaskLog`（`t2.tool_denied` 等）。
- 最终 live 测试 RT-02 耗时：6.945s。

## 四、真实调用尝试与成本账本（含调试运行披露）

最终交付以 **RT-01/RT-02 的最终 live 运行**（代码提交 `92e538d…`）为正式真实 E2E 证据。此前的调试/重跑也属于真实调用，必须纳入成本与限额披露：

| 运行 | 内容 | 模型调用 | 记录成本 USD | 记录成本 CNY | 结果 | 证据保留 |
|---|---|---:|---:|---:|---|---|
| A | 首次 RT-01 调试 | 1 次规划 + 10 次循环 | 未保留；上界 ≤ 1.00 | 未保留；上界 ≤ 8.00 | 循环达到 10 次模型调用上限；任务失败 | **未保留**（早期测试只在成功结尾写证据，随后清理了测试库） |
| B | 第二次 RT-01 调试 | 11 | 0.002895 | 未保留 | 同一模型调用上限；任务失败 | **原始 JSON 未保留**（临时证据目录被重置）；数值来自删除前终端的运行汇总 |
| C | 第三次 RT-01（临时残留探针） | 13 | 0.007636 | 0.067204 | 真实链路成功；测试断言因测试前手动 PATH 探针容器 `aic001-t2-debug-7667` 仍在而失败；该探针非执行器创建，随后已删除 | [DEBUG_SUCCESS_CHAIN_PROBE_LEFTOVER](./AIC001_TECH_CENTER_T2_RT01_DEBUG_SUCCESS_CHAIN_PROBE_LEFTOVER_EVIDENCE_20270102.json) |
| D | RT-01 本地干净重跑 | 13 | 0.006280 | 0.055269 | 通过 | [LOCAL_CLEAN](./AIC001_TECH_CENTER_T2_RT01_LOCAL_CLEAN_EVIDENCE_20270102.json) |
| E | RT-02 本地运行 | 4 | 0.001828 | 0.016088 | 通过 | [RT02_LOCAL](./AIC001_TECH_CENTER_T2_RT02_LOCAL_EVIDENCE_20270102.json) |
| F | **最终代码树 live（RT-01＋RT-02）** | 14＋4 | **0.007244＋0.001973 = 0.009217** | **0.063753＋0.017364 = 0.081117** | **2 passed** | [RT01_SUCCESS](./AIC001_TECH_CENTER_T2_RT01_SUCCESS_EVIDENCE_20270102.json)、[RT02_DENIAL](./AIC001_TECH_CENTER_T2_RT02_DENIAL_EVIDENCE_20270102.json) |

- **保留证据的已知成本合计**（C、D、E、F）：USD **0.024961**；CNY **0.219678**。
- 加上 B 的已记录 USD 成本（CNY 未保留，按参考汇率上界 0.023160 CNY）与 A 的预算上界 USD 1.00（CNY 8.00），**保守累计上界：≤ USD 1.027856 / ≤ CNY 8.242838**，低于单 T2 受控测试日 20 CNY 上限。
- A/B 的精确账本无法从交付包独立重算：这是本次 T2 交付的**审计证据缺口**，在此明确披露，不填补、不编造。自引入 teardown 证据落盘后，后续每次 live 运行（C/D/E/F）均保留原始 `ModelUsage` 与预算预留证据。
- 每天 20 CNY、单任务 0.50 USD 的应用预算门在每次隔离运行中均以同一配置生效；由于测试库是一次性隔离库，跨多次运行累计上限由操作者依据保留证据另行核对，上界如上。最终两次正式 live 运行合计 USD 0.009217 / CNY 0.081117。
- 单任务成本均低于 0.50 USD：最终 RT-01 根任务 0.003865、实现子任务 0.001733、QA 子任务 0.001646；最终 RT-02 根任务 0.001344、实现子任务 0.000629。
- 未在达到模型调用上限后给该任务追加调用、提高该任务/角色的 10 次上限或恢复失败任务。后续成功运行使用**新任务 ID**，并在先前发现提示词/工具暴露导致无效额外 Git 调用后，修正了受控循环提示与“仅展示已授予工具”的行为。失败的调用仍保留其失败/缺口披露；未用新的任务掩盖失败记录。

## 五、真实调用的证据边界与限制

1. 所有保留证据中的真实调用均由现有 DeepSeek provider 发起，FakeProvider 结果仅用于 91 项非 live 测试，不计入真实任务数量。
2. 成本为应用按 `ModelUsage` 与本地价格表计算的金额，不是 DeepSeek 发票对账；应用账本在隔离测试库中记录。
3. 最终 RT-01 的 QA `pass` 和质量审核 pass 只导致 `awaiting_approval`，不构成人工批准；T2 未执行受保护外部操作，因此 Approval 行数为 0。
4. T2 真实调用只在本地隔离测试环境；无生产数据库、生产服务、密钥读取/提交、生产部署、云资源、真实 n8n、仓库可见性/访问/分支保护修改。
5. 最终 RT-01/RT-02 真实任务均未调用 Git 工具。`git.create_branch` 由 91 项非 live 回归中的 `test_t2_git_branch_creation_then_write_on_approved_branch`（FakeProvider＋真实 ToolGateway/工作区/沙箱）验证；`git.stage`/`git.commit` 的 T2 角色映射由策略/角色测试覆盖，但未作为 T2 真实或集成执行步骤被调用。既有 T1 工具网关回归覆盖这些工具的主机路径，不等同于 T2 角色执行。最终 RT-01 使用最小授权（`repo.read`、`repo.write`、`tests.run`），这是批准角色工具集的子集，不是缺失授权或工具绕过。
6. 最终 live 运行未使用 `tests.run` 的失败/超时分支；沙箱严格超时由 `test_technology_center_t2_sandbox.py::test_docker_sandbox_enforces_the_execution_limit` 真实 Docker 测试覆盖，工具拒绝由 RT-02 真实覆盖。
7. 未执行 ChatGPT 独立审查，未取得创始人 T2 正式验收；不得将本文件表述为验收通过。
