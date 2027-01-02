# AIC-001｜S4 知识库持久化审计 DB 迁移设计提案

- 提案 ID：`AIC001-S4-PERSISTENT-AUDIT-DESIGN-PROPOSAL-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 性质：**设计/审批提案，不是迁移实施记录**；未创建迁移文件、未修改模型、未连接生产数据库。
- 对应待决项：D-S4-01。
- 创始人决策（2027-01-02）：D-S4-01 不作为本次 S4 验收条件，后续独立处理；本文件仅为后续独立处理时的设计参考，**未获迁移/权限实施批准，未创建迁移或表**。

## 一、目的与边界

当前知识库审计通过结构化 stderr 日志实现，未写数据库审计表。S4 若要求数据库持久化审计，建议新增独立追加型表，不修改既有 `knowledge_docs`、用户、项目或任务表结构。

本提案只解决知识库审计持久化；不引入 n8n、Worker、外部日志服务或付费资源，不改变知识权限模型，不读取/保存文档正文或搜索文本。

## 二、建议表结构：`knowledge_audit_events`

| 字段 | 类型/约束 | 说明 |
|---|---|---|
| `id` | UUID PK，默认 `gen_random_uuid()` | 事件 ID |
| `occurred_at` | TIMESTAMPTZ NOT NULL，默认 `now()` | 事件时间；建议只增不改 |
| `action` | VARCHAR(40) NOT NULL | create/read/update/archive/search/upload 等 |
| `outcome` | VARCHAR(20) NOT NULL | success/denied/failure |
| `actor_user_id` | UUID NULL，FK users(id) ON DELETE SET NULL | 不得因用户删除丢失历史 |
| `doc_id` | UUID NULL，FK knowledge_docs(id) ON DELETE SET NULL | 文档删除后仍保留审计 |
| `project_id` | UUID NULL，FK projects(id) ON DELETE SET NULL | 项目范围 |
| `reason` | VARCHAR(120) NULL | denied/failure 的受控原因码，不保存原始异常长文本 |
| `details` | JSONB NOT NULL 默认 `{}`，CHECK `jsonb_typeof(details)='object'` | 仅白名单元数据 |

建议索引：

- `(occurred_at DESC)`；
- `(actor_user_id, occurred_at DESC)`；
- `(doc_id, occurred_at DESC)`；
- `(project_id, occurred_at DESC)`；
- `(action, outcome, occurred_at DESC)`。

建议约束：

- `action`、`outcome` 非空且长度受控；
- `details` 必须为 JSON object；
- `doc_id`、`project_id`、`actor_user_id` 删除时置空，保留事件；
- 可选：`BEFORE UPDATE OR DELETE` 触发器拒绝修改/删除以形成追加型审计；如启用，需明确后续保留期清理的受控方案。

## 三、`details` 白名单

只记录以下非正文元数据：

- `version`、`content_length`、`checksum_sha256`、`tags_count`；
- `query_length`、`term_count`、`result_count`、`project_filter_present`；
- `file_bytes`、`source_bytes`、`extracted_characters`、`extractor`、`source_extension`、`pdf_pages`；
- `changed_fields`、`reason`、`archived`、`already_archived` 等受控状态。

**禁止记录**：文档正文、命中片段、搜索原文、原文件名、标题、`source_uri` 原值、密码、Token、密钥、完整数据库错误/堆栈。

## 四、写入与事务策略（建议）

1. 成功创建/更新/归档/上传：审计行与业务操作在同一事务提交；审计写入失败应使操作失败（或按创始人决定采用独立审计事务）。
2. 拒绝/失败：业务事务可能回滚；应使用独立短事务写入失败/拒绝审计，避免“操作失败但审计丢失”。
3. 搜索/读取：独立审计写入，不与只读操作锁冲突。
4. 读取/查询接口：初版可只提供写库 + 管理员受控查询；是否新增 `GET /api/v1/knowledge/audit` 需另定权限范围，默认仅创始人/管理员。
5. 双写期间保留现有 stderr 结构化日志，便于迁移比对；不删除现有日志。

## 五、迁移与回滚

- 建议迁移版本：`20270102_0004_s4_knowledge_audit`，`down_revision=20261229_0003`（尚未创建）；
- 仅新增表/索引/约束/可选触发器；不修改既有表数据；
- 降级为删除新表，可能导致审计行丢失；如已上线产生审计，回滚前应先导出/备份；
- 上线前需在隔离 PostgreSQL 做 `upgrade head`、`alembic check`、降级/再升级验证；
- 不在本提案中执行任何迁移或生产数据库操作。

## 六、权限与保留期

- 建议复用现有运行时 DB 角色新增表访问（INSERT/SELECT），不新增数据库角色/密码；若为最小权限拆分新角色，需另案批准；
- 追加型触发器/权限限制方案需创始人/审查确认；
- 保留期建议：默认 180 天作为候选，最终由创始人决定；自动清理任务不在本提案授权内，初版不自动删除。
- 禁止公开或向普通用户暴露审计查询；查询需创始人/管理员权限并受项目/文档范围约束。

## 七、验收影响

若批准并完成本迁移与测试，可关闭 D-S4-01；若创始人采用本地/测试范围选项 A，可将此表列为后续专项，不阻塞当前 S4 本地范围验收。**本提案不自行改变 S4 状态。**
