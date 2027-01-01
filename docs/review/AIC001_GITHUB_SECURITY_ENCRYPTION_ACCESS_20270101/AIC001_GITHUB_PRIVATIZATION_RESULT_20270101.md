# AIC-001｜GitHub 仓库私有化实施结果

- 结果 ID：`AIC001-GITHUB-PRIVATIZATION-RESULT-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- 仓库：`zhenghaifeng596/AIC-001`
- 状态：**PRIVATIZATION_COMPLETED_AND_VERIFIED**

## 一、实施动作

1. 私有化前确认：仓库存在、无公开 Fork、无 Pages、无自定义域名、无无法承受的公开依赖。
2. 用仓库所有者权限的 GitHub API 将 `private` 从 `false` 改为 `true`。
3. 私有化前、后均用只读 Deploy Key 执行 `git ls-remote`。
4. 私有化后重新读取仓库、分支、协作者、部署密钥、Actions、Webhook、Fork/Pages 状态。
5. 私有化后用只读 Deploy Key 克隆交付分支并复核 29 个文件、ZIP SHA256 与 21 项核心清单。

## 二、私有化前后对照

| 项目 | 私有化前 | 私有化后 |
|---|---|---|
| `private` | `false` | `true` |
| `visibility` | `public` | `private` |
| `main` | `443ed407ac08699a18dac51599827d47ac088535` | 同左，未变 |
| 交付分支 | `1b821a04abcdd80c42d018918f738f8f857ef80d` | 同左，未变 |
| Fork 数 | 0 | 0 |
| Pages | `has_pages=false` | `has_pages=false` |
| 交付目录 | 29 个文件 | 29 个文件（只读克隆复核） |
| 匿名访问 | 公开可读 | API 404；公开网页 404 |

## 三、访问复核证据

### 3.1 匿名访问关闭

- 未认证 `GET https://api.github.com/repos/zhenghaifeng596/AIC-001`：**404**。
- 未认证网页访问曾观察到 404；raw 请求曾出现连接重置，不能作为内容可读证据。

### 3.2 Harness 只读 Deploy Key

- 私有化前 `git ls-remote`：返回 `main` 与交付分支 SHA。
- 私有化后 `git ls-remote`：返回相同两个分支 SHA。
- 私有化后只读克隆交付分支：HEAD = `1b821a04abcdd80c42d018918f738f8f857ef80d`。
- 交付目录文件数：29。
- ZIP：144,358 字节，SHA256 `2cccc9e1b80e000b890cc9958cd7a91c196ec77869dbdd67f45b40778ba8be5e`。
- 21 项核心 SHA256 清单：通过。

### 3.3 未破坏的既有内容

- 未重写历史、未删除分支、未合并 PR、未删除 Fork（无 Fork）、未修改 Pages/域名（未启用）。
- 未向 `main` 推送任何交付文件；`main` 仍为初始化 README。
- 未修改学习仓库 remote；`AIC-001` 专用仓库继续使用独立工作流。
- 未执行数据库、服务、部署、认证或 D5-5 操作。

## 四、可见性变化带来的能力影响

私有化后 GitHub Free 账户的私有仓库无法使用 Rulesets、Branch Protection、Secret Scanning、Push Protection、Dependabot/Vulnerability alerts。详见安全审计报告。该变化已通过本地扫描/阻断和最小权限访问方案补偿，但客户端控制不能替代 GitHub 服务端强制；是否升级付费计划由创始人决定。

## 五、尚未解决

- ChatGPT 连接器访问未验证。
- 创始人经典 PAT 仍需创始人后续撤销/轮换。
- 仓库免费私有状态下无服务端 Secret Scanning / 分支保护。
