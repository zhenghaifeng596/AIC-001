# AIC-001｜技术中心 T3-A 安全扫描与 OSV 替代评估

- 文件 ID：`AIC001-T3A-SECURITY-SCANNING-20270102`
- 日期：2027-01-02
- 状态：**未完成完整镜像 CVE 扫描；替代 OSV 扫描发现未解决的严重/高危项。T3-A 未正式验收，不作“无漏洞”声明。**
- 证据：`evidence/security_scan_tool_attempts.txt`、`evidence/dependency_scan_npm_production_audit.json`、`evidence/dependency_scan_pip_audit.json`、`evidence/osv-os-package-scan.json`、`evidence/osv-vulnerability-assessment.json`。

## 一、结论（先看）

| 检查 | 结果 |
|---|---|
| npm production audit | 0 vulnerabilities |
| pip-audit（33 个锁定依赖） | 0 known vulnerabilities |
| Docker Scout | 需要 Docker 登录；未创建/使用 Docker 账号，未执行成功 |
| 官方 Trivy 二进制 | 多次下载超时，50 MB 资产未完整下载；从未执行 |
| 官方 GHCR Trivy 镜像 | 拉取卡在图层，已取消；未执行 |
| **完整镜像 CVE 扫描** | **未完成** |
| OSV 替代 OS 包扫描 | 6 个有包数据库的镜像完成；129 个唯一 CVE 标识：**18 严重、61 高危、42 中危、7 低危、1 未知** |
| 修复状态 | Edge 与 backup/db 的 OSV 匹配均有 fixed 版本但**未重建/未验证**；Debian 13 在 OSV 中无 fixed 事件 |

> **验收建议**：在创始人/安全审查明确批准修复方案或以书面方式接受风险前，不建议将 T3-A 标记为安全验收通过。当前环境已停止且仅曾绑定 localhost；这不消除已安装包漏洞、未来重启暴露或供应链风险。

## 二、依赖审计（不等于镜像扫描）

- npm: 对 `frontend/package.json`/`package-lock.json` 执行生产依赖审计（`--omit=dev`），结果 0 vulnerabilities。
- Python: 使用临时独立 venv 安装 `pip-audit`，对 `deploy/t3a/requirements.lock` 的 33 个依赖检查，0 known vulnerabilities。
- 二者只覆盖锁定的第三方应用依赖；不覆盖 Debian/Alpine OS 包、基础镜像中的其他组件、静态二进制，也不能替代完整镜像 CVE/SBOM/供应链扫描。依赖审计的“0”不能被解读为镜像安全。

## 三、完整扫描工具为何未完成

1. `docker scout cves` v1.28.0 对本地镜像尝试生成 SARIF；返回失败并明确要求 `docker login`/Docker Desktop 登录。按授权边界未创建或使用 Docker 账号，未绕过。无 SARIF 产物。
2. 官方 Trivy v0.77.0 的 GitHub Release 元数据可获取，macOS ARM64 资产 50,112,717 字节；直连和 GitHub API asset redirect 极慢/超时，最后记录下载到 12,150,457 字节后超时（1,029,829 ms），未解压、未执行。运行时目录的 tools 目录只有 0 字节残余，不是扫描结果。
3. 官方 `ghcr.io/aquasecurity/trivy:0.77.0` manifest 可匿名查询，但镜像层拉取长期停滞，任务已取消；本机无 Trivy 镜像。

完整过程（非凭证）见 `evidence/security_scan_tool_attempts.txt`。以上是工具获取/登录限制，不是“未发现漏洞”。

## 四、替代 OSV 扫描方法

- 用本地实际运行镜像的 `/etc/os-release` 与包数据库，提取 Debian 13.8（API、ops-exporter）与 Alpine 3.23.4/3.25.1（Edge、backup、db）的实际已安装包/版本。
- 通过公开 OSV.dev API `/v1/querybatch` 与 `/v1/vulns/{id}` 查询相应 ecosystem/version；把返回的漏洞对象保存后，根据 OSV subject 的 CVSS v3/v4 向量用 `cvss 3.6` 计算 base score：≥9.0 严重、≥7.0 高危、≥4.0 中危、>0 低危；无向量时为 unknown。
- **限制**：这是 OS 包级匹配，不等于可利用性/可达性证明；不检查静态二进制、完整应用文件或缺失包数据库的镜像；不覆盖完整镜像扫描的误报/漏报语义。Prometheus/Alertmanager 是 minimal BusyBox 镜像，无 dpkg/apk 包数据库，**该方法不适用**，其二进制未做镜像级 CVE 扫描。

## 五、OSV 结果明细

| 镜像/族 | 包数 | 匹配行/唯一 CVE | 严重/高危计数 | fixed 事件可用（按匹配行） |
|---|---:|---:|---:|---:|
| API（Debian 13.8） | 87 | 26 / 26 | 6 高（无严重） | 0/26 |
| ops-exporter（Debian 13.8） | 87 | 26 / 26 | 6 高（无严重） | 0/26 |
| Edge（Alpine 3.23.4） | 76 | 103 / 103 | **18 严重、55 高** | 103/103 |
| backup（Alpine 3.25.1） | 63 | 4 / 4（与 Edge 部分重复） | 1 高（无严重） | 4/4 |
| db（Alpine 3.25.1，PostgreSQL 18.7） | 53 | 4 / 4（与 Edge 部分重复） | 1 高（无严重） | 4/4 |
| Prometheus v3.8.0 | 0（无包数据库） | 不适用 | 未覆盖 | 不适用 |
| Alertmanager v0.28.1 | 0（无包数据库） | 不适用 | 未覆盖 | 不适用 |
| **跨镜像唯一 CVE** | — | **129** | **18 严重、61 高** | Edge/backup/db 有；Debian 无 |

计数说明：API 与 ops-exporter 是同一 Debian 包集合，backup/db 的 busybox 匹配是 Edge 的超集关系中有重复；因此跨镜像唯一 CVE 为 129，而不是各行简单相加。中危/低危/未知分别见 JSON 的 `overall.rating_counts`。

### 5.1 Edge 的高/严重项（OSV 有修复版本，但本次未修复）

| 包（实际版本） | 严重/高危数量 | 最高评分 | OSV 中对该 Alpine 版本的 fixed 版本（解决全部对应问题需取足够高的版本） |
|---|---:|---:|---|
| curl 8.17.0-r1 | 17 严重 + 34 高 | 9.8 | 8.19.0-r0 / 8.20.0-r0 / 8.22.0-r0 / 8.23.0-r0 |
| zlib 1.3.2-r0 | 1 严重 + 1 高危 | 9.4 | 1.3.2-r1 / 1.4-r0 |
| libxslt 1.1.43-r3 | 3 高 | 8.8 | 1.1.43-r4 |
| busybox 1.37.0-r30 | 2 高 | 8.7 | 1.37.0-r31 / 1.37.0-r34 |
| pcre2 10.47-r0 | 4 高 | 8.2 | 10.48-r0 / 10.49-r0 |
| musl 1.2.5-r23 | 1 高 | 8.1 | 1.2.5-r24 |
| libxml2 2.13.9-r0 | 8 高 | 7.8 | 2.13.9-r1 / 2.13.9-r2 |
| tiff 4.7.1-r0 | 1 高 | 7.8 | 4.7.2-r0 |
| c-ares 1.34.6-r0 | 1 高 | 7.5 | 1.34.8-r0 |

说明：Edge 的全部 18 个严重项由 **curl 17 个 + zlib 1 个**构成；curl 自身是 17 严重 + 34 高。表中 severity 计数以 JSON 为准。

### 5.2 其他镜像的高项与 Debian 状态

- backup/db：`busybox 1.38.0-r9` 各 4 个匹配，其中 1 高危（最高 7.5），OSV 对该 Alpine 3.25 生态给出 fixed 至 `1.38.0-r12`（4/4 有 fixed 事件）；未重建。
- API/ops-exporter（Debian 13）：共 26 个匹配，6 高危、17 中危、2 低危、1 unknown；高项包括 `util-linux 2.41.5`（最高 8.5）与 `openssl 3.5.10`（最高 7.5）。OSV 的 Debian:13 affected range 未给出 fixed 事件（`urgency` 多为 not yet assigned），不能据此说“无修复”，但按现有 OSV 数据无法确定升级目标；需要 Debian 安全公告/上游补丁评估。
- Edge 所有 103 个匹配在 OSV 的 Alpine 3.23 受影响范围都有 fixed 事件；这表示**存在可升级目标**，不表示单纯改 `apk upgrade` 已在本交付验证。

## 六、修复/处置建议与未解决声明

1. 先由创始人授权变更：选择兼容的 Edge 基础镜像/包版本（至少涵盖上述 fixed 版本）、backup/db 的 busybox 修复；Debian 基础镜像需按 Debian 安全公告确定补丁版本。修改基础镜像摘要/lock 会改变供应链输入，必须形成新提交。
2. 修复后必须重建全部受影响镜像，重新记录镜像摘要、重跑 21 单元测试、18 项运行验收、故障与回滚、隔离/权限、promtool、恢复演练和 OSV/完整镜像扫描；不得只做文本状态更新。
3. 若创始人决定暂不修复，需书面记录风险接受：当前 T3-A 仅本地暂存、无生产数据、Edge 绑定 loopback 且 OUTPUT 出网阻断；但这不抵御宿主/本地攻击、供应链或未来重启/暴露，需明确到期复审。
4. 在修复或书面接受前：**不签发安全验收、不生产部署、不开放公网、不进入 T3-B/C/T4、不恢复自动任务。** 最终环境已停止，未擅自换基础镜像或扩大授权。
