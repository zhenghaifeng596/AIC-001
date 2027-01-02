# AIC-001｜技术中心 T2 独立审查与正式验收申请

- 文件 ID：`AIC001-TECH-CENTER-T2-ACCEPTANCE-APPLICATION-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T2_IMPLEMENTATION_SUBMITTED — PENDING_CHATGPT_INDEPENDENT_REVIEW_AND_FOUNDER_FORMAL_ACCEPTANCE — T2_NOT_ACCEPTED**
- 申请人：T2 实施方（AI 实施会话），不作为审批人。
- 请求：请 ChatGPT 对 T2 实施与证据进行独立审查；在独立审查完成后，请创始人本人决定是否正式验收 T2。
- 本申请**不请求**：恢复 S5、恢复/关闭/删除原自动任务、自动进入 T3/T4、生产/云/密钥/数据库迁移、修改仓库可见性/访问/分支保护。

## 一、申请范围

- 分支：`tech-center-t2-implementation-20270102`。
- T2 实施代码提交：`92e538d8e0473976b276fe59b23bcec78773b2d9`；测试补充提交：`18bccfa70b7fabf46a6bd32f0aebdd0c63c5c998`。
- 父提交：`tech-center-t2-authorization-20270102` / `c17b4628e1f6c901269ddfe319f3201044987a59`。
- 依据：T2 专项授权 `TC-APR-01/02/03/04/05/09`；仅本地/隔离 T2 测试环境。
- 交付物：实施与测试报告、角色/工具权限矩阵、真实 E2E 证据摘要、机器证据、91 项非 live 测试 JUnit、2 项真实 DeepSeek live JUnit、源码差异/清单与校验文件。

## 二、T2 必测矩阵（T2-1～T2-9）对照

| ID | 要求 | 真实 E2E 证据 | 辅助/自动化证据 | 状态 |
|---|---|---|---|---|
| T2-1 | 内部技术任务创建与接收 | RT-01/RT-02 真实任务创建、Task 持久化、TaskLog `task.created`/`task.updated`、经理规划记录 | `test_manager_api.py`、`test_technology_center_t2_api.py`、任务 API 回归 | 已提供证据 |
| T2-2 | 理解任务并形成可执行方案 | RT-01/RT-02 真实 AI 总经理规划出 `TC-SVC-03/04`；真实规划响应存于证据 | `test_technology_center_policy.py`（T2 服务开关/边界）、`test_technology_center_api.py`（T1 可用/规划中服务拒绝）、经理 API 回归 | 已提供证据 |
| T2-3 | 分配给服务绑定角色，错误角色拒绝 | RT-01 真实两子任务绑定 `tech-software-engineer`/`tech-qa-engineer`；RT-02 实现角色在 `main` 被拒绝 | `test_t2_service_binding_refuses_wrong_role_before_any_model_call`、策略/服务绑定测试 | 已提供证据 |
| T2-4 | 经 ToolGateway 调用真实工具/代码执行 | RT-01 真实 `repo.read/write/tests.run`；RT-02 真实写拒绝；真实 Docker 沙箱测试 | T2 API 9 项（角色/授权/限额/Git 分支/写入拒绝）、沙箱 4 项、工具网关回归；`git.create_branch` FakeProvider 集成测试 | 已提供证据；Git 覆盖范围见披露 |
| T2-5 | 保存状态、结果与完整 TaskLog | RT-01 Task/Output（checksum/版本）/TaskLog/ModelUsage/ToolExecution 完整；RT-02 失败状态/拒绝审计/无 Output | 数据库元数据、schema、任务/专业 API 回归；真实证据 JSON | 已提供证据 |
| T2-6 | 独立测试与质量验证 | RT-01 独立 `tech-qa-engineer` 读取并真实运行测试，QA pass；通用质量审核 pass → `awaiting_approval` | QA 不能写代码/自我批准测试；质量/审批状态机测试；`test_t2_qa_role_cannot_write_code_or_self_approve` | 已提供证据 |
| T2-7 | 真实失败/拒绝如实记录 | RT-02 真实 `repo.write` `branch_not_allowed`，任务失败、无 Output；真实模型调用上限调试失败记录 | 模型调用/工具调用上限、沙箱严格超时、审批拒绝/过期/撤回、错误记录测试 | 已提供证据；早期证据缺口见披露 |
| T2-8 | 权限隔离与必要人工审批 | RT-01 无 Approval 行、仅 `awaiting_approval`；RT-02 工具拒绝；T2 角色直接工具调用拒绝 | 审批 API 5 项（成员 403、重复 409、拒绝/撤回/过期、单次消费、并发、payload 指纹）；无授权 fail closed；角色矩阵；不新增 9 工具/数据库迁移 | 已提供证据 |
| T2-9 | 结果反馈给发起部门 | RT-01 owner 通过 API 读取真实 Task/Output/summary/quality 结果；TaskLog 完整；无虚假通知 | 任务访问控制/可见性回归；真实响应保存于证据 | 已提供证据 |

## 三、量化标准对照

| 标准 | 结果 |
|---|---|
| 1. 专项批准前置 | T2 实施使用 `c17b4628…` 授权提交作父；仅在本地/隔离环境启用；未越界到生产、密钥、数据库迁移、云/付费、真实 n8n |
| 2. 组织 | 5 个技术中心角色（新增恰好 2 名：`tech-software-engineer`、`tech-qa-engineer`）；全组织 13 智能体/11 部门/9 专业定义；无额外部门/技术总监 |
| 3. 工具 | 仍 9 个工具；显式 AgentTool 授权；默认关闭；未授权/越权/敏感/分支/次数/超时拒绝并审计；沙箱测试 4 项 |
| 4. 真实执行 | 最终 2 个真实 E2E：RT-01 成功（真实代码/测试/QA）＋RT-02 真实拒绝；2 passed；FakeProvider 不计入真实数量 |
| 5. 任务与证据 | 最终 RT-01/RT-02：Task/Output/TaskLog/ModelUsage/ToolExecution 齐全；无 Approval（未触发受保护动作）；成本/预算/清理记录；早期失败披露 |
| 6. QA/审批 | QA 独立、不能写/自我批准；质量 pass ≠ 人工批准；审批仅 founder/admin；批准不自动执行；未审批不执行受保护操作；AI 不可批准 |
| 7. 成本 | 单任务均 < 0.50 USD；T2 受控测试日累计保守上界 ≤ 8.242838 CNY < 20 CNY；保留证据的真实调用全部记账；缺口披露 |
| 8. 安全/边界 | 无生产/云/密钥/付费/真实 n8n/数据库迁移/S5/自动任务/仓库权限修改；无自动 push/merge；无工具绕过 |
| 9. 审查 | **未完成** ChatGPT 独立审查与创始人 T2 正式验收；本申请不自行标记通过；不进入 T3/T4/恢复 S5 |

## 四、已知缺口与需要独立审查的问题

1. 早期两次真实 live 调试运行未保留完整原始证据（一次证据在测试库清理前未落盘，一次证据目录被重置）；已知成本和上界已计入并披露。
2. 应用日预算账本按一次性隔离测试库分别生效；跨运行累计由操作者根据保留证据核对，保守上界低于 20 CNY；未发现超限，但不是应用跨库自动汇总。
3. 审批服务当前是内部 gate，未接入真实生产受保护操作；T2 真实任务未触发 Approval 行。
4. 最终真实任务只使用了最小工具子集（`repo.read`、`repo.write`、`tests.run`）；未在真实任务中调用 `git.create_branch/stage/commit`。`git.create_branch` 有 FakeProvider 集成覆盖，`git.stage/commit` 仅有角色映射与既有工具网关回归。
5. T2 循环复用 `specialist_run` 预算 call site；这是遵守“不新增数据库迁移”的实现选择，需独立审查确认可接受。
6. `repo.write` 是宿主受控工具写入专用临时工作区；容器只执行 `tests.run`，工作区以只读方式挂载。该边界需独立审查确认是否符合 `TC-APR-04`。

上述事项不影响“已提交实施与测试包”的事实，但可能影响独立审查结论；T2 尚未验收，不以本申请替代独立审查。

## 五、明确非声明

- 本申请不声明 T2 已验收、技术中心整体完成、T1 之后的全部阶段完成、ChatGPT 独立审查已完成、S5 可恢复、自动任务可恢复、生产可部署。
- T1 验收仅代表 T1 阶段；T2 不因 T1 验收自动通过。
- T2 完成并正式验收之前，S5 保持 `S5_PAUSED_PENDING_TECH_CENTER_CORE_ACCEPTANCE`；原自动任务保持 paused/disarmed；T3/T4 不开始。
- 本交付不包含任何密钥/凭据、生产数据库内容、真实 n8n 配置/执行或付费/云资源变更。
