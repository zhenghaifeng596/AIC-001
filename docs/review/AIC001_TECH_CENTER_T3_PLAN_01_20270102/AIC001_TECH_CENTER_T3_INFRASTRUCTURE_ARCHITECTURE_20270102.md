# AIC-001｜技术中心 T3 总体基础设施架构设计

- 文件 ID：`AIC001-T3-INFRASTRUCTURE-ARCHITECTURE-20270102`
- 日期：2027-01-02（Asia/Shanghai）
- 状态：**T3_PLAN_SUBMITTED_PENDING_REVIEW_AND_AUTHORIZATION — T3_NOT_AUTHORIZED — T3_NOT_STARTED**
- 性质：T3 目标架构设计；所有 T3 组件均为**尚未实施**，除非标注为现有能力。
- 分类标签：**E** 现有·已验证；**N** 现有·未在正式生产验证；**D** T3 设计·未实施；**A** 需创始人专项批准；**R** 未解决风险/限制。详见[现状评估](./AIC001_TECH_CENTER_T3_CURRENT_STATE_ASSESSMENT_20270102.md)。
- 依据：[T3 方案总索引](./AIC001_TECH_CENTER_T3_PLAN_INDEX_20270102.md)、T0/T1/T2 已验收成果与 T0 对 T3 的边界。

## 一、设计原则

1. **复用优先**：沿用 FastAPI、SQLAlchemy/Alembic、PostgreSQL、Docker Compose、Vite 静态前端、ModelUsage/ModelBudget、TaskLog/Approval 与 T2 沙箱边界；不推倒重建。
2. **最小复杂度**：T3 首期不引入 Kubernetes、Redis、Celery、消息队列、服务网格或微服务拆分；应用为单 API 进程 + 数据库 + 静态前端，足够支撑当前公司规模。
3. **分阶段、先隔离后生产**：先做 T3-A 本地/Linux 暂存验收，再经专项批准做 T3-B 云端暂存与 T3-C 生产；本轮只设计方案，不实施、不采购。
4. **环境隔离**：开发、测试、暂存、生产使用独立数据库、独立配置、独立密钥、独立域名/端口/网络和独立成本标签；不得把本地测试数据带入生产。
5. **数据保护优先**：生产数据库推荐托管 PostgreSQL 的自动备份/PITR；任何迁移、发布、恢复前必须有可核验备份；无备份不做不可逆操作。
6. **最小权限与人工批准**：生产变更、数据库权限/HBA、密钥、域名/TLS、付费资源、备份恢复、发布/回滚必须由创始人/授权人批准；AI 平台运维角色无直接生产提权。
7. **证据驱动**：健康检查、指标、日志、备份结果、恢复时间、发布/回滚、成本与告警都必须有可核验记录；不得以计划冒充已实施。
8. **成本可控**：正常总预算不超过 100 CNY/日；基础设施设月度上限，模型/自动化设日上限；无自动扩容、无未批准付费服务。
9. **大陆/海外分开治理**：中国大陆与海外采用独立部署栈、独立数据存储与独立备份；不作为跨区域主从或共享数据库；大陆上线前完成 ICP/数据合规判断。
10. **保持暂停边界**：S5、n8n 生产自动化、原持续自动任务继续 paused/disarmed；T3 不恢复它们，T3 不自动进入 T4。

## 二、参考架构总览

```text
                         Internet / 管理者受限访问
                                   │
                         ┌─────────▼─────────┐
                         │  Edge 反向代理     │  TLS/ACME、安全头、限流、
                         │  Caddy / Nginx    │  管理路径来源限制、静态缓存
                         └──────┬──────┬─────┘
                    ┌───────────┘      └────────────┐
                    │ /、静态资源                     │ /api/v1/*
              ┌─────▼─────┐                  ┌──────▼──────┐
              │ Frontend  │                  │ API (FastAPI)│
              │ 静态文件   │                  │ Uvicorn 非root│
              └───────────┘                  └──┬───────┬──┘
                                                │       │
                                      ┌─────────▼──┐  ┌─▼──────────────┐
                                      │ PostgreSQL │  │ DeepSeek API   │
                                      │ 私有网络    │  │ 仅审批后出网   │
                                      └─────┬──────┘  └────────────────┘
                                            │
                             ┌──────────────▼──────────────┐
                             │ 备份作业（加密/校验/异地）   │
                             │ 对象存储或独立备份位置       │
                             └─────────────────────────────┘

  可观测性：健康端点、主机/容器/DB 指标、结构化日志、告警 → 创始人邮箱/IM
  不在此架构中：Redis/Celery、Kubernetes、生产 n8n、S5 自动任务、T2 生产沙箱
```

- **Edge**：T3-A 用 Caddy 或 Nginx 容器；T3-B/C 可用同一容器或云负载均衡器/网关。负责 TLS、HTTP→HTTPS、安全头、请求大小/速率限制、管理路径来源限制、静态前端和 API 反向代理。
- **Frontend**：Vite 构建后的静态文件（`frontend/dist`）由 Edge 或独立静态容器提供；生产同源 `/api/v1`，避免跨域和前端密钥。
- **API**：现有 FastAPI 应用；无状态、可多副本；使用现有 health/live/ready 端点；容器非 root、无 Docker Socket、不可写根文件系统（在兼容性验证后）；默认 `T2_RUNTIME_ENABLED=false`。
- **PostgreSQL**：T3-A 复用现有固定摘要 PostgreSQL 18 镜像（容器内私有网络）；T3-B/C 推荐托管 PostgreSQL（自动备份/PITR、补丁、监控），或成本优化配置下自管 PostgreSQL + WAL-G/pgBackRest（需明确接受更高运维责任）。数据库不公开发布端口。
- **备份**：加密的全量逻辑备份（`pg_dump` custom format）到独立/异地对象存储；生产推荐同时启用托管 DB 的 PITR/自动备份；每日/每周/每月保留；恢复演练。
- **可观测性**：T3-A 用开源 Prometheus + node_exporter + cAdvisor + Alertmanager（可选 Loki/日志采集）；T3-B/C 优先用云厂商原生监控/日志 + 外部合成检查，避免在单台小 VM 上堆叠重型观测栈。日志均需轮转/保留/脱敏。
- **不引入**：Redis、Celery、Kafka、Kubernetes、服务网格、独立搜索集群、生产 n8n、S5 自动任务、T2 生产沙箱。它们当前无证据证明必要；引入需单独论证/批准。

## 三、组件与职责

| 组件 | 选择/复用 | 责任边界 | 状态 |
|---|---|---|---|
| Edge | Caddy 或 Nginx 容器（T3 设计） | TLS、ACME 续期、静态资源、API 代理、安全头、限流、管理路径保护 | D/A |
| Frontend | 现有 React/Vite 构建，静态服务 | 同源前端；不持有服务端密钥；CSP/缓存 | D |
| API | 现有 FastAPI/uvicorn；在 Linux 镜像运行 | 认证/业务/任务/审批/预算/工具网关；不直接执行生产运维 | E（代码）/D（部署） |
| Worker | 现有 A2 仅测试用途；T3 部署默认不启用生产 worker | 若未来启用，需先实现心跳/租约/崩溃恢复、另行批准；不假装可生产 | N/D/A |
| PostgreSQL | 现有 18.x 固定镜像；T3-A 自管，T3-B/C 推荐托管 | 业务与审计数据；独立备份；最小权限；不在公网 | E（本地）/D/A |
| Backup | `pg_dump`/托管备份 + 加密 + 异地 + 恢复脚本 | 数据保护；完整性/恢复演练；密钥分离 | D |
| Observability | T3-A Prometheus/Alertmanager；T3-B/C 云原生 + 外部合成 | 健康/资源/日志/告警/恢复 | D |
| Secret Manager | T3-A Docker secrets/受限宿主文件；T3-B/C 云 Secret Manager | 密钥/凭证注入与轮换；不落盘/不进 Git/不进镜像 | D/A |
| CI/Registry | GitHub Actions（或批准替代）+ 私有/受控镜像仓库 | 测试、扫描、构建、镜像摘要、发布候选；不自动生产发布 | D/A |
| T2 sandbox | 保留现有本地隔离沙箱 | 仅本地/隔离 T2；生产不挂 Docker Socket、不默认启用 | E（本地）/R/A |

## 四、系统依赖与数据流

| 依赖 | 方向/协议 | 用途 | 是否为 T3 新增 | 备注 |
|---|---|---|---|---|
| 浏览器 → Edge | HTTPS 443 | 前端/API | D | 无公网时暂用内网/loopback；正式需域名/TLS |
| Edge → API | 私有网络 HTTP 8000 | 反向代理 | D | API 不在公网监听 |
| API → PostgreSQL | 私有网络/托管 DB TLS | 业务/审计/模型账本 | E（连接）/D（生产） | 应用运行时角色不得 DDL |
| API → DeepSeek API | 仅 HTTPS 出网 | 既有模型调用 | E（代码）/A（生产启用） | 仅白名单出网；不得新增未批准外部 API |
| Backup → PostgreSQL | 只读/备份接口 | 逻辑/物理备份 | D | 独立备份凭据 |
| Backup → 对象存储 | HTTPS/S3 兼容 | 加密异地备份 | D/A | 需付费/存储批准 |
| Observability → API/DB/Host | 本地指标/健康端点 | 监控告警 | D | T3-B/C 可用云原生 |
| 开发/测试 → T2 sandbox | 本地 Docker | T2 隔离执行 | E | 不进入生产 |
| n8n | 无 | S3 本地隔离成果；未在生产运行 | 不新增 | S5 暂停；不得恢复 |
| Redis/Celery/消息队列 | 无 | 无 | 不新增 | 避免不必要复杂度 |

## 五、环境与区域拓扑（T3-A / T3-B / T3-C）

| 环境 | 位置/性质 | 组件 | 数据 | 公网/域名 | 授权与成本 | 状态 |
|---|---|---|---|---|---|---|
| 开发（dev） | 现有 macOS 工作站 | Python venv/宿主 uvicorn、Vite dev、Docker PostgreSQL、T2 沙箱 | 本地/测试数据；非生产 | loopback | 无新云成本 | E（当前） |
| 测试（test） | 现有隔离容器/临时库 | pytest、FakeProvider、隔离 PostgreSQL、T2 沙箱 | 合成/测试数据 | 无 | 现有 | E |
| T3-A 暂存 | 本地 Linux VM 或批准的本地隔离主机 | Edge + Frontend + API + PostgreSQL + Backup + 轻量监控 | 合成/匿名数据；不接生产数据 | 内网/私有或本地 TLS；不购买公网域名 | 无需云采购；需 T3 实施授权 | D/A |
| T3-B 云端暂存 | 选定云区域（单区域） | 同 T3-A，生产式 VM/托管 DB/对象存储/云监控 | 合成/匿名数据；不得直接复制生产数据 | 暂存域名/TLS（如需） | 需 TC-APR-07、区域/预算/供应商批准 | D/A |
| T3-C 正式生产 | 选定云区域正式环境 | 生产式 Edge/API/Frontend/DB/Backups/Monitoring/Secrets | 生产数据；迁移需单独批准 | 生产域名/TLS/ICP（大陆） | 需 TC-APR-07 + 单独生产授权/验收 | D/A |
| 中国大陆生产（若启用） | 大陆独立区域/独立栈 | 独立数据库/备份/监控/密钥/域名 | 数据驻留与跨境评估 | ICP/公安备案、境内 TLS/域名 | 需 T3-APR-05/07 等专项 | D/A |
| 海外生产（若启用） | 海外独立区域/独立栈 | 同上 | 海外数据驻留 | 海外域名/TLS | 需 T3-APR-02/07 等 | D/A |

- **推荐首期**：先完成 T3-A；不采购云资源。T3-B/C 由创始人按本方案另行批准。
- **区域选择**：T3-B/C 默认单区域；中国大陆与海外不共享数据库、不主动做跨区域复制。若同时需要两地业务，建议各自独立栈、独立备份与独立域名；跨境同步/数据转移另行论证。
- **供应商候选（未选定、未采购）**：
  - 阿里云、腾讯云：同时覆盖中国大陆与新加坡/香港等区域，支持 ICP、托管 PostgreSQL、对象存储、云监控/日志；适合大陆+海外同供应商路线（国际区域/账户与计费规则以报价为准）。
  - AWS：适合海外（新加坡/香港等）与成熟云原生监控；中国内地无直接自营区域（需本地合作方/独立合规安排），大陆路线复杂度更高。
  - Hetzner/DigitalOcean 等低成本海外选项：仅作海外/非大陆成本备选；不具备大陆 ICP/本地合规支持。
  - **本方案不指定供应商、不购买资源**；T3-APR-02 要求创始人选择并提交书面报价/预算后再实施。

## 六、网络、端口与隔离

### 6.1 生产/暂存参考网络

- 公网仅开放 **443/TCP** 到 Edge；80/TCP 仅用于跳转 HTTPS（如允许）；管理 SSH **仅管理员来源 IP/VPN/跳板机**，优先密钥认证、禁密码。
- API 容器只暴露在内部 Docker 网络；PostgreSQL 不发布宿主端口；托管 DB 放在私有网络/白名单安全组，仅 API/备份访问。
- 出网白名单：DeepSeek API、批准的对象存储/备份端点、必要的包仓库/镜像仓库（构建时）；生产运行时禁止任意出网。
- **禁止**：MySQL/Redis 等未使用端口、Docker Socket 挂载、特权容器、宿主根目录挂载、T2 沙箱默认启用、n8n 自动化生产运行。
- 管理/运维通道：T3-A 使用受限本地/内网；T3-B/C 使用云安全组/堡垒机/VPN；管理账号 MFA（如实施/批准）。

### 6.2 端口矩阵（目标）

| 服务 | 内部端口 | 对外暴露 | 说明 |
|---|---:|---|---|
| Edge | 80/443 | 443（80 跳转） | TLS、静态/反向代理 |
| API | 8000 | 否（仅 Edge） | 由反代调用 |
| PostgreSQL | 5432 | 否 | T3-A Docker 网络/本机 loopback；T3-B/C 私有网络 |
| Backup | 无常驻端口 | 否 | 定时作业/一次性容器 |
| Prometheus/Alertmanager（T3-A） | 9090/9093 | 否（仅运维内网） | 不暴露公网 |
| node_exporter/cAdvisor（T3-A） | 9100/8080 | 否 | 仅本机/受控网络 |
| n8n/S5 | - | 不启用 | 明确排除 |

## 七、容量与资源基线（规划值）

| 环境 | 计算 | 存储 | 依据/扩展触发 |
|---|---|---|---|
| T3-A | 2 vCPU / 4 GB / 80 GB SSD（建议 Linux VM 或隔离主机） | DB 卷 + 备份/日志独立目录 | 复用现有应用/DB；轻量监控；CPU/内存持续 >70%/80% 或 DB/磁盘 >70% 时评估升级 |
| T3-B/C 参考 | API/Edge/Frontend VM：2 vCPU / 4 GB / 40–80 GB SSD；托管 PostgreSQL：最小可用规格（2 vCPU/4 GB 类，50–100 GB 起，以报价为准） | 对象存储备份 <100 GB/月；保留/增长另算 | API 无状态可横向扩展；T3 首期不做 HA/集群；DB 推荐托管 PITR |
| 备份容量 | 全量 DB 备份通常为压缩后数据库大小量级；按 7日+4周+12月保留估算 | 独立加密存储 | 需在 T3-B/C 前根据实际 DB 大小测量，不虚报 |

- 当前本地应用库只有 37 个应用表，未见表膨胀/高并发证据；T3 首期无需 Kubernetes/Redis。
- 容量指标进入监控；扩容/升级须人工批准，禁止无限自动扩容。

## 八、非功能要求与设计取舍

| 维度 | T3 目标/取舍 | 状态 |
|---|---|---|
| 可用性 | 单区域/单节点起步；Edge/API 容器 restart 策略；API 无状态可复制。T3 不以 99.9% SLA/自动故障切换为承诺 | D |
| 数据保护 | 生产推荐托管 DB 自动备份/PITR + 加密异地逻辑备份；T3-A 必须完成可恢复性演练 | D/A |
| 恢复目标 | T3-A 最低建议 RPO ≤24h、RTO ≤4h；T3-B/C 生产建议 RPO ≤15min（PITR）/RTO ≤2h，最终由创始人批准 | D/A |
| 安全 | TLS、最小权限、秘密管理、容器加固、日志脱敏、网络白名单；MFA/SSO 视批准实施 | D/A |
| 可观测性 | 健康/资源/DB/备份/成本/证书/证书到期/告警；T3-A 开源栈，T3-B/C 优先云原生 | D |
| 成本 | 正常总预算 ≤100 CNY/日；基础设施月度上限 + 模型/自动化日上限；无未批准付费服务 | A |
| 可维护性 | 配置版本化、镜像摘要、发布清单、runbook、最小依赖；不引入不必要中间件 | D |
| 合规 | 大陆 ICP/公安备案、PIPL/数据驻留/跨境评估；海外数据区域选择；法务/创始人决定 | A/R |

## 九、能力分类与待决事项

| 事项 | 分类 |
|---|---|
| FastAPI/PostgreSQL/Vite/Docker/模型预算/健康代码/审计基础 | E（现有；生产未验证） |
| T3 参考 Compose 栈、Edge/TLS、托管 DB、对象存储备份、CI、云原生监控 | D（设计·未实施） |
| 云服务器/托管 DB/域名/TLS/对象存储/监控付费/销售/生产部署/生产 DB 权限/秘密管理 | A（TC-APR-07、T3-APR-02 等） |
| 生产 API 的当前旧版本偏差、无备份、无监控、无 CI、无 MFA/限流、DB superuser、worker 心跳缺失、大陆合规未决 | R |
| 云厂商/区域、托管 vs 自管 DB、月度上限、是否启用大陆/海外双区域 | 待创始人决定（A） |

## 十、关联文档

- [T3 方案总索引](./AIC001_TECH_CENTER_T3_PLAN_INDEX_20270102.md)
- [本地与云端环境设计](./AIC001_TECH_CENTER_T3_LOCAL_AND_CLOUD_ENVIRONMENTS_20270102.md)
- [部署与回滚方案](./AIC001_TECH_CENTER_T3_DEPLOYMENT_AND_ROLLBACK_PLAN_20270102.md)
- [监控、日志、告警与故障处理](./AIC001_TECH_CENTER_T3_MONITORING_LOGGING_ALERTING_AND_INCIDENT_RESPONSE_20270102.md)
- [备份、恢复与验证](./AIC001_TECH_CENTER_T3_BACKUP_RECOVERY_AND_VALIDATION_PLAN_20270102.md)
- [安全、权限与凭证管理](./AIC001_TECH_CENTER_T3_SECURITY_PERMISSIONS_AND_CREDENTIALS_PLAN_20270102.md)
- [成本预算及费用保护](./AIC001_TECH_CENTER_T3_COST_BUDGET_AND_PROTECTION_PLAN_20270102.md)
- [实施阶段及依赖](./AIC001_TECH_CENTER_T3_IMPLEMENTATION_PHASES_AND_DEPENDENCIES_20270102.md)
- [风险与专项授权清单](./AIC001_TECH_CENTER_T3_RISKS_AND_SPECIAL_AUTHORIZATION_REGISTER_20270102.md)
- [T3 测试计划与验收标准](./AIC001_TECH_CENTER_T3_TEST_PLAN_AND_FORMAL_ACCEPTANCE_CRITERIA_20270102.md)
