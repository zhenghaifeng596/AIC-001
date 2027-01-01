# AIC-001｜Harness 与 ChatGPT 访问验证结果

- 报告 ID：`AIC001-ACCESS-VERIFICATION-HARNESS-CHATGPT-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- 仓库：`zhenghaifeng596/AIC-001`（私有）

## 一、结论

| 环境 | 访问身份 | 私有状态下验证结果 |
|---|---|---|
| Harness | 创始人经典 PAT（经 `osxkeychain`，仅用于 API 管理/复核） | **PASS**：仓库 API 200，私有仓库读取正常 |
| Harness | 仓库级只读 Deploy Key | **PASS**：私有状态下只读克隆交付分支成功，29 文件、ZIP 与 21 项 SHA 清单复核通过 |
| ChatGPT | 创始人授权的 GitHub 连接器 | **PENDING / NOT VERIFIED**：无法由 Harness 端枚举或代替验证 |

**不得声称两个环境均已验证。** ChatGPT 侧必须由创始人按第三节完成验证；在证据取得前，该环境保持待验证。

## 二、Harness 侧证据

### 2.1 API 访问

- 认证主体：`zhenghaifeng596`。
- 当前 Token 类型：创始人经典 PAT（本地 `osxkeychain`）。
- 响应头 OAuth scopes：`read:user, repo, user:email, workflow`。
- 私有化后 `GET /repos/zhenghaifeng596/AIC-001`：HTTP 200，`private=true`，`visibility=private`。

**风险：**该 PAT 仍是创始人管理员级别凭据，不符合“独立、最小权限、可撤销”的最终目标。本轮未擅自撤销/轮换创始人凭据；创始人应在完成管理操作后撤销或替换为限定仓库、最小权限的凭据。

### 2.2 只读 Deploy Key

- 私钥路径：`/Users/zhenghaifeng/.config/aic001/github/aic001_harness_readonly_ed25519`（600，无口令）。
- 私有化后 `git ls-remote`：`main=443ed407...`，交付分支=`1b821a04...`。
- 私有化后只读克隆交付分支成功：HEAD `1b821a04abcdd80c42d018918f738f8f857ef80d`。
- 目标目录 29 个文件。
- ZIP：144,358 字节，SHA256 `2cccc9e1b80e000b890cc9958cd7a91c196ec77869dbdd67f45b40778ba8be5e`。
- 核心 SHA256 清单 21/21 通过。

该密钥仅可读、仅绑定 AIC-001，不具备管理员能力，可撤销。

### 2.3 匿名访问

- 未认证 API 返回 404。
- 未认证网页返回 404（raw 曾出现连接重置，不据此声称可读）。

## 三、ChatGPT 侧待验证步骤（需创始人执行）

1. 在 ChatGPT 的 GitHub 连接器/应用授权中，仅选择仓库 `zhenghaifeng596/AIC-001`（如连接器要求，授予只读内容权限）。
2. 请 ChatGPT 实际列出交付分支目录，或读取一个已知文件（例如 R4 报告）并回报其内容哈希。
3. 确认其能读取普通交付文档；不能通过未授权连接器、匿名 URL 或绕过 GitHub 权限访问。
4. 将验证结果、时间、连接器名称/权限范围反馈给 Harness，再填写本表。
5. 若无法验证，保持本报告 PENDING，并由创始人决定是否调整连接器授权或提供可审计的替代审查方式。

**不得把“Harness 可以访问”推导为“ChatGPT 可以访问”。**

## 四、最小权限建议

- ChatGPT：仅通过创始人授权的 GitHub 连接器，最小化仓库范围与权限；不共享管理员密码。
- Harness 管理/上传：使用单独 fine-grained PAT，仅限 AIC-001、仅需内容读写/必要元数据，短期或可撤销；不要继续依赖创始人经典 PAT。
- Harness 只读：继续使用只读 Deploy Key 或只读 fine-grained token，并定期轮换。
- 任何一方均受 GitHub 权限约束，不能绕过仓库私有化或文件加密。
