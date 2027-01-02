# AIC-001｜技术中心 T3-A 数据库最小权限与安全报告

- 文件 ID：`AIC001-T3A-DATABASE-SECURITY-20270102`
- 日期：2027-01-02
- 状态：T3-A 新库实施与实测通过；未正式验收；旧数据库完全未修改。
- 主要证据：`evidence/sp03_database_pre_api.json`、`evidence/sp03_migration.log`、`evidence/sp06_database_privileges.json`、`evidence/runtime_acceptance_20270102T145219Z.json` 中 `database_privilege_invariants`。

## 一、独立数据库与环境

| 项目 | 实际值 |
|---|---|
| 镜像 | PostgreSQL 18.7（Alpine 3.25.1），固定 digest |
| 项目/卷 | `aic001-t3a` / `aic001-t3a-dbdata-20270102`，新命名卷 |
| 数据库 | `t3a`，独立于既有 `aic001-minimal` 数据库 |
| 迁移工具 | Alembic；head `20261229_0003`；未新增业务迁移 |
| 模式/表 | `public` schema；38 张表 = 37 应用表 + `alembic_version` |
| 所有者 | 数据库和 `public` schema owner 为 `t3a_migrator`；38 表 owner 均为 `t3a_migrator` |
| 合成数据 | users 1、agents 0、tasks 3、knowledge_docs 3、approvals 0（总计 12 行） |
| 既有数据库 | 55433 代理/PID 30569、`aic001-minimal-db-1` `ff1d25b1…` 未启停/迁移/改动 |

DB 容器不发布宿主端口，仅位于 T3-A internal 网络；运行时有只读根、tmpfs、cap_drop ALL、无 Docker Socket、无宿主 namespace。`/var/lib/postgresql/data` 是命名卷。数据库卷自身未加密，且 T3-A 只有合成数据（风险 R-T3A-16）。

## 二、角色设计

| 角色 | 属性/成员资格 | 用途 | 负向约束 |
|---|---|---|---|
| `t3a_migrator` | NOSUPERUSER、NOCREATEDB、NOCREATEROLE、NOINHERIT；非 app 组成员 | 迁移与对象 owner | 不给 API 使用；无超级用户 |
| `t3a_app` | NOSUPERUSER、NOCREATEDB、NOCREATEROLE、NOINHERIT | API 运行连接 | 无 CREATE DB/TEMP、schema DDL、TRUNCATE；无备份读权限之外的额外角色 |
| `t3a_backup` | NOSUPERUSER、NOCREATEDB、NOCREATEROLE、INHERIT；成员 `pg_read_all_data` | 备份最小只读 | 无 INSERT/DDL/超级用户；仅读数据 |

API 进程实际连接属性经检查为 `current_user=t3a_app`、`superuser=false`、`createdb=false`、`createrole=false`。迁移角色和 API 角色均未授予备份的读角色；备份角色没有业务写入权限。角色密码由运行时脚本独立生成，通过受限文件注入，不在 Git/日志/容器镜像或本文中出现。

## 三、权限矩阵与负向测试（实测）

| 检查 | `t3a_app`/结果 | `t3a_backup`/结果 |
|---|---|---|
| CONNECT 到 `t3a` | 允许（`app_connect=t`） | 只读备份连接 |
| CREATE DATABASE / TEMP | 拒绝（f） | 不授予 |
| CREATE schema / 表 DDL | 拒绝（f）；负向 CREATE TABLE 被拒绝 | 不授予 |
| ALTER TABLE | 负向操作被拒绝 | 不授予 |
| CREATE ROLE | 负向操作被拒绝 | 不授予 |
| tasks SELECT/INSERT/UPDATE/DELETE | 允许（业务所需 DML） | SELECT 允许 |
| tasks INSERT | app 允许 | **拒绝**（`backup_task_insert=f`） |
| tasks TRUNCATE | **拒绝**（f） | 不授予 |
| 角色创建/提权 | app/migrator/backup 均不可 | 同左 |

`check-database-privileges.py --pre-api` 通过；全量 live 检查通过；运行时验收中的 `database_privilege_invariants` 通过。检查覆盖属主、表数量、角色成员资格、DDL 负向、API 实际连接和任务/知识/用户等合成数据计数。

## 四、认证与网络配置

- HBA 实测：`local` 为 trust；所有 `host`（127.0.0.1、::1、all）使用 `scram-sha-256`；replication 的 host 也使用 scram；没有 trust 的 host 规则。
- PostgreSQL 只监听容器内部网络，不发布宿主端口。`local trust` 是本地容器内 socket 管理的简化，依赖容器边界与宿主控制；不属于生产级管理员认证方案（风险 R-T3A-19/05）。
- 未修改既有 HBA；没有把 T3-A 角色/数据库规则用于生产。生产数据库/HBA/管理员访问仍需单独批准和演练。

## 五、运行与失败处理含义

- DB 停止时：API ready 变 503、Edge 返回 503、`T3ADatabaseUnreachable`、`T3AApiNotReady`、`T3ABackupFailed` 告警实际触发；重启后 API ready、按需备份成功并恢复。
- API 不因数据库不可用而绕过权限/认证；恢复演练使用全新 restore-db/卷/内部网络，恢复库名限制为新的 `t3a_restore*`，不覆盖活动库。
- 恢复验证了 38 表、12 行、Alembic `20261229_0003` 与逐表指纹；这是数据校验，不自动证明应用级切换（风险 R-T3A-17）。

## 六、未解决/后续

1. 未验证生产数据库引擎版本、云盘加密、HBA/管理员访问、备份账户/KMS、PITR、只读副本、灾备切换；均需后续专项。
2. 未做长时间锁/慢查询/大表容量/并发压测；T3-A 只验证小型合成库上的核心行为。
3. DB 镜像和备份镜像 OSV 扫描有 busybox 漏洞匹配（见安全扫描报告），未在本次修复。
4. 本报告的 PASS 仅证明 T3-A 角色/权限/迁移基线，不代表生产数据库安全验收。
