# AIC-001｜GitHub 仓库安全检查报告

- 报告 ID：`AIC001-GITHUB-SECURITY-AUDIT-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- 目标仓库：`zhenghaifeng596/AIC-001`
- 检查方式：GitHub REST API 只读检查、部署密钥只读 Git 访问、历史 blob 扫描、当前交付文件扫描。
- 当前状态：**GITHUB_SECURITY_HARDENING_IMPLEMENTED — CHATGPT CONNECTOR ACCESS VERIFICATION PENDING; FOUNDER CREDENTIAL ROTATION RECOMMENDED**
- 边界：本报告不将任何 S0–DOC0 阶段计入正式验收；不记录任何 Token、私钥、密码或密钥内容。

## 一、结论摘要

| 检查项 | 结论 |
|---|---|
| 仓库可见性 | 已由 public 改为 **private**；匿名 API 访问返回 404 |
| 协作者 | 仅所有者 `zhenghaifeng596`（admin）；无其他协作者，无待处理邀请 |
| 第三方 GitHub Apps / ChatGPT 连接器 | 当前经典 PAT 无法枚举（`/user/installations` 403，`/repos/.../installation` 401）；**状态 PENDING，不能声称不存在或已验证** |
| Deploy Keys | 1 个只读仓库级部署密钥 `harness-readonly-20270101`（id `175158611`，`read_only=true`） |
| Webhooks | 0 |
| Actions | 启用；允许所有 Actions；默认 workflow token 权限为 read，不能批准 PR；Secrets 0；自托管 Runner 0；Environments 0 |
| Pull Requests | 0（无合并、无 PR 治理变更） |
| Fork | `fork=false`，`forks_count=0`，`network_count=0`；无公开 Fork |
| GitHub Pages / 自定义域名 | `has_pages=false`；未发现 Pages 或自定义域名依赖 |
| 分支保护 / Rulesets | 私有化前未启用；私有化后免费账户私有库 API 返回 403（需 GitHub Pro），当前两个分支均 `protected=false` |
| Secret Scanning / Push Protection | 公开期间开启、0 告警；**私有化后免费账户私有库 Secret Scanning API 返回 404（disabled）**，Push Protection 同样不可用 |
| 历史凭证扫描 | 4 个提交、34 个唯一 blob，未发现高置信 Token、密码、私钥、JWT、带密码 URL 或密钥赋值 |
| 个人信息的暴露 | `main` 初始化提交作者使用了创始人个人 QQ 邮箱；该信息在公开窗口可见。历史未重写，仅报告 |
| 本地未跟踪敏感文件 | 本地 `AI-Company/.env` 存在 API 密钥，另有 `AI-Company/deploy/minimal/.env`；两者均被 `.gitignore` 忽略且未被 Git 跟踪，未上传 GitHub。本报告不读取、不输出任何密钥值 |
| Harness 访问 | 创始人 PAT API 访问正常（200）；新增只读 Deploy Key 在私有状态下可克隆交付分支并读取 29 个文件 |
| ChatGPT 访问 | **未验证（PENDING）**；必须由创始人授权的 GitHub 连接器侧验证 |

## 二、仓库状态

| 项目 | 当前值 |
|---|---|
| 完整名称 | `zhenghaifeng596/AIC-001` |
| 地址 | `https://github.com/zhenghaifeng596/AIC-001` |
| 可见性 | `private` |
| 默认分支 | `main` |
| `main` HEAD | `443ed407ac08699a18dac51599827d47ac088535`（仅初始化 README） |
| 交付分支 | `delivery-r4-complete-23files-20261231` |
| 交付分支 HEAD | `1b821a04abcdd80c42d018918f738f8f857ef80d` |
| 交付目录 | `docs/review/AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/` |
| 目录文件数 | 29 = 23 个核心文件 + 6 个上传元数据 |
| 是否 Fork | 否 |
| 是否归档/禁用 | 否 |

私有化没有改变分支、提交历史或 R4 交付内容。详细过程与私有化后远程复核见 [私有化实施结果](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_GITHUB_PRIVATIZATION_RESULT_20270101.md>)。

## 三、访问入口清单

### 3.1 人员与邀请

| 主体 | 权限 | 说明 |
|---|---|---|
| `zhenghaifeng596` | admin / maintain / push / triage / pull | 仓库所有者，唯一协作者 |
| 其他协作者 | 无 | API 协作者列表仅返回所有者 |
| 待处理邀请 | 无 | API 返回空数组 |

### 3.2 部署密钥

| 项目 | 值 |
|---|---|
| 标题 | `harness-readonly-20270101` |
| ID | `175158611` |
| 类型 | `ssh-ed25519` |
| 权限 | `read_only=true` |
| verified | `true` |
| 公钥指纹（非秘密） | `SHA256:hUfD2NWbWX7gJ5SFrUCkTExbK350+3Pzd/QYXGPFXS4` |
| 私钥本地路径 | `/Users/zhenghaifeng/.config/aic001/github/aic001_harness_readonly_ed25519` |
| 私钥文件权限 | `600`（目录 `700`），无口令 |
| 私钥内容/值 | **未输出、未上传、未发送给 ChatGPT** |

该 Deploy Key 只绑定一个仓库、只读、可由所有者撤销；不能修改设置、不能写入分支。它没有口令，保护依赖本机文件权限和系统账户安全，建议在不再需要时撤销或轮换。

### 3.3 GitHub Apps 与 ChatGPT 连接器

| 端点 | 结果 | 说明 |
|---|---|---|
| `/user/installations` | HTTP 403 | 当前经典 PAT 无法枚举用户可访问的 App 安装 |
| `/repos/zhenghaifeng596/AIC-001/installation` | HTTP 401 | 该端点需要 GitHub App 身份 |
| Chrome / Computer Use 浏览器授权 | 之前超时 | 按约束未重试 |

因此 **不能确认“没有其他 GitHub App/连接器”**，也不能确认 ChatGPT 已获得访问。该部分保持 **PENDING**。ChatGPT 只能通过创始人授权的 GitHub 连接器访问；Harness 与 ChatGPT 都不能绕过 GitHub 权限体系。

### 3.4 Actions、Webhooks、环境与 Secrets

| 项目 | 状态 |
|---|---|
| Actions 启用 | `enabled=true` |
| 允许的 Actions | `all` |
| 默认 workflow 权限 | `read` |
| workflow 可批准 PR | `false` |
| Actions Secrets | 0 |
| 自托管 Runner | 0 |
| Environments | 0 |
| Webhooks | 0 |
| Pull Requests | 0 |

当前免费私有仓库上这些设置没有形成额外第三方写入入口；但如果未来加入 workflow，需要单独做供应链与权限审查。

## 四、私有化后的安全能力变化

| 能力 | 公开期间 | 当前私有（Free 账户） |
|---|---|---|
| Secret Scanning | 启用，0 告警 | 404：`Secret scanning is disabled on this repository.` |
| Push Protection | 已开启 | 随 Secret Scanning 不可用，不能依赖 |
| Rulesets | 无 | 403：`Upgrade to GitHub Pro or make this repository public ...` |
| Branch Protection | 无 | 403：需 GitHub Pro；`main` 与交付分支均 `protected=false` |
| Vulnerability alerts | 未检查为开启 | 404：`Vulnerability alerts are disabled.` |
| Dependabot alerts | 未检查为开启 | 403：`Dependabot alerts are disabled for this repository.` |

**影响判断：**私有化关闭了匿名读取和公开协作面，符合最高优先级；但免费私有库失去服务端泄露扫描与分支保护能力。该变化是账户计划/仓库可见性导致的能力不可用，不是本任务删除了既有保护。补偿措施是本地客户端扫描 + 提交前阻断钩子（见 [凭证泄露检查与阻断实现](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_CREDENTIAL_LEAK_PROTECTION_IMPLEMENTATION_20270101.md>)）。服务端扫描/分支保护如需恢复，需创始人决定是否购买 GitHub Pro 或调整可见性；本任务没有购买、没有改为公开、没有修改分支治理。

## 五、历史与当前文件敏感内容检查

### 5.1 Git 历史

- 去重提交数：4。
- 唯一 blob 数：34。
- 检查模式：GitHub Token、AWS Access Key、Google API Key、Slack Token、OpenAI 风格密钥、JWT、PEM 私钥、带密码 URL、密钥赋值、邮箱。
- 高置信凭证匹配：**0**。
- 公开期间 GitHub Secret Scanning 告警：**0**。
- 发现：`main` 初始化提交的作者邮箱为个人 QQ 邮箱（已遮蔽，不在本报告扩散）。该提交必须保留，故不重写历史；风险由私有化降低，但对该邮箱的历史暴露仍应知悉。

### 5.2 当前交付与项目文件

- 23 个 R4 核心文件与上传后的 29 文件目录在公开上传前扫描：无凭证、私钥、密码赋值、JWT、带密码 URL 或邮箱；只包含隔离环境 `encryption.key` 的路径/状态说明，不含密钥值。
- 当前 Git 跟踪基线：`scan_secrets.py --all` 扫描 **287 个文件，0 发现**。
- 本地未跟踪 `AI-Company/.env`：被 `.gitignore` 忽略、未被 Git 跟踪，但含 API 密钥。另发现 `AI-Company/deploy/minimal/.env`，同样被忽略且未跟踪；按文件名规则阻断，未发现高置信凭证内容。两者是本地配置，不在 GitHub，不是本次上传内容。建议保持在受控本机、不要让 hooks/上传流程绕过扫描；如需更高保证，应由创始人决定是否迁移至操作系统/密码管理器密文存储。本任务未读取或轮换这些值。
- 本地 `.tools` 缓存中的邮箱属于工具依赖元数据，不属于项目文件；扫描器已排除该本地缓存目录。

## 六、风险登记

| ID | 风险 | 等级 | 状态 | 建议/责任 |
|---|---|---|---|---|
| R-GH-01 | ChatGPT 连接器实际访问未验证 | 高 | **PENDING** | 创始人按 [访问验证报告](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_ACCESS_VERIFICATION_HARNESS_CHATGPT_20270101.md>) 在 ChatGPT 侧验证 |
| R-GH-02 | Harness 仍可用创始人经典 PAT（`read:user, repo, user:email, workflow`，仓库 admin） | 高 | 未轮换（不在本任务擅自撤销创始人凭据） | 创始人完成本轮后撤销/轮换，改用限定仓库、最小权限、可撤销的 fine-grained token；只读访问可继续用 Deploy Key |
| R-GH-03 | 免费私有库无 Secret Scanning / Push Protection / 分支保护 | 中 | 已确认能力不可用 | 本地扫描与 pre-commit 阻断已启用；如需服务端强制，评估 GitHub Pro（付费）或另建受控上传流程，须创始人决定 |
| R-GH-04 | 本地未跟踪 `.env` 含 API 密钥 | 中 | 未上传 GitHub；本地存在 | 保持 ignored，不在报告/日志打印；必要时迁移到秘密存储或轮换（轮换需创始人决定） |
| R-GH-05 | 只读 Deploy Key 无口令、长期有效 | 中 | 已使用 | 本机 600/700 权限保护；不复制、不发送；停用或按计划轮换 |
| R-GH-06 | 初始化提交含个人邮箱，公开期间曾可读 | 低 | 保留历史未重写 | 不重写历史；私有化限制后续访问；由创始人决定是否接受残余暴露 |
| R-GH-07 | ChatGPT 连接器/其他 GitHub App 无法枚举 | 中 | 未验证 | 由创始人在 GitHub Settings / 连接器侧确认并最小化授权；不要用共享管理员凭据 |

## 七、已实施的安全变更

1. 仓库由 public 改为 private。
2. 新建并登记仓库级只读 Deploy Key，供 Harness 只读访问。
3. 建立本地 secret/PII 扫描器与 fail-closed pre-commit hook；在一次性仓库验证能阻断合成 Token 提交。
4. 安装 age 1.4.0，生成独立本地密钥对，建立敏感文件客户端加密工具与密钥管理方案（详见加密方案）。
5. 生成完整 API 审计、私有化结果、访问验证、扫描/阻断、密钥管理、变更记录及 SHA256 证据。

## 八、未完成与停止条件

- **未验证 ChatGPT 连接器**，不得写成“两个环境均验证通过”。
- 未替代创始人轮换其经典 PAT；未撤销任何创始人凭据。
- 未购买 GitHub Pro，未启用/修改分支治理，未添加 Actions、Secrets、Webhook 或第三方协作者。
- 未删除 Fork、未改 Pages/域名（均不存在或未启用），未重写历史。
- 未执行数据库、服务、部署、认证或 D5-5 操作。
- 未把密钥、Token、私钥内容上传 GitHub 或发送给 ChatGPT。

**最终状态：** `GITHUB_SECURITY_HARDENING_IMPLEMENTED — CHATGPT CONNECTOR ACCESS VERIFICATION PENDING; FOUNDER CREDENTIAL ROTATION RECOMMENDED`
