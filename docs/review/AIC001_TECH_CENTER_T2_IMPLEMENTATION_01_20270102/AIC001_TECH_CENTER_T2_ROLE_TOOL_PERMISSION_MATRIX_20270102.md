# AIC-001｜技术中心 T2 角色、服务与工具权限矩阵

- 文件 ID：`AIC001-TECH-CENTER-T2-ROLE-TOOL-PERMISSION-MATRIX-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T2_IMPLEMENTATION_SUBMITTED_PENDING_INDEPENDENT_REVIEW_AND_FOUNDER_ACCEPTANCE — T2_NOT_ACCEPTED**
- 授权依据：[T2 专项授权记录](../AIC001_TECH_CENTER_T2_AUTHORIZATION_01_20270102/AIC001_TECH_CENTER_T2_SPECIAL_AUTHORIZATION_RECORD_20270102.md)（`TC-APR-01/02/03/04/05/09`）；仅限本地/隔离测试环境。
- 性质：权限与隔离实施说明及审计索引；不是 T2 验收结论，不授权生产、T3/T4、S5 恢复或自动任务恢复。

## 一、技术中心角色与服务（T1＋T2）

| 角色（slug） | 类型 | 绑定服务 | 输出类型 | 阶段 |
|---|---|---|---|---|
| `head-technology-automation` | head | 技术中心负责人；不直接执行 T2 代码工具 | 管理角色 | T1 既有 |
| `specialist-technology-planning` | specialist | `TC-SVC-01` 技术方案设计 | `technical_plan` | T1 既有 |
| `specialist-automation-engineering` | specialist | `TC-SVC-02` 自动化设计 | `automation_design` | T1 既有 |
| `tech-software-engineer` | specialist | `TC-SVC-03` 软件实现与维护 | `technology_implementation_result` | T2 新增（`TC-APR-01`） |
| `tech-qa-engineer` | specialist | `TC-SVC-04` 独立技术测试与质量验证 | `technology_qa_result` | T2 新增（`TC-APR-01`） |

- 技术中心成员：**5**；全组织智能体：**13**；部门：**11**；专业定义：**9**。
- 活跃服务：`TC-SVC-01/02/03/04`；`TC-SVC-05/06/07` 仍为规划中、不可用。
- T1 三个角色的既有服务与输出保持不变；T2 新增仅两名专业角色，无技术总监、额外部门、T3/T4 角色。
- T2 运行时开关默认全部关闭；T2 服务仅在 `T2_RUNTIME_ENABLED=true` 时进入 AI 总经理规划上下文和服务绑定校验。

## 二、服务边界

| 服务 | 执行角色 | 允许内容 | 明确不包含 |
|---|---|---|---|
| `TC-SVC-03` 软件实现与维护 | `tech-software-engineer` | 在 T2 专用临时工作区、显式 AgentTool 授权、批准分支内读写代码与工程测试，经受控模型—工具循环形成实现结果 | push/merge/部署、生产数据/数据库/认证、密钥/`.env`、未批准网络、写入 `main`、自我 QA、代替人工审批 |
| `TC-SVC-04` 独立技术测试与质量验证 | `tech-qa-engineer` | 只读代码、真实运行测试、读取 Git 状态/差异并形成技术 QA 结论 | 修改代码、暂存/提交、自我批准、访问生产数据/密钥/未批准网络 |

QA `pass` 仍需：① 真实 `tests.run` 最近一次通过；② 无阻断问题；③ `requires_human_approval=true`；④ 后续独立质量审核与人工审批边界不被绕过。QA pass 不等于人工批准。

## 三、T2 工具角色映射（上限）

| 工具 | 软件工程 `tech-software-engineer` | QA `tech-qa-engineer` |
|---|---:|---:|
| `repo.read` | 允许 | 允许 |
| `repo.write` | 允许 | 不允许 |
| `tests.run` | 允许（必须走沙箱） | 允许（必须走沙箱） |
| `git.status` | 允许 | 允许 |
| `git.diff` | 允许 | 允许 |
| `git.current_branch` | 允许 | 允许 |
| `git.create_branch` | 允许（仅授权前缀内） | 不允许 |
| `git.stage` | 允许 | 不允许 |
| `git.commit` | 允许 | 不允许 |

- 工具目录仍为**既有 9 个工具**，T2 未新增工具类别。
- 上表是角色上限；每次任务还必须有**显式、启用的 `AgentTool` 授权**才是实际可用权限。
- 受控循环读取启用授权，仅向模型展示实际已授予的工具；无角色范围内启用授权时，执行入口在调用模型前返回 `t2_tool_loop_disabled`。
- T2 角色直接调用 `POST /api/v1/tools/execute` 一律返回 `403 t2_loop_required`；只有受控执行器内部通过 `ToolGateway(allow_t2_agents=True)` 使用工具。
- 现有 T1 角色不走 T2 角色工具映射；T1 工具权限不变。

## 四、执行与隔离边界

### 4.1 受控模型—工具循环

- 入口：既有 `POST /api/v1/specialists/tasks/{id}/run`；服务绑定与执行角色必须一致（`TC-SVC-03 → tech-software-engineer`、`TC-SVC-04 → tech-qa-engineer`）。
- 仅接受 T2 服务绑定、配置角色、任务负责人/创建者/授权访问者、`assigned/running` 可执行状态；T2 开关、专用工作区和沙箱未配置时 fail closed。
- 模型每轮只输出 JSON `tool` 或 `final`；模型自述的测试结果被服务端真实 `tests.run` 结果覆盖；软件 `final` 的变更路径必须来自真实 `repo.write`；QA `final` 必须先有真实 `tests.run` 且通过时才允许 `pass`。
- 所有工具调用经既有 `ToolGateway` 执行并写入 `ToolExecution`/`TaskLog`；不提供任意 shell、网络、数据库、云、Docker Socket、密钥或 n8n 访问。
- 上限：模型调用、工具调用、循环总耗时和单任务预算共同生效；触发时任务失败并记录，不自动绕过。
- 每次模型调用复用既有 ModelUsage/预算预留—结算路径；受限于既有数据库 check 约束，T2 循环使用 `specialist_run` 调用点，未新增数据库迁移或 call site。

### 4.2 文件与分支

- 工作区为 root task 专属临时目录，禁止项目根目录、文件系统根或已有敏感目录作为工作区。
- 代码工具执行显式授权策略：允许路径、允许分支前缀、最大超时、每工具每任务最大调用次数、最大读取字节；`.env`、密钥类文件、`.git` 和符号链接逃逸被拒绝。
- 批准分支前缀由授权配置（测试使用 `t2/`）；`main` 写入被 `branch_not_allowed` 拒绝。无自动 push/merge。
- **实现边界说明：** `repo.read/repo.write` 与 Git 工具由宿主受控工具网关写入任务专属临时工作区；只有 `tests.run` 在隔离容器中执行。工作区以只读方式挂载进容器，容器不能写回工作区；容器内 `/tmp` 为受限 tmpfs。

### 4.3 Docker 沙箱

- 沙箱 Dockerfile：[deploy/t2-sandbox/Dockerfile](../../../deploy/t2-sandbox/Dockerfile)。
- 镜像（本地隔离环境）：`aic001-t2-sandbox:pytest-9.2.0`；固定 image ID `sha256:573ba68059641653a8d902a6ebae6bdf03040557d01964a113b279a0ae63ec8c`。
- 基础镜像：`public.ecr.aws/docker/library/python@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f`。
- 运行时安全参数：`--network none`；只读根文件系统；`--user 65534:65534`；工作区只读 bind mount；`/tmp` 为 `rw,size=32m,nosuid,nodev`；`--cap-drop ALL`；`no-new-privileges`；CPU 1；内存 256MB（swap 同限）；pids 64；`nofile=64:64`；无端口绑定；无宿主敏感目录挂载；固定白名单环境变量。
- 创建后 `docker inspect` 安全配置校验失败即 fail closed 并移除；`finally` 中强制 `docker rm -f`；超时按配置严格计时并 `docker kill`；并发 1 通过文件锁限制。
- 镜像摘要不匹配、镜像不可用、工作区含 `.env`/敏感文件、非法测试路径均拒绝。
- 测试证据：`test_technology_center_t2_sandbox.py` 4 项（非 root、断网、只读根/工作区、`/tmp` 可写、资源/环境校验、容器清理、`.env` 拒绝、错误摘要拒绝、严格超时）。

## 五、T2 最小人工审批 API

- 复用现有 `approvals` 表和既有状态，**不新增数据库表、字段或迁移**。
- 路由（受 `T2_RUNTIME_ENABLED` 开关保护）：
  - `POST /api/v1/approvals`
  - `GET /api/v1/approvals`
  - `GET /api/v1/approvals/{approval_id}`
  - `POST /api/v1/approvals/{approval_id}/decision`
  - `POST /api/v1/approvals/{approval_id}/withdraw`
- 仅 `founder/admin` 可作批准/拒绝决定；普通成员 403；AI 智能体、质量审核器、QA 与技术角色均不是审批人接口。
- 创建要求任务为 `awaiting_approval`；批准不自动执行、不改变任务状态；拒绝/撤回/过期分别进入对应状态并阻断执行；重复决定 409。
- payload 以 `operation_payload` 包装并计算 `operation_payload_sha256`；内部 `consume` 校验审批状态、任务、operation/payload 指纹、审批人身份，单次消费并审计；并发仅一个成功。
- 该服务当前是受保护操作的内部 gate；T2 没有接入生产部署/外部发布等受保护动作，也没有公开 `consume` API。T2 真实任务在质量审核 pass 后仅到 `awaiting_approval`，没有生成 Approval 行，因为未触发受保护操作。

## 六、预算与真实调用

- 单 T2 任务上限：`$0.50`；T2 受控测试日上限：`20 CNY`；正常日上限：`100 CNY`。
- 真实调用仅使用既有 DeepSeek provider/凭据配置；不新增付费服务、云资源或 API key；不打印或提交密钥。
- 保留证据中的每次真实调用均写入 `ModelUsage` 与 `ModelBudgetReservation`，最终 live 运行的预留全部 `settled`；调用点为 `manager_plan`、`manager_summary`、`quality_review`、`specialist_run`（T2 循环复用既有调用点）。
- 实际成本、调试运行缺口和累计上界见[真实 E2E 证据摘要](./AIC001_TECH_CENTER_T2_REAL_E2E_EVIDENCE_SUMMARY_20270102.md)。

## 七、仍禁止（T2 边界之外）

- 生产/云基础设施、既有生产服务启停、生产部署或外部系统操作。
- 数据库结构/权限/认证/HBA 修改或生产迁移。
- 读取/打印/提交/删除/轮换或转移密钥/凭证。
- 真实 n8n 配置/执行、对外发布、新增付费服务。
- 工具绕过 ToolGateway、任意 shell/网络、Docker Socket、未授权网络访问。
- 自动 push/merge、写 `main` 或未授权分支、修改仓库可见性/访问/分支保护。
- 恢复 S5、恢复/关闭/删除原持续自动任务、自动进入 T3/T4。
- 声称 T2 已验收、ChatGPT 独立审查已完成或技术中心整体完成。
