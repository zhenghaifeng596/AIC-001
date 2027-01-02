# AIC-001｜S5-W4 八部门责任主体映射离线校验工具（v1.0）

- 工具包 ID：`AIC001-S5-W4-MAPPING-CHECK-TOOL-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**S5_TOOLING_PREPARED — S5_NOT_ACCEPTED**
- 性质：S5-W4 只读、离线的映射完整性校验工具与自检证据；**不是映射确认记录、不是 S5 验收记录，不改变任何阶段状态**。
- 依据：[S5 入口与责任映射决策请求](../AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_ENTRY_AND_RESPONSIBILITY_MAPPING_DECISION_REQUEST_20270102.md)、[S5-W4 就绪评估与测试设计](../AIC001_S5_W4_READINESS_AND_TEST_DESIGN_01_20270102/AIC001_S5_W4_READINESS_AND_TEST_DESIGN_20270102.md)、[八部门映射草稿 JSON](../AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_EIGHT_DEPARTMENT_MAPPING_DRAFT_20270102.json)。

## 一、用途

创始人确认八部门责任主体映射后，用本工具离线校验“已确认映射文件”的完整性与一致性：

- 恰为 8 个业务部门（`strategy`、`market_research`、`content_marketing`、`sales_customer_service`、`product_rd`、`operations`、`finance`、`hr_admin`）；
- 每行部门名称匹配、责任主体 slug/名称非空、责任范围非空、`confirmed_by_founder=true`；
- 顶层状态为 `CONFIRMED_BY_FOUNDER` 且有非空 `decision_reference`；
- 可选：提供已知智能体清单（只读导出的 slug 列表/对象/`GET /api/v1/agents` 结果形状），逐项核对责任主体 slug 存在。

**边界：** 工具仅读 JSON 文件，不联网、不访问数据库/服务/模型，不读取任何凭证。它证明的是映射文件的完整性与一致性；不能替代创始人真实确认、运行时数据库核验、S5-6 隔离测试、独立审查与创始人验收。

## 二、文件

- 脚本（仓库规范路径）：[`scripts/check_s5_department_mapping_v1.py`](../../../scripts/check_s5_department_mapping_v1.py)
- 自检结果：[SELF_TEST JSON](./AIC001_S5_W4_MAPPING_CHECK_SELF_TEST_20270102.json)
- 当前草稿报告：[DRAFT_REPORT JSON](./AIC001_S5_W4_MAPPING_CHECK_DRAFT_REPORT_20270102.json)
- 机器验证摘要：[VERIFICATION JSON](./AIC001_S5_W4_MAPPING_CHECK_VERIFICATION_20270102.json)

## 三、用法

```bash
# 1) 内置正向/负向自检（仅合成夹具）
.venv/bin/python scripts/check_s5_department_mapping_v1.py --self-test

# 2) 查看当前规划草稿（必然 NOT_READY；退出码 1）
.venv/bin/python scripts/check_s5_department_mapping_v1.py \
  --draft-report docs/review/AIC001_S5_ENTRY_DECISION_REQUEST_01_20270102/AIC001_S5_EIGHT_DEPARTMENT_MAPPING_DRAFT_20270102.json

# 3) 创始人确认后校验正式映射文件（退出码 0 才通过）
.venv/bin/python scripts/check_s5_department_mapping_v1.py \
  --mapping <founder-confirmed-mapping.json> \
  --available-agents <read-only-agent-slug-list.json> \
  --json-out <evidence.json>
```

退出码：`0` = PASS；`1` = FAIL/NOT_READY；`2` = 用法错误。

### 已确认映射文件 schema（摘要）

```json
{
  "schema_version": "aic001.s5.department_responsibility_mapping/1.0",
  "status": "CONFIRMED_BY_FOUNDER",
  "decision_reference": "<创始人决定记录或消息引用>",
  "departments": [
    {
      "department_id": "strategy",
      "department_name": "战略与管理部",
      "responsible_agent_slug": "ai-general-manager",
      "responsible_agent_name": "AI总经理",
      "responsibility_scope": "<创始人确认的责任范围>",
      "confirmed_by_founder": true
    }
    // 其余七个业务部门同理；必须恰好八行
  ]
}
```

`--available-agents` 支持：slug 字符串列表、带 `slug` 的对象列表、或 `{"agents":[...]}` / `{"items":[...]}` / `{"slugs":[...]}` 对象。可由只读 `GET /api/v1/agents` 输出（至少含全部种子 slug）或只读数据库导出提供；本工具不自行查询数据库。

## 四、当前结果（2027-01-02）

- **自检：** 7 项检查全部符合预期（`passed=true`）。覆盖：合成 8/8 通过、缺一部门失败、未确认行失败、空责任范围失败、未知智能体失败、顶层状态未确认失败、草稿报告 NOT_READY。
- **当前草稿：** `status=NOT_READY`，`candidates=3`、`uncovered=5`、`pending_confirmation=8`；未发现缺失部门行。草稿输入 SHA256 为 `7c8917c957a48df5b2a7b8098eea7d6f5e40ee6300fcb0ed15b067d93f5df746`。
- **合成 CLI 正向/负向夹具（仅测试，不作为决定）：** 8/8 已确认 + 已知智能体 → 退出 0；替换为未知智能体 → 退出 1。
- **代码质量：** `ruff check` 通过、`ruff format --check` 通过、`py_compile` 通过。
- 仍未确认的三项候选人及五个未覆盖部门见 S5 决策请求；本工具不改变其状态。

## 五、后续使用条件

1. 创始人明确 D-S5-02（三个候选与五个未覆盖部门如何映射）并形成正式确认记录；
2. 依据决定生成正式映射 JSON（不复用合成夹具）；
3. 以只读方式提供已知智能体 slug 清单（如 `GET /api/v1/agents` 或只读数据库查询）；运行本工具取得 PASS；
4. 在 S5-6 隔离测试库中执行 [就绪评估文档](../AIC001_S5_W4_READINESS_AND_TEST_DESIGN_01_20270102/AIC001_S5_W4_READINESS_AND_TEST_DESIGN_20270102.md) 的 S5 测试矩阵（含真实 DB 存在性与运行链路），提交独立审查与创始人验收。

**结论：本工具为 S5-W4 准备了一件可复用的离线校验工具并通过自检；当前映射仍为未就绪，S5 仍未验收。**
