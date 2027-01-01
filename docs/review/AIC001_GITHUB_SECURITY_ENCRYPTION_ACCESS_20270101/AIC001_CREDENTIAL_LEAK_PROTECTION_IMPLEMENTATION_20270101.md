# AIC-001｜凭证泄露检查与提交前阻断实现报告

- 报告 ID：`AIC001-CREDENTIAL-LEAK-PROTECTION-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- 状态：**CLIENT_SCANNER_AND_PRE_COMMIT_HOOK_IMPLEMENTED_AND_TESTED；SERVER_SIDE_PROTECTION_UNAVAILABLE_ON_FREE_PRIVATE**

## 一、实现内容

### 1.1 扫描器

路径：`AI-Company/scripts/security/scan_secrets.py`。

支持：

- `--staged`：仅扫描 Git 暂存区内容（供 pre-commit 使用）。
- `--all`：扫描当前 Git 仓库所有已跟踪文件。
- `--path <文件或目录>`：扫描指定文件/目录（供交付包/API 上传前检查）。
- `--json`：输出机器可读结果。

检测规则（只输出路径、行号、规则和类别，**永不打印匹配值**）：

- GitHub Token、AWS Access Key、Google API Key、Slack Token、OpenAI 风格密钥、JWT；
- PEM 私钥、age secret key；
- 带密码的 URL；
- 代码/配置中的密钥赋值（测试与文档路径的泛化赋值规则有例外）；
- 非保留示例域的邮箱（保留 `.example`、`.test`、`.invalid` 与 GitHub noreply）；
- 敏感文件名：`.env`、`.git-credentials`、`.netrc`、`id_rsa`、`id_ed25519`、`*.pem`、`*.key`、`*.p12`、`*.pfx` 等。

失败策略：发现任何高风险项即退出 1；扫描器异常退出 2；钩子发现扫描器不可用时 fail closed。

### 1.2 提交前阻断钩子

- 模板：`AI-Company/scripts/security/git-hooks/pre-commit`。
- 安装器：`AI-Company/scripts/security/install_git_hooks.sh`。
- 已安装到本地工作仓库：`/Users/zhenghaifeng/Desktop/ai自动化/.git/hooks/pre-commit`（执行位 755）。
- 行为：只扫描暂存区；发现凭证/敏感文件时阻止提交。
- 未修改任何 remote、跟踪文件、Git 历史或 GitHub 分支治理。

## 二、验证结果

| 检查 | 结果 |
|---|---|
| 扫描器编译与静态检查 | PASS（`py_compile`、ruff check） |
| R4 交付目录（29 文件） | PASS，0 发现 |
| S0/S1/S2 证据包（8 文件） | PASS，0 发现 |
| 安全工具目录（5 文件） | PASS，0 发现 |
| Git 跟踪文件 (`--all`) | PASS，287 文件，0 发现 |
| 当前暂存区 | PASS，0 文件 |
| 一次性仓库正常提交 | PASS，提交成功 |
| 一次性仓库合成 Token | **成功阻断**：退出 1，`BLOCKED ... rule=github_token`，提交数仍为 1，未创建泄露提交 |
| 已安装钩子空暂存运行 | PASS |

## 三、本地工作树发现

全工作树扫描发现 `AI-Company/.env` 存在 API 密钥匹配，并发现 `AI-Company/deploy/minimal/.env`（文件名敏感，未匹配到高置信凭证值）：

- 两个文件均被 `.gitignore` 忽略，未被 Git 跟踪，不在 GitHub 仓库。
- 本报告和扫描输出不包含该值。
- 这是本地配置风险，不是已确认的 GitHub 泄露。
- 建议：保持 ignored；不要让未扫描目录或 API 上传流程带出；由创始人决定是否迁移到系统秘密存储或轮换。

## 四、服务端保护缺口

私有化前公开仓库有 Secret Scanning/Push Protection（0 告警）；私有化后 GitHub Free 私有仓库返回：

- Secret Scanning API 404：disabled。
- Rulesets/Branch Protection API 403：需要 GitHub Pro。
- Dependabot/Vulnerability alerts：disabled。

因此当前只有**客户端**预提交阻断，服务端没有同等强制；Git hooks 不能保护其他机器、其他用户的提交或通过 GitHub API 的直接上传。所有 API 上传前必须显式运行 `scan_secrets.py --path ...`，并在报告中记录结果。恢复服务端能力需要创始人决定是否升级到 GitHub Pro 或调整仓库可见性；本任务未购买任何服务。

## 五、操作规范

1. 本地提交：保持该 pre-commit hook 启用；不要用 `--no-verify` 绕过安全扫描。
2. 交付/API 上传前：

```sh
cd /Users/zhenghaifeng/Desktop/ai自动化
AI-Company/.venv/bin/python AI-Company/scripts/security/scan_secrets.py --path <交付目录> --json
```

3. 发现真实凭证：停止上传/提交，隔离文件，仅报告路径与规则，不打印值；轮换/撤销由有权限主体执行或另行专项授权。
4. 扫描器本身不得接收/打印真实密钥值，不把真实密钥加入允许列表；仅保留非秘密示例域名/测试模式的例外。
