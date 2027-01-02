# AIC-001｜技术中心 T3-A 停止点检查与异常处理记录

- 文件 ID：`AIC001-T3A-STOP-POINT-EXCEPTIONS-20270102`
- 日期：2027-01-02
- 状态：T3-A 实现与检查停止在“已实施、已验证、未正式验收、环境已停止”的边界；**未进入后续阶段**。
- 说明：失败迭代/修复保留，不把失败报告改写成成功；历史 SP-01 报告正文不改写，差异在本记录追加披露。

## 一、SP 检查与最终停止点

| 检查点 | 实际结果 | 说明/证据 |
|---|---|---|
| SP-01 前置检查 | 已完成检查并提交报告 `f11257e` | 报告中的保留邮箱计划为 `.invalid`，实际用 `.com`（见 E-01/E-10）；未改写旧报告 |
| SP-02 隔离 | 最终 PASS（首次未通过后修复） | `sp02_isolation_final.txt`；匿名卷与 Edge 出网缺陷已修复，实际探针阻断 |
| SP-03 数据库预检查/迁移 | PASS | 新库/卷/角色；38 表、head `20261229_0003`；`sp03_database_pre_api.json`、`sp03_migration.log` |
| SP-04 全栈启动/运行 | PASS | `runtime-acceptance.py` 初次 15/18，修复后最终 18/18 |
| SP-05 真实恢复 | PASS（首次失败后重试） | 全新恢复项目、HMAC/摘要/指纹、38 表/12 行；清理完成；首次大写项目名未创建资源 |
| SP-06 权限/运行态 | PASS | `sp06_database_privileges.json`、DB live 检查；旧服务未变 |
| 交付前停止点 | 隔离/DB/健康复核通过；T3-A 已执行 `compose.sh down`（无 `-v`） | 0 容器、0 T3-A 网络、端口关闭；5 命名卷/6 备份/secrets 保留；旧 8000/55433 未变 |
| 控制面边界 | Goal paused/disarmed（rev 23，roundsStarted 23/24）；定时任务 0 | 只读复核；未修改、未恢复自动任务 |

最终停止是经授权范围后的有意停止；不自动重开、不进入 T3-B/C/T4、不恢复 S5 或原持续自动任务。

## 二、异常/失败及处置

| ID | 发现/失败 | 影响 | 处置/最终状态 |
|---|---|---|---|
| E-01 | SP-01 报告原计划合成域名 `.invalid`；实际 EmailStr 校验拒绝，改用 RFC 2606 文档域名 `example.com` | 前置文档与实际不一致；无真实用户数据 | 新脚本/运行验收使用 `.com`；本记录追加披露；未改写已提交 SP-01 报告 |
| E-02 | 备份镜像继承 PostgreSQL `VOLUME /var/lib/postgresql`，产生匿名卷；SP-02 检查发现 | 资源不可追踪/潜在清理风险 | 增加命名 `backup-scratch` 卷及 restore scratch；清理该 T3-A 匿名卷；最终隔离 PASS |
| E-03 | Docker Desktop ingress 仅 `enable_ip_masquerade=false` 仍可从 Edge 出网/访问宿主服务；SP-02 首次失败 | 隔离边界不成立 | 固定 IPAM 子网；Edge 启动时默认拒绝 OUTPUT，仅允许 loopback/established/Docker DNS/后端 TCP 8000；实际 Internet/宿主访问 BLOCKED；仍披露为容器级防火墙 |
| E-04 | 镜像内 BusyBox `setpriv` 不支持所需参数/行为，无法切换 UID | 无法降权，Edge 初始化失败 | 使用 BusyBox `su`（安装 su-exec 尝试过慢已取消）；最终 Nginx master/worker 与日志转发 UID 101 |
| E-05 | Nginx 以 nginx UID 运行后无法重新打开 `/dev/stderr`，Docker pipe 权限失败 | Edge 启动/日志失败 | tmpfs FIFO `/tmp/t3a-logs/*.pipe` + 同 UID 非 root `cat` 转发循环继承 stdout/stderr；日志测试恢复 |
| E-06 | 初始 EC P-256 证书含 explicit ECC parameters，被 Python/OpenSSL 3.x 校验拒绝 | TLS 客户端验证失败 | 改为 RSA CA 3072/server 2048；旧 EC 证书归档运行时 `retired-*` |
| E-07 | 首个 RSA 证书缺 Authority Key Identifier，Python/OpenSSL 校验失败 | TLS 仍无法通过严格校验 | CA 加 SKI，server 加 SKI + AKI；重新签发；最终证书摘要见隔离报告；旧缺 AKI 证书归档、不挂载 |
| E-08 | Prometheus 测试规则文件更新后旧容器单文件 bind mount 显示 stale/missing | promtool 规则测试失败 | 强制重建 Prometheus；后续 `promtool test rules` 12 组通过 |
| E-09 | promtool 磁盘低阈值测试输入 100/1000 恰好 0.10，却预期 `<0.10` 触发 | 规则测试失败 | 改 50/1000；测试通过，实际规则逻辑未改变 |
| E-10 | 种子首次用 `.invalid` 被 API 422 拒绝；测试 `.test` 也被拒 | 合成数据无法写入 | 使用 `.com`；种子/验收脚本/README 一致；种子幂等重试成功；实际 1 创始人/3 任务/3 文档 |
| E-11 | SP-05 首次临时项目名含大写 `T` 被 Compose 拒绝 | 首次演练未执行 | 时间戳格式改为小写；无资源被创建；重试真实完成 |
| E-12 | 回滚坏镜像 fixture 末尾 `USER nginx`，导致因 iptables 权限失败而非坏 Nginx 配置 | 回滚验收无法证明目标行为 | fixture 保留 root 启动入口；坏配置触发失败、good 镜像回滚成功；最终 PASS |
| E-13 | `check-database-privileges.py` 初版：HBA 为数组导致 coalesce 报错；`compose(check=...)` 调用签名不匹配 | 检查脚本自身失败 | 修复数组访问与调用参数；`--pre-api` 与 live 检查通过 |
| E-14 | 首次运行验收 15/18（监控规则边界、回滚 fixture、最终 Edge access 日志采样） | 三项失败；不把失败算通过 | 修复后整轮重跑 18/18，保留首次失败报告 |
| E-15 | 首次 SP-02 检查失败（匿名卷/出网） | 隔离未被证明 | 修复 E-02/E-03 后重跑最终 `ISOLATION_CHECKS=PASS` |
| E-16 | 预检早期本地缺少 `tech-center-t2-authorization-20270102` 分支名，`git rev-parse` 中断 | 预检证据引用不完整 | 改用 `refs/remotes/aic001/t2-authorization`（`c17b4628…`）；不改历史引用 |
| E-17 | Docker Scout 需登录；Trivy GitHub 资产下载超时、GHCR 镜像拉取停滞 | 完整镜像扫描未完成 | 未创建账号/未用非官方镜像；使用 OSV 替代并披露限制；安全缺口保留为未解决项 |
| E-18 | pre-commit fail-closed secret scanner 将 `01-roles.sh` 的内联 psql 变量 `PASSWORD :'migrator_password'` 判为 `assigned_secret`；首次改用 `format()` 后又在 SQL heredoc 误用了 shell 风格 `#` 注释，临时新库初始化测试失败 | 提交被拦截；角色初始化脚本最终代码需要新库级复测 | 未禁用 hook；改为 `format(%L)` + `\gexec` 与 SQL `--` 注释；全新临时 PostgreSQL（`--network none`、临时卷、用后清理）复测角色属性/成员/属主/三角色登录/负向 DDL 全部通过；最终代码再次运行 runtime acceptance 18/18（`20270102T145219Z`）并再次停止环境；现有 T3-A DB 未被失败测试修改，证据 `evidence/role_init_retest.txt` |

## 三、未纳入“已通过”的内容

- 完整镜像 CVE 扫描未完成；OSV 替代结果有未解决严重/高危（详见安全扫描报告），不被 18/18 运行验收覆盖。
- T2 历史全量 255 项未在新镜像重跑；21 项 T3-A 单元测试和运行验收不能替代。
- 生产 HA/DR、PITR、异地备份、KMS、外部通知、管理员访问、T3-B/C/T4、真实模型/工具/worker/n8n 均未实施/验证。
- 首次失败报告/日志与所有修复后的 PASS 证据均保留；失败没有被删除或改写。

## 四、结束检查

- 运行中最后一次隔离与 DB 检查 rc=0；停止前健康与 HTTPS 200；最终停止后仅 T3-A 容器/网络消失、端口关闭、卷与备份保留。
- 既有 8000/55433/数据库、主工作区既有变更、T1/T2 历史证据未修改；未读取/打印既有 `.env` 或密钥值。
- 交付文档、证据索引、SHA-256 清单将与本记录一同提交到实现分支；最终提交 SHA 由 Git 查询/最终交付说明给出，不在文件中自引用。
