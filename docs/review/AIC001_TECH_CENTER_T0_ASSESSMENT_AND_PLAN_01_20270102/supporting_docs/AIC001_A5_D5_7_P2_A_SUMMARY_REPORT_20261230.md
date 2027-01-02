# AIC-001 D5-7 P2-A｜受限测试角色与数据库权限方案总览

**最终状态：`P2_A_PLAN_READY — PENDING FOUNDER REVIEW`**

**授权性质：仅方案准备。不是角色、ACL、HBA 或测试执行授权。**

- 日期：2026-12-30（Asia/Shanghai）。
- 基线：P1 已通过的只读连接路径结论（H01 使用独立进程内 TestClient 与测试 engine，不访问生产 API/PID 36223/8000）。
- 本轮严格只读；未创建/修改/删除角色；未执行 GRANT/REVOKE；未改 HBA/数据库/schema/表/序列权限；未改源码/测试/配置/`.env`；未设置/注入 `AI_COMPANY_TEST_DATABASE_URL`；未运行 pytest/collect/测试/Ruff；未发送 API HTTP；未操作 PID 36223/8000/API/Worker；未迁移；未改 I-6 日志/历史证据；未 Git 写；未调用模型。

**标记：** `VERIFIED` / `INFERRED` / `UNVERIFIED` / `BLOCKED`。

## 一、结论摘要

| 问题 | 结论 | 状态 |
|---|---|---|
| 当前有哪些登录角色？ | 只有 `aic001_runtime`，唯一自定义角色；同时是 superuser、CREATEDB、CREATEROLE、REPLICATION、BYPASSRLS、INHERIT，拥有全部 9 个数据库 | VERIFIED |
| 候选 `aic001_a5_test_runner` 存在吗？ | 不存在（`pg_roles` 0 行）；无密码、无成员关系、无 ACL | VERIFIED |
| 全部角色/成员关系？ | 17 个角色（1 自定义 + 16 预定义）；只有 3 条预定义角色成员关系（`pg_monitor` 链），runtime 不参与 | VERIFIED |
| 数据库 ACL 现状？ | 9 库属主全为 runtime；PUBLIC 对 9 库有 CONNECT；7 个默认 ACL 库还有 TEMP；`template0`/`template1` 的显式 ACL 仅 PUBLIC CONNECT、无 TEMP；`template0` 不可连接 | VERIFIED |
| a5 schema/对象权限？ | `public` schema 对 PUBLIC 有 USAGE、无 CREATE；38 表/543 列/1 序列/143 索引无 PUBLIC 表/列/序列授权；**2 个 enum 的 typacl 为 NULL，默认 PUBLIC USAGE**；public 用户函数 0；`pg_default_acl` 0 | VERIFIED |
| H01 最低需要什么？ | 角色可登录（经未来批准认证）+ a5 数据库 CONNECT；`SELECT 1` 不需 schema/表/序列/type/TEMP/CREATE 权限 | INFERRED（静态）；动态 BLOCKED |
| 是否只创建角色就能限制访问？ | **不能**。PUBLIC 默认可连接全部数据库；必须同时撤销 PUBLIC 默认连接并只授 a5 CONNECT | VERIFIED（ACL）/ INFERRED（措施） |
| 生产是否受影响？ | 唯一生产 ACL 计划变更：`aic001_min` 撤销 PUBLIC CONNECT；api/runtime 属主/superuser 不变，当前无其他登录角色，无 Worker/迁移，API 36223 不重启；I-6 日志未变 | VERIFIED（现状）/ INFERRED（影响） |
| 现在能验证 H01 吗？ | 不能：角色/密码/HBA/ACL 未实施，无 test DSN 注入和测试授权；H01 当前 skip | BLOCKED |
| 认证边界？ | local/loopback `trust`；发布端口的主机会话在服务端来源为 `172.18.0.1`，匹配 all-host `scram-sha-256`；密码/角色专属 HBA 属 P2-B，本轮未改 | VERIFIED（现状）/ INFERRED（未来匹配） |

## 二、建议的最小目标

1. **候选角色（最终设计，未创建）**：`aic001_a5_test_runner`，`LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS`；无成员关系、无对象属主、无表/列/序列/type/schema 权限。建议实施时先 `NOLOGIN`，P2-B 再设置密码并启用 `LOGIN`。[`INFERRED`/方案]
2. **数据库 PUBLIC**：对 8 个可连接数据库逐库撤销 PUBLIC CONNECT（a2、a3、a4_migration、a4、a5、aic001_min、postgres、template1）；仅 a5 再撤销 PUBLIC TEMP；`template0` 不操作。仅向 runner 授予 a5 CONNECT。[`INFERRED`/方案]
3. **a5 schema/type**：撤销 PUBLIC 的 `public` schema USAGE/CREATE；撤销 2 个 enum 的 PUBLIC USAGE；不改表/列/序列/索引 ACL、对象属主、runtime 权限。[`INFERRED`/方案]
4. **H01**：未来在单独批准窗口，用只注入 a5 runner DSN 的隔离进程运行 H01；验证直接 `SELECT 1`、进程内 `/api/v1/health`、无法连接其他数据库、无创建数据库/角色/对象权限。不得操作生产 API/8000、不得发 HTTP、不得用 runtime 代测。[`BLOCKED` 当前]
5. **回滚**：优先仅移除 runner/授权、保留 PUBLIC 收紧；恢复生产 PUBLIC CONNECT 是重新扩大权限，必须由创始人明确批准，不能自动回滚。[`INFERRED`/方案]

## 三、为什么生产影响可控（当前事实）

- 生产 API PID 36223 的数据库身份是 runtime，runtime 是 `aic001_min` 属主/superuser；撤销 PUBLIC CONNECT 不减损其权限。[`VERIFIED`（环境/目录）/ `INFERRED`（影响）]
- 当前只有 runtime 一个登录角色，无其他现存非 runtime 角色依赖 PUBLIC；容器健康检查也使用 runtime 配置。[`VERIFIED`（当前）]
- 当前无 Worker/迁移进程；本方案不改数据、数据库对象、对象属主、schema、迁移版本、HBA 或 API。[`VERIFIED`（当前）/ 方案]
- I-6 日志仍 413 bytes、SHA256 `6b4ee7abdcb5d25d82b8fe48396908a6b8bda4f3e8a7761cdfaffd5743edd77d`，与历史值一致；本轮未发送 HTTP。[`VERIFIED`（当前）]
- **残余风险**：runtime 仍是超级用户/属主（本方案不改）；未来新数据库可能重新获得 PUBLIC 默认连接；未登记的外部环境/未来 Worker/迁移/角色未知。[`VERIFIED`/`INFERRED`/`UNVERIFIED`]

## 四、当前明确未验证/未执行

- 候选角色不存在、无密码、无 HBA 角色专属规则；P2-A 不设置密码。[`BLOCKED`]
- PUBLIC/schema/type ACL 未变；所有 GRANT/REVOKE 未执行。[`BLOCKED`]
- H01 未运行；当前 shell 无 `AI_COMPANY_TEST_DATABASE_URL`；未注入任何 DSN。[`BLOCKED`]
- 动态正向/负向连接、CREATE 权限、H01 TestClient 响应、新数据库默认权限均未验证。[`BLOCKED`/`UNVERIFIED`]
- 未执行 pytest、pytest collect、测试函数、Ruff、迁移、HTTP、Git 写或模型调用。[`VERIFIED`（本轮操作）]

## 五、交付文件（本目录）

1. 权限现状调查报告：`AIC001_A5_D5_7_P2_A_PERMISSION_STATUS_REPORT_20261230.md`
2. 角色权限矩阵：`AIC001_A5_D5_7_P2_A_ROLE_PRIVILEGE_MATRIX_20261230.md`
3. 数据库 ACL 矩阵：`AIC001_A5_D5_7_P2_A_DATABASE_ACL_MATRIX_20261230.md`
4. PUBLIC 权限依赖分析：`AIC001_A5_D5_7_P2_A_PUBLIC_PRIVILEGE_DEPENDENCY_ANALYSIS_20261230.md`
5. 候选角色定义：`AIC001_A5_D5_7_P2_A_CANDIDATE_ROLE_DEFINITION_20261230.md`
6. 最小权限变更步骤：`AIC001_A5_D5_7_P2_A_LEAST_PRIVILEGE_CHANGE_STEPS_20261230.md`
7. 生产环境影响分析：`AIC001_A5_D5_7_P2_A_PRODUCTION_IMPACT_ANALYSIS_20261230.md`
8. H01 受限角色验证方案：`AIC001_A5_D5_7_P2_A_H01_RESTRICTED_ROLE_VALIDATION_PLAN_20261230.md`
9. 回滚方案：`AIC001_A5_D5_7_P2_A_ROLLBACK_PLAN_20261230.md`
10. 风险清单：`AIC001_A5_D5_7_P2_A_RISK_REGISTER_20261230.md`
11. 文件 SHA256 清单：`AIC001_A5_D5_7_P2_A_FILELIST_20261230.md`
12. 实际 SHA256 校验输出：`AIC001_A5_D5_7_P2_A_SHA256SUMS_VALIDATION_20261230.txt`
13. 验证 JSON：`AIC001_A5_D5_7_P2_A_VERIFICATION_20261230.json`
- 补充：总览（本文件）、原始只读观察记录 `AIC001_A5_D5_7_P2_A_DB_READONLY_OBSERVATIONS_20261230.txt`、SHA256SUMS `AIC001_A5_D5_7_P2_A_SHA256SUMS_20261230.txt`。

## 六、需要创始人逐项决定

1. 是否批准在 8 个可连接数据库逐库撤销 PUBLIC CONNECT（生产仅撤销 CONNECT，TEMP 保留）？
2. 是否批准 a5 撤销 PUBLIC TEMP、schema USAGE/CREATE、两个 enum 的 PUBLIC USAGE？
3. 是否批准候选角色先 `NOLOGIN` 创建、P2-B 单独设置密码并启用 `LOGIN`？
4. 是否接受 runtime 仍为 superuser/对象属主、不纳入 P2-A 降权范围？
5. 是否批准另行的 P2-B 认证/HBA 评审与未来 H01 动态验证窗口？
6. 是否接受未登记环境/未来新数据库需要单独治理？

**最终状态：`P2_A_PLAN_READY — PENDING FOUNDER REVIEW`。** 已完成方案准备并停止；等待创始人逐项审核。未创建角色、未改权限/HBA、未执行测试或 HTTP。
