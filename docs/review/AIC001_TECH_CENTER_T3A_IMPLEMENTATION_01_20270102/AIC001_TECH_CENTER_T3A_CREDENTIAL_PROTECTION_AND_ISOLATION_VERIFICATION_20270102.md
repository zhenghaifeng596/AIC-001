# AIC-001｜技术中心 T3-A 凭证保护与隔离验证

- 文件 ID：`AIC001-T3A-CREDENTIAL-ISOLATION-20270102`
- 日期：2027-01-02
- 状态：T3-A 隔离/凭证控制实测通过；未正式验收；不替代生产安全边界。
- 证据：`evidence/sp02_isolation_final.txt`、`evidence/tls_and_egress.txt`、`evidence/tls_provisioned_summary.txt`、`evidence/log_samples.txt`、运行验收 JSON。

## 一、凭证生成与保存

- 运行时由 `provision-runtime.sh` 在仓库外 `$T3A_RUNTIME_DIR/secrets` 独立生成；运行时目录权限 700，secrets 权限 700。T3-A 不复用任何既有服务凭证，未读取既有 `.env`/密钥/私有键。
- 包括合成创始人密码、JWT secret、DB 三角色密码、备份加密口令、独立备份 HMAC key 等；凭证通过 Docker secret/受限文件注入，容器只挂载所需文件。密钥不写入 Git、镜像层、Compose 常量、Helm/K8s、日志或本文档。
- 生成脚本不打印秘密值；`seed-synthetic.py` 不打印密码/JWT。运行时 `.provisioned` 仅记录公共证书摘要/时间/路径；不含私钥或口令。
- 凭证/日志扫描：对当时 16 个 T3-A 凭证文件（排除公共证书等）与 27 个交付文件，0 命中；运行结束后对交付文档/证据的最终扫描结果见 `evidence/final_secret_scan.txt`。容器配置/日志扫描在运行验收中报告 `credential_values_found_in_logs=0`、`credential_values_found_in_container_config=0`。
- 未将任何 T3-A 私钥、证书口令或数据库密码复制到主工作区或提交历史；未做自动轮换/KMS 托管（后续 T3-APR-06）。

## 二、网络隔离与暴露面

| 对象 | 实际配置/验证 |
|---|---|
| 项目 | `aic001-t3a` 独立 project |
| internal 网络 | `aic001-t3a-internal-20270102`，`internal: true`，固定子网 `172.31.250.0/24`；后端不可直接访问外网 |
| ingress 网络 | `aic001-t3a-ingress-20270102`，固定子网 `172.31.251.0/24`，仅 Edge 使用；Docker Desktop 下仅靠 `enable_ip_masquerade=false` 仍可出网，故加入 Edge 默认拒绝 OUTPUT 防火墙 |
| 发布端口 | 仅 `127.0.0.1:8080`（HTTP 跳转/健康，Edge 10080）与 `127.0.0.1:8443`（HTTPS，Edge 10443） |
| 内部服务 | API 8000、DB 5432、ops-exporter 9100、Prometheus 9090、Alertmanager 9093、alert-sink 不发布宿主端口；无 `/metrics` 经 Edge 暴露 |
| Docker Socket | 无挂载；容器内无 Docker Socket 访问 |
| 特权/宿主 namespace | 无 privileged、无 host network/pid、无宿主根挂载；所有服务无 Docker Socket；除 Edge 外其他服务 `cap_drop: ALL` |
| 根文件系统 | API/Edge/DB/exporter/监控/备份均只读根（按服务需要设置 tmpfs）；Edge 额外有 `NET_ADMIN`、`SETUID`、`SETGID` 用于启动防火墙/降权 |
| Edge 启动 | root 仅短时初始化 OUTPUT 防火墙后，通过 BusyBox `su` 切换到非 root `nginx`（UID 101）；Nginx master/worker 与 FIFO 转发进程实测非 root、CapEff=0；ENTRYPOINT 在 iptables 配置失败时 fail-closed |
| Edge 出网实测 | 实际运行镜像内探测：`INTERNET_EGRESS=BLOCKED`、`HOST_ACCESS=BLOCKED`、`API_DNS=OK`；`wget https://pypi.org` 与访问宿主 8000 API 均返回非零失败 |
| 旧服务保护 | 不访问/不修改 8000、55433、n8n、S5；最终复核 PID/容器状态未变 |

Edge 容器的镜像配置用户仍为 root（因为需要启动防火墙；风险 R-T3A-26）；Docker exec/健康检查默认以 root 进入，故测试 Nginx 配置时用 `compose.sh exec -T -u nginx edge nginx -t`，不以默认 root 覆盖 nginx 拥有的 pid 文件。此例外已披露，不作“Edge 全进程永久非 root”声称。

**限制**：Edge OUTPUT 防火墙是容器级控制，不是云安全组、网络 ACL、WAF 或堡垒机；宿主管理员/同主机用户仍可控制容器。没有生产管理员访问、MFA/SSO/VPN、来源限制、集中审计（R-T3A-05/R-T3A-26）。

## 三、TLS 与本地 CA

| 项目 | 实际值 |
|---|---|
| CA | 本地 RSA 3072，自签 CA，有效期 10 年；不安装到 macOS 信任库 |
| 服务器证书 | RSA 2048，CN=localhost；SAN: `localhost, edge, t3a.localhost, 127.0.0.1`；EKU serverAuth；SKI + AKI；basicConstraints CA:FALSE；keyUsage digitalSignature,keyEncipherment |
| 有效期 | 90 天；最终 leaf notAfter `2027-04-02T13:13:53Z`；CA SHA-256 `1072bedfe414570779a98a6f9ee2b0f1239fe53a369e4f00fd16142c5fb79673`；server cert SHA-256 `f44300f4683d0a66cba825c9d2cb995cd343a0de4aba0def6aca735680b8aa0e` |
| 协议 | 容器 Python 实测 TLS 1.2、TLS 1.3 成功，TLS 1.1 被拒绝；宿主机 curl 为 SecureTransport/LibreSSL，无法代表 TLS 1.3 能力（宿主 curl 返回 000），不据此宣称“不支持 TLS 1.3” |
| 证书/配置 | `provision-runtime.sh` 新生成/幂等重跑自测通过；最终 CA/server 链用 Python/OpenSSL 校验证书与握手成功；旧 EC-P256 与缺 AKI 的 RSA 证书归档在运行时 `secrets/retired-*`，不挂载、不提交 |

最终服务证书的 Authority Key Identifier/Subject Key Identifier 已补齐，避免了 Python/OpenSSL 对缺 AKI 的拒绝。没有 ACME、自动续期、公共域名/ICP；证书到期前 14 天告警，手工续期步骤见运维手册，但本次未做真实续期演练（R-T3A-06）。

## 四、容器安全配置核验

- `check-isolation.sh` 最终返回 **ISOLATION_CHECKS=PASS**；覆盖 Compose/容器网络、无 Socket/特权/host namespace、只读根、tmpfs、端口、Edge 实际镜像防火墙探针。
- 所有服务运行无模型 key 环境变量；API 非敏感运行标志为 `APP_ENV=staging`、`MODEL_LIVE_CALLS_ENABLED=false`、`MODEL_DAILY_BUDGET_CNY=0.00`、`MODEL_TASK_BUDGET_USD=0.00`、`T2_RUNTIME_ENABLED=false`、`T2_TOOL_LOOP_ENABLED=false`、`T2_SANDBOX_ENABLED=false`、`WORKER_REQUIRED=false`。
- API 非 root UID 10001；ops-exporter 非 root UID 10002；Edge 长驻 Nginx 为 nginx UID 101。DB/备份/监控按官方镜像约定入口可能需要以 root 或镜像用户启动；均不使用 Docker Socket/宿主根（风险 R-T3A-08）。
- 本地 Docker secrets 属于本机文件注入，无 KMS/Secret Manager、无自动轮换；运行时目录与备份同属单机，不能抵御宿主级入侵（R-T3A-02/07/18）。

## 五、未解决与建议

1. 完整镜像扫描未完成，OSV 替代结果已发现严重/高危包匹配，详见安全扫描报告；这是当前最重要的安全缺口。
2. Edge 启动 root + 受限 capability 的例外、无网络级 ACL、无生产管理员隔离；T3-B/C 需重新设计并由专项评审。
3. 运行时不使用 KMS/密钥托管；生产需 T3-APR-06/TC 专项。
4. final secret scan 和路径扫描应在提交前完成；证据中不得包含凭证值、真实个人路径或主机名。
