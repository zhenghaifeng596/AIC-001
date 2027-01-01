# AIC-001｜GitHub 安全治理更新（公开仓库）

- 记录 ID：`AIC001-GITHUB-SECURITY-GOVERNANCE-UPDATE-PUBLIC-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- 仓库：`zhenghaifeng596/AIC-001`
- 当前可见性：**Public**

## 一、当前公开状态与 GitHub 安全能力

| 项目 | 当前状态 |
|---|---|
| 仓库可见性 | Public；`private=false` |
| Secret Scanning | enabled |
| Secret Scanning Push Protection | enabled |
| Secret Scanning Alerts | 0 |
| 未登录仓库主页/API | HTTP 200 |
| 匿名 HTTPS clone | 成功 |
| Deploy Keys | 1 个只读 Deploy Key 仍存在（未删除） |
| 协作者 | 仅 `zhenghaifeng596` |
| Actions Secrets / Hooks / Environments | 0 / 0 / 0 |
| Tags / Releases / Issues / PR | 0 / 0 / 0 / 0 |

## 二、公开化前后扫描结果

- 公开化前：3 个分支（main 1 文件、R4 分支 30 文件、待审分支 97 文件）扫描 0 个凭证/PII 发现；5 个提交、101 个唯一历史 blob 扫描 0 发现；两个 ZIP 共 86 个成员扫描 0 发现。
- 公开化后：使用匿名公开 clone 重新扫描，当前文件、全历史 blob、两个 ZIP 仍全部 0 个凭证/PII 发现；GitHub Secret Scanning 0 告警。
- 历史提交、R4 交付分支、待审分支和三个分支 HEAD 均未变。

## 三、已披露的残余暴露

- `main` 初始化提交作者元数据中的个人邮箱（值不在本报告记录；未重写历史）；
- 历史/交付文档中的本地路径、测试端口、内部数据库名称、隔离实例 `encryption.key` 的路径/存在/权限状态引用（不含密钥内容）；
- 旧安全报告中 PAT 权限范围、Deploy Key 标题/公钥指纹/本地路径等安全态势元数据（不含 Token/私钥值）；
- 测试代码中的测试夹具专用口令、测试邮箱、测试 token 标记（非生产凭证）。

**本次没有删除现有 Deploy Key，没有撤销或轮换 PAT，没有修改生产凭证，没有重写公开历史，也没有修改 R4 已验收交付。**

## 四、公开仓库后续强制规则

1. 公开仓库今后**禁止提交真实 API Key、Token、Refresh Token、GitHub PAT、SSH 私钥、数据库密码、加密密钥、云服务器凭证及未经脱敏的敏感信息**；
2. 所有公开提交/上传前继续执行凭证/PII 扫描；
3. 发现真实凭证时停止、隔离并报告，由创始人决定轮换/撤销；不得自行删除 Deploy Key、撤销 PAT 或扩大权限；
4. 公开仓库不写入本地 `.env`、真实密钥文件或含真实凭证的配置模板；
5. 公开仓库历史中的残余路径/元数据如未来要求彻底移除，必须另行批准历史重写或新仓库方案，不在常规开发中执行；
6. 公开提交前仍须确认不把本地上传报告/审计证据中的敏感细节未脱敏地写入公开仓库。

## 五、与既有报告的关系

本记录是公开可见性变更后的安全治理更新；既有私有状态安全报告保留为历史记录，不修改其内容以迁就当前可见性。当前以本更新报告和公开仓库实际状态为准。
