# AIC-001｜A5 `/health/ready` 测试异步 mock 修复报告

- 报告 ID：`AIC001-A5-HEALTH-READY-ASYNC-MOCK-FIX-REPORT-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**A5_HEALTH_READY_ASYNC_MOCK_FIX_VERIFIED — READY FOR OPTIONAL INDEPENDENT REVIEW**
- 性质：**独立质量修复**；不属于 S4 验收范围，不启动 S3，不修改已提交的 S4 验收包。
- 关联决策：创始人 2027-01-02 对 D-S4-05 的决定——既有 4 项 `/health/ready` 失败单独记录、不阻塞 S4 知识库验收。

## 一、问题与根因

S4 提交时记录的全量后端测试快照为 264 tests、260 passed、4 failed。4 项失败均来自：

- `test_a5_ready_worker_not_required_db_only`
- `test_a5_ready_200_db_ok_worker_fresh`
- `test_a5_ready_503_worker_missing`
- `test_a5_ready_worker_unconfigured`

根因在测试辅助函数：`_db_ok` 是同步函数，但 `health_ready` 路由通过 `await check_database_readiness(settings)` 调用数据库探测；monkeypatch 后返回 `DatabaseReadinessResult` 实例，被直接 `await`，触发：

`TypeError: object DatabaseReadinessResult can't be used in 'await' expression`

这是测试 mock 与异步路由不匹配，**不是生产健康检查逻辑缺陷**。

## 二、修复

仅修改测试辅助函数 `backend/tests/test_a5_health.py` 中的 `_db_ok`：

```diff
-def _db_ok(_: Settings) -> DatabaseReadinessResult:
+async def _db_ok(_: Settings) -> DatabaseReadinessResult:
     return DatabaseReadinessResult(ok=True, reason=None)
```

- 生产代码零改动；
- 未新增或删除测试；
- 未修改测试断言、健康检查协议或响应结构。

## 三、验证结果

| 检查 | 结果 |
|---|---|
| `/health/ready` 测试文件修复前 | 16 tests，4 failures，0 errors |
| `/health/ready` 测试文件修复后 | **16 tests，0 failures，0 errors** |
| 全量后端测试回归 | **265 tests，0 failures，0 errors，0 skipped**（JUnit testcase elements 235，含 subtests） |
| Ruff check | All checks passed |
| Ruff format check | 1 file already formatted |

执行环境：临时隔离 PostgreSQL 容器（`public.ecr.aws/docker/library/postgres@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5`）+ 临时 `ai_company_test` 数据库 + Alembic `upgrade head`；Python 3.13.18 / pytest 9.2.0。测试完成后容器已删除，未触碰生产数据库。

说明：此前 S4 提交包记录的是其提交时点的全量快照（264 tests、4 known failures）；本次全量回归为 265 tests、0 failures，包含当时之后已新增的上传→检索→引用 E2E 用例。本修复本身未增删测试。S4 提交包的历史测试快照保持原样，不回溯改写。

## 四、边界与阶段关系

- **不属于 S4 验收范围**：S4 已提交验收范围为选项 A；D-S4-05 是单独记录的非阻断事项。本次修复是 S4 提交后的独立质量增量，不改变 S4 验收结论、验收范围或 S4 提交包；
- S4 最终审核提交仍为分支 `review-s4-acceptance-final-20270102`、Commit `90dac7045ad5e3f3d566ff63ed7fc9cb9b73020f`，本次不修改该分支；
- **S3 尚未启动**；本修复不构成 S3 实施或阶段启动；
- 未修改数据库结构、权限/角色/认证/HBA，未启停服务，未部署，未增加预算或 live 模型调用；
- 本修复未进行独立审查或创始人正式验收；本报告不声称已经审查通过。

## 五、证据入口

- [修复差异补丁](./AIC001_A5_HEALTH_FIX_DIFF_20270102.patch)
- [修复后测试文件源码快照](./source_snapshot/backend/tests/test_a5_health.py)
- [修复前 JUnit（4 failures，敏感主机/临时路径已去除）](./AIC001_A5_HEALTH_FIX_TARGETED_BEFORE_JUNIT_20270102.xml)
- [修复后 JUnit（16/16）](./AIC001_A5_HEALTH_FIX_TARGETED_AFTER_JUNIT_20270102.xml)
- [全量后端 JUnit（265 tests，0 failures）](./AIC001_A5_HEALTH_FIX_FULL_SUITE_JUNIT_20270102.xml)
- [检查结果摘要](./AIC001_A5_HEALTH_FIX_CHECK_RESULTS_20270102.json)
- [机器证据记录](./AIC001_A5_HEALTH_FIX_EVIDENCE_20270102.json)

## 六、审查请求

请 ChatGPT 在方便时进行独立复核（非阶段验收门）：确认根因属于测试辅助函数 mocks 不匹配、生产代码无需修改；确认修复只改一行测试代码；确认目标测试与全量回归结果。该复核不改变 S4 验收范围，也不构成 S3 启动条件。
