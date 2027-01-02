# AIC-001｜技术中心 T3 安全、权限与凭证管理方案

- 文件 ID：`AIC001-T3-SECURITY-PERMISSIONS-CREDENTIALS-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T3_PLAN_SUBMITTED — T3_NOT_AUTHORIZED — NOT_IMPLEMENTED**
- 分类：**E** 现有·已验证；**N** 现有·未生产验证；**D** T3 设计·未实施；**A** 需创始人专项批准；**R** 未解决风险/限制。

## 一、现有安全基础与差距（E/N/R）

### 1.1 现有基础（E/N）

| 项目 | 现状 | 分类 |
|---|---|---|
| 认证 | JWT HS256，访问令牌默认 60 分钟，Argon2 密码哈希；登录失败 5 次/15 分钟窗口后锁定 15 分钟，email key hash，dummy hash 防时序 | E |
| 授权 | 用户角色 founder/admin/member；部分 API 需要 founder/admin/founder；任务访问按所有者/特权 | E |
| 数据库 | PostgreSQL 18；本地容器；应用库在 head；历史 T0 记录运行时仍 superuser/属主，最小权限未实施 | E/R |
| 工具/T2 | 工具网关/AgentTool 授权、路径/分支/密钥拦截；T2 沙箱本地隔离；T2 默认关闭；生产 API 不应挂 Docker Socket | E（T2）/R（生产） |
| 密钥现况 | 本地 `.env`（变量名 19 个，包含 DeepSeek key/JWT secret/DB URL）；`.env` 被 Git 忽略；未见云凭证/T3 flags；未读取/打印值 | E/R |
| 日志审计 | 知识服务 stderr JSON 审计；TaskLog/Approval/ModelUsage/ModelBudget 在 DB；无集中日志/轮转/告警 | E/R |
| 仓库 | GitHub public；无 `.github` CI；AIC-001 分支未包含本地 `scripts/security` 秘密扫描器/钩子 | E/R |
| 认证缺口 | 未发现 MFA、refresh token、通用 API 限流、CORS/TrustedHost 配置；API docs `/docs`/`openapi.json` 默认开启（生产需保护/关闭） | R |
| 容器 | API Dockerfile 非 root UID 10001；PostgreSQL 镜像固定摘要；无生产部署证据；API 基础镜像 python:3.13-slim 标签未摘要固定 | E/N/R |
| 云 | 无云账号/凭证/资源/域名/TLS/付费监控证据；不能假设存在云 IAM 或安全组 | R/A |

### 1.2 关键安全缺口（R）

- 生产暴露前，管理员账号缺少 MFA、通用限流、管理路径来源限制；JWT 单密钥无轮换方案。
- 数据库最小权限/HBA、秘密管理器、生产 API 网络边界、云 IAM 均未实施。
- 生产密钥/凭证的存储、轮换、备份、回收流程未建立。
- 无镜像签名/SBOM/依赖扫描/CI 门禁；公开仓库存在凭证误提交风险。
- 日志可能含任务/知识/工具数据；无统一脱敏、保留、访问控制。
- 大陆 ICP/数据驻留/跨境/隐私合规未决。
- 当前本地运行旧 API 与 T2 基线不一致；不能将其安全状态当作生产状态。

## 二、身份、认证与访问控制（D/A）

| 项 | 目标设计 | 现状/缺口 | 状态 |
|---|---|---|---|
| 角色 | 保留 founder/admin/member；T3 条件性 `tech-platform-operations`（服务身份/智能体）仅按 TC-APR-06；不新增技术总监/T4 角色 | 未创建 | A |
| 管理员 | founder/admin 生产登录必须 MFA（建议 TOTP/SSO）；管理入口限制 VPN/来源 IP/堡垒机；至少不公开暴露 `/docs`、管理 API | 当前无 MFA/来源限制 | D/A |
| 令牌 | JWT secret 按环境独立；短生命周期；如增加 refresh token 需安全设计与审批；HS256 密钥轮换需明确方案 | 当前仅访问令牌、单 JWT secret | D/A |
| 密码/登录 | 保留 Argon2/登录限流；生产前验证密码策略/初始 founder 引导保护；bootstrap 空库初始化后应关闭/限制 | 现有基础 | E/D |
| 授权 | 每个 API 强制执行角色/所有者；平台运维角色只读诊断+经批准运维，不直接读密钥值，不自动生产变更 | T2 已有权限基础 | D/A |
| 服务身份 | 备份/监控/CI/部署/DB 使用不同最小权限账号；禁止共享管理员凭据 | 未建立 | D/A |
| 云端 IAM | 无根账号长期密钥；MFA；实例角色/短期凭据；部署/备份/监控分离；云审计日志 | 无云资源 | D/A |
| 管理审计 | 登录、用户/权限变更、审批、发布/回滚、备份/恢复、密钥访问/轮换、云配置变更均审计 | 部分 DB/知识审计已有；无云/发布审计 | D |

## 三、凭证与密钥管理（D/A）

### 3.1 凭证类别（只列类别/变量名，不记录值）

| 类别 | 示例变量/凭据 | 生产存储 | 轮换/回收 | 状态 |
|---|---|---|---|---|
| 模型 API key | `DEEPSEEK_API_KEY`（生产建议独立 key） | Secret Manager/KMS；T3-A Docker secrets/受限文件 | 按周期/事件；生产 key 不复制本地 | A |
| 数据库 | `DATABASE_URL`/密码；应用、迁移、备份、监控角色密码 | Secret Manager/KMS；不复用 | 按周期/事件；密码不写日志/镜像 | A |
| JWT | `JWT_SECRET` | Secret Manager/KMS；每环境独立 | 轮换方案/会话失效策略需批准 | A |
| 云凭证 | 云 IAM/部署/备份/监控 | 实例角色/短期凭据/CI OIDC 优先，不用长期 access key | 最小权限；禁用根 key；定期审计 | A |
| 备份加密 | age/KMS 密钥 | 与备份分离的 KMS/Secret Manager | 轮换/恢复密钥托管；不可与备份同处 | A |
| 通知/监控 | 邮件/IM webhook/外部监控 API token | Secret Manager | 按周期/事件 | A |
| 容器仓库/CI | registry/CI token | GitHub/云 Secret；最小权限 | 按周期/事件；不写入 PR/日志 | A |
| TLS/DNS | ACME/域名/证书账号 | Secret Manager/云证书服务 | 自动续期/权限最小化 | A |

### 3.2 凭证规则

- 不在 Git、镜像、构建日志、监控、工单/报告、聊天记录中写入真实凭证；不在本方案中读取/打印/修改/轮换任何现有密钥。
- T3-A 可用 Docker secrets 或宿主受限文件（600 权限、独立运行用户）；T3-B/C 生产优先云 Secret Manager/KMS；应用通过环境变量/挂载临时文件读取，不落盘到镜像/日志。
- 生产/暂存/开发使用不同凭证；禁止复用；生产 DB/API key 不得复制到本地开发。
- 密钥最少化：只授予所需服务；备份与生产 API 不共用写权限；CI 不持有生产 DB 凭证；生产发布由人工批准，CI 不自动部署。
- 轮换/应急：制定轮换周期/事件驱动流程；泄露时停止使用、隔离、审计、按批准轮换；当前不执行任何轮换。
- 备份：密钥/凭证的加密备份与数据库备份分离；恢复时从 Secret Manager/密钥托管恢复；禁止把密钥写入数据库备份/普通备份盘。
- 密钥/凭证的最小权限和职责分离写入 T3 实施 runbook 与验收证据。

## 四、数据库最小权限与连接安全（D/A）

**目标**：不再让应用运行时使用 superuser/属主；消除 T0 P2-A 风险。生产变更需批准（T3-APR/TC-APR-07）。

| 角色（建议） | 权限 | 连接来源 | 用途 |
|---|---|---|---|
| `app_runtime` | 仅业务/模型/审计表 DML（SELECT/INSERT/UPDATE/DELETE）；无 DDL/SUPERUSER/CREATEDB/CREATEROLE；必要时仅必要函数/序列 | API 私有网络（TLS/密码/SCRAM） | 应用运行 |
| `app_migrator` | 受控 schema DDL/迁移所需；独立凭据；仅发布/迁移期间使用 | 管理/迁移网络 | Alembic |
| `backup` | 只读/备份所需（pg_dump/复制权限按方案）；无业务写 | 备份网络/独立主机 | 备份 |
| `monitoring` | `pg_monitor` 等只读监控 | 监控网络 | metrics |
| `postgres`/云管理员 | 超级用户/管理；禁止应用使用；MFA/受控 | 管理控制台/VPN | 例外运维 |

- 在私有网络/安全组内仅允许 API/迁移/备份/监控来源；禁止公网 5432；使用 `scram-sha-256`/TLS；限制 `search_path`；限制默认权限/模式属主。
- 应用启动时以 `app_runtime` 运行；不得启动时自动 DDL；迁移单独 job；应用禁 `ALTER/CREATE/DROP`。
- HBA/pg_hba 规则、角色/密码/权限变更须专项批准、备份、记录、回滚；不在本方案中执行。
- 生产 DB 推荐托管服务 + 私有网络 + TLS；自管 DB 需额外主机/补丁/审计/备份责任。
- 数据库审计：连接/慢查询/DDL/权限变更/备份结果；保留与访问控制。

## 五、网络与边界安全（D/A）

- 入站：公网 443 到 Edge；80 仅 HTTPS 跳转（如需要）；SSH 仅管理员来源 IP/VPN/跳板机，密钥认证、禁密码/root 直接登录；DB/API/监控不公网暴露。
- 出站：生产白名单 DeepSeek API、批准的对象存储/备份、必要包仓库/镜像仓库（构建时）；禁止未批准外联；数据库不能主动出网（如可按方案限制）。
- Edge/反向代理：TLS 1.2+、HSTS、CSP、X-Content-Type-Options、Referrer-Policy、请求大小限制、速率限制、管理路径来源限制、隐藏/复制 `Server` 头；API docs/openapi 生产关闭或限制。
- Cloudsecurity：安全组/安全列表/子网/网络 ACL；生产/暂存独立网络；管理员 IP/堡垒机；云审计/告警。
- 应用：API 仅由 Edge 访问；同源前端，避免不必要 CORS；如确需 CORS 需明确来源白名单；TrustedHost 限制 Host 头；登录/文件上传/审批/模型调用限流；防重放/会话安全（如增加刷新令牌需设计）。
- 容器：API/Web 非 root；只读根（兼容性验证后）；`--cap-drop ALL`、`no-new-privileges`、资源/进程限制；不挂 Docker Socket/宿主根；独立网络；T2 沙箱默认关闭，生产 API 不启用 T2 执行。
- T2 沙箱与生产隔离：T2 只在本地/隔离环境；若未来生产 T2 工具执行，需独立运行器/网络/权限/审批，不在本 T3 范围。

## 六、容器、供应链与 CI 安全（D/A）

| 项 | 要求 | 状态 |
|---|---|---|
| 基础镜像 | 固定 digest（Python/Postgres/Edge/Web/监控），定期评估补丁；不使用未固定 `latest` | D |
| 构建 | CI 构建；最小镜像/多阶段；不在镜像中写入密钥/构建参数秘密；生成 SBOM | D/A |
| 依赖 | 锁定 Python/npm 依赖；依赖漏洞扫描；升级需测试/批准；不自动合并高风险升级 | D |
| 镜像 | 镜像扫描；摘要/签名（如采用）；只允许批准摘要上线 | D |
| CI 门禁 | lint/type/test/secret scan/依赖与镜像扫描/迁移检查；发布需人工批准；CI 不自动生产部署 | D/A |
| 供应链 | 限制构建/部署 token 权限；保护 secrets；审计构建 | D/A |
| 仓库 | 公开仓库不得存真实秘密；T3 docs/证据脱敏；不修改仓库可见性/访问/分支保护（未经专项批准） | A/R |

- T3-A 可在本地/受控 CI 运行扫描；T3-B/C 生产构建需批准 CI/镜像仓库/网络。不会在本轮方案准备中创建 workflow/密钥/镜像仓库。
- 本地 fail-closed 秘密扫描器/钩子在当前本地工作区存在，但 AIC-001 基线与 T3 方案分支没有自动 CI；T3 实施需补齐门禁。

## 七、日志、数据保护与隐私（D/A/R）

- 日志默认只记录元数据/错误摘要/审计事件；不默认记录 Prompt、文档正文、代码正文、工具完整参数、Authorization、Cookie、密码/令牌/DB URL/密钥。
- 知识审计已有 JSON/stderr 基础；T3 集中日志需源头脱敏、字段白名单、访问控制、保留/删除策略、审计。
- 日志/备份/监控访问权限：仅授权运维/创始人；生产日志不得公开/出现在公共仓库；证据输出脱敏。
- 数据库备份/日志/监控中的个人信息与业务数据按数据分级、最小化、保留、访问审批；大陆/跨境合规（PIPL/CSL/DSL）由创始人/法务确认。
- 数据主体/删除请求（如适用）需单独流程/法律评估；不在 T3-A 自动化实现。

## 八、权限矩阵（目标）

| 身份 | 生产读 | 生产写/部署 | 密钥值 | 数据库 DDL | 备份/恢复 | 云资源采购 |
|---|---|---|---|---|---|---|
| 创始人 | 是 | 仅经明确批准 | 无直接明文读取；经 Secret Manager 授权 | 仅批准/受控 | 批准 | 批准/采购 |
| 授权 ADMIN | 是 | 按创始人授权 | 最小化/按需，不默认 | 按授权 | 按授权 | 按授权 |
| 普通 member | 仅自身/授权任务 | 业务允许的普通请求 | 否 | 否 | 否 | 否 |
| `tech-platform-operations`（若批准） | 监控/日志/健康只读；诊断 | 仅执行批准 runbook/变更单；不自行生产变更 | 否（不读明文密钥） | 否（除非单独批准工具/操作） | 按批准执行/验证，不单独决定 | 否 |
| API 服务身份 | 业务所需 | 不部署/不改云资源 | 启动注入的必要凭据（不落盘/日志） | 否（迁移账号独立） | 否 | 否 |
| 备份/监控/CI 服务 | 最小只读 | CI 仅构建/发布候选，不直接生产 | 最小范围/短期 | CI 不持生产 DB DDL | 备份账号只能备份/读备份 | CI 不采购 |
| 云根账号 | 仅紧急 | 禁止日常 | 不创建长期 access key | 不用于应用 | 不用于日常 | 仅账单/紧急；MFA |

- 任何生产变更需人工批准、备份和审计；AI/质量审核/自动化不能替代创始人专项批准。
- 角色/权限变更本身是受控变更；T3 不会在方案阶段创建/修改角色、权限、HBA 或密钥。

## 九、需创始人专项批准（A）

- TC-APR-06：`tech-platform-operations` 角色/最小工具；不请求自动化/安全角色。
- TC-APR-07：生产/云/付费基础设施、生产数据库权限/HBA、密钥/凭证/秘密管理器、备份存储/监控、生产服务启停。
- T3-APR-04：生产真实模型/自动化调用、预算与凭据。
- T3-APR-06：秘密管理器、KMS、备份加密密钥、密钥轮换；现有密钥不读取/不修改。
- T3-APR-08：MFA/SSO/VPN/管理员访问与认证变更。
- T3-APR-05：大陆 ICP/隐私/数据驻留/跨境合规。
- 任何仓库可见性/访问/分支保护/CI secrets 变更（如需要）须单独批准；本方案不修改。
- 任何生产数据库/权限/HBA/凭据操作；本方案不执行。

## 十、能力分类与未解决风险

| 事项 | 分类 |
|---|---|
| JWT/Argon2/登录限流/角色/任务访问/T2 网关/沙箱既有基础 | E |
| 无 MFA/refresh/通用限流/CORS/TrustedHost、docs 公开、无秘密管理器、DB superuser、无 CI/镜像扫描、旧运行 API | R |
| T3 生产式 TLS/网络分段/DB 最小权限/Secret Manager/容器加固/CI 安全/审计 | D/A |
| 云账号/IAM/域名/TLS/付费监控/生产 DB/密钥 | A |
| 大陆合规/数据驻留/跨境/隐私法务 | A/R |
| 当前无生产部署/无恢复演练/无安全验收 | R |

## 十一、关联文档

- [T3 总体架构](./AIC001_TECH_CENTER_T3_INFRASTRUCTURE_ARCHITECTURE_20270102.md)
- [监控、日志、告警与故障处理](./AIC001_TECH_CENTER_T3_MONITORING_LOGGING_ALERTING_AND_INCIDENT_RESPONSE_20270102.md)
- [备份与恢复](./AIC001_TECH_CENTER_T3_BACKUP_RECOVERY_AND_VALIDATION_PLAN_20270102.md)
- [成本预算](./AIC001_TECH_CENTER_T3_COST_BUDGET_AND_PROTECTION_PLAN_20270102.md)
- [T3 测试计划](./AIC001_TECH_CENTER_T3_TEST_PLAN_AND_FORMAL_ACCEPTANCE_CRITERIA_20270102.md)
- [专项授权清单](./AIC001_TECH_CENTER_T3_RISKS_AND_SPECIAL_AUTHORIZATION_REGISTER_20270102.md)
