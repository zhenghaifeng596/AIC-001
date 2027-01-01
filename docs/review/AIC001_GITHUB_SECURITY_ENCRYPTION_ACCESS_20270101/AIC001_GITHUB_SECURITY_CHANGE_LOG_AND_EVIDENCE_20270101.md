# AIC-001｜GitHub 安全任务变更记录与证据索引

- 记录 ID：`AIC001-GITHUB-SECURITY-CHANGELOG-20270101`
- 日期：2027-01-01（Asia/Shanghai）

## 一、GitHub 侧变更

| 序号 | 变更 | 结果/证据 |
|---:|---|---|
| 1 | 仓库 `zhenghaifeng596/AIC-001` 由 public 改为 private | API `private=true`；匿名 API 404；分支/历史未变 |
| 2 | 登记仓库级只读 Deploy Key `harness-readonly-20270101` | id `175158611`，`read_only=true`；私有状态下只读克隆通过 |
| 3 | 复核协作者、邀请、Webhooks、Actions、Secrets、Runners、Environments、Fork、Pages | 见机器审计 JSON 与安全审计报告 |
| 4 | 复核 Rulesets、Branch Protection、Secret Scanning 等私有库能力 | 免费私有库不可用，已报告；未付费、未改为公开 |

未创建/合并 PR，未删除/重写历史，未修改 `main`，未删除 Fork（无 Fork），未改 Pages/域名，未改 Actions 设置，未添加 Secret/Webhook/第三方协作者。

## 二、本地安全机制变更

| 文件/路径 | 性质 |
|---|---|
| `AI-Company/scripts/security/scan_secrets.py` | 客户端凭证/PII 扫描器（不输出匹配值） |
| `AI-Company/scripts/security/git-hooks/pre-commit` | fail-closed 提交前扫描钩子模板 |
| `AI-Company/scripts/security/install_git_hooks.sh` | 钩子安装器 |
| `/Users/zhenghaifeng/Desktop/ai自动化/.git/hooks/pre-commit` | 已安装的本地钩子（非 GitHub 远程变更） |
| `AI-Company/scripts/security/age_encrypt.sh` | age 加密工具 |
| `AI-Company/scripts/security/age_decrypt.sh` | age 解密工具 |
| `/Users/zhenghaifeng/.config/aic001/age/aic001_private.age.key` | 新建本地私钥（600，未上传，未输出） |
| `/Users/zhenghaifeng/.config/aic001/age/recipients.txt` | 本地接收方（600，未上传） |
| Homebrew `age` v1.4.0 | 安装的客户端加密工具 |

本地钩子安装位置跨整个 `/Users/zhenghaifeng/Desktop/ai自动化` Git 工作仓库，后续该仓库暂存内容将受扫描保护；不会自动上传文件或修改远程。

## 三、S4 与历史证据并行工作（不在本安全包内修改阶段状态）

- S4 知识引用校验代码增量与测试记录见独立交付目录 `docs/review/AIC001_S4_MODEL_CITATIONS_VERIFICATION_01_20270101/`。
- S0/S1/S2 证据包位于 `docs/review/AIC001_S0_S1_S2_EVIDENCE_PREPARATION_20270101/`，8 个文件，6/6 SHA256 通过。
- R4 已获创始人接受，状态 `R4_FOUNDER_ACCEPTED`，另行记录；未改写 R4 23 文件。
- 未修改 WBS 阶段验收结果；未执行 S3/S4 路线之外的实质开发。

## 四、证据文件

1. [安全审计报告](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_GITHUB_SECURITY_AUDIT_REPORT_20270101.md>)
2. [私有化实施结果](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_GITHUB_PRIVATIZATION_RESULT_20270101.md>)
3. [加密与密钥管理方案](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_ENCRYPTION_AND_KEY_MANAGEMENT_PLAN_20270101.md>)
4. [Harness 与 ChatGPT 访问验证](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_ACCESS_VERIFICATION_HARNESS_CHATGPT_20270101.md>)
5. [凭证泄露检查与阻断实现](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_CREDENTIAL_LEAK_PROTECTION_IMPLEMENTATION_20270101.md>)
6. [机器审计 JSON](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_GITHUB_POST_PRIVATE_API_AUDIT_20270101.json>)
7. 本变更记录
8. [机器可读安全证据](</Users/zhenghaifeng/Desktop/ai自动化/AI-Company/docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_GITHUB_SECURITY_EVIDENCE_20270101.json>)

清单与校验文件见同目录 `AIC001_GITHUB_SECURITY_SHA256SUMS_20270101.txt` 及对应 validation 文件。
