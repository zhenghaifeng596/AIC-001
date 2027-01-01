# AIC-001｜待审核项目统一入口（2027-01-01）

- 入口 ID：`AIC001-PENDING-REVIEW-INDEX-20270101`
- 日期：2027-01-01（Asia/Shanghai）
- GitHub 仓库：`zhenghaifeng596/AIC-001`（**私有**）
- 审核分支：`review-pending-20270101`
- 基线与保留：从 R4 交付分支 HEAD `1b821a04abcdd80c42d018918f738f8f857ef80d` 创建独立审核分支；不覆盖 `main`，不改写 R4 交付分支，不合并 PR。
- 访问方式：ChatGPT 必须通过创始人授权的 GitHub 连接器访问；本环境无法替代验证 ChatGPT 侧实际访问。
- 审核性质：本入口仅汇总**待独立审查、待创始人决定或待验收**的材料；不构成验收，不改变任何阶段状态。

## 一、建议 ChatGPT 阅读顺序

1. 本入口文件；
2. 下面的待审核项目清单，按项目阅读对应报告与审核请求；
3. 如需审查代码，阅读 `source_snapshot/` 中当前版本源码及对应包的源码差异补丁；
4. 机器证据 JSON、测试 JUnit/摘要、SHA256 清单用于交叉核对。

请 ChatGPT 输出：

- 对每个项目的独立审查结论；
- 发现的问题、严重级别和文件/行号依据；
- 是否建议创始人验收/接受，以及需要补充的证据或修复；
- 不要修改阶段状态，不要代替创始人作出验收决定。

## 二、待审核 / 待决定项目清单

| 顺序 | 项目/工作包 | 当前状态 | 入口报告 | 需要谁决定 |
|---:|---|---|---|---|
| 1 | S0 阶段 0 历史验收冲突 | `CONFLICTED / UNVERIFIED`；不裁定有效/无效 | [S0 证据](<../AIC001_S0_S1_S2_EVIDENCE_PREPARATION_20270101/AIC001_S0_HISTORY_ACCEPTANCE_CONFLICT_EVIDENCE_20270101.md>) | 创始人决定 |
| 2 | S1 旧 V1 阶段 1–4 映射 | `MAPPING_PENDING_FOUNDER_CONFIRMATION` | [S1 映射证据](<../AIC001_S0_S1_S2_EVIDENCE_PREPARATION_20270101/AIC001_S1_OLD_V1_STAGES_1_4_MAPPING_EVIDENCE_20270101.md>) | 创始人确认 |
| 3 | S2 / S2-W1 首个多智能体团队最终验收复核 | `IMPLEMENTED_PENDING_FINAL_ACCEPTANCE` | [S2 验收请求](<../AIC001_S0_S1_S2_EVIDENCE_PREPARATION_20270101/AIC001_S2_INDEPENDENT_REVIEW_AND_FOUNDER_ACCEPTANCE_REQUEST_20270101.md>) | ChatGPT 独立审查 + 创始人最终验收 |
| 4 | S4 模型知识引用强制校验增量 | `S4_MODEL_CITATIONS_INCREMENT_COMPLETED`；S4 仍为部分实现 | [S4 引用校验报告](<../AIC001_S4_MODEL_CITATIONS_VERIFICATION_01_20270101/AIC001_S4_MODEL_CITATIONS_VERIFICATION_REPORT_20270101.md>) | ChatGPT 独立审查 + 创始人决定是否认可增量 |
| 5 | S4 文件上传与正文抽取增量 | `S4_UPLOAD_EXTRACTION_INCREMENT_COMPLETED`；**已暂停待审**；S4 仍为部分实现 | [S4 上传/抽取审核请求](<../AIC001_S4_KNOWLEDGE_UPLOAD_EXTRACTION_01_20270101/AIC001_S4_KNOWLEDGE_UPLOAD_EXTRACTION_REVIEW_REQUEST_20270101.md>) | ChatGPT 独立审查 + 创始人决定是否认可增量及下一步 |
| 6 | GitHub 仓库安全、私有化、加密与访问治理 | 私有化、Deploy Key、本地加密/阻断已实施；**ChatGPT 连接器访问 PENDING**；PAT 轮换待创始人 | [GitHub 安全审计报告](<../AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/AIC001_GITHUB_SECURITY_AUDIT_REPORT_20270101.md>) | ChatGPT/创始人审查 + 创始人多项决定 |
| 7 | R4 验收后下一阶段路线 | R4 已 `R4_FOUNDER_ACCEPTED`；路线仅为建议 | [下一阶段路线建议](<../AIC001_R4_ACCEPTANCE_AND_NEXT_STAGE_ROUTE_20270101/AIC001_NEXT_STAGE_IMPLEMENTATION_ROUTE_RECOMMENDATION_20270101.md>) | 创始人决定 D1–D10 |
| 8 | 项目开发大纲 V1.1（新增7.4节“阶段成果自动上传GitHub与审查提示”） | DRAFT V1.1；7.4节为创始人2027-01-01直接工作指令；整份大纲仍待审查/正式批准 | [项目开发大纲 V1.1](<../../governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.1.md>) / [修订说明](<../../governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_V1.1_REVISION_NOTE_20270101.md>) | ChatGPT 审查 + 创始人正式批准 |

> S0/S1/S2 证据包未重跑历史测试，不将规划接受或本入口视为阶段验收。S2-3 既有验收记录保持不动。
> S4 两个增量均未完成 S4 阶段全部剩余任务，正式状态仍为 `PARTIALLY_IMPLEMENTED_NOT_ACCEPTED`。

## 三、项目包位置

相对仓库根目录：

- `docs/review/AIC001_S0_S1_S2_EVIDENCE_PREPARATION_20270101/`（8 个文件）
- `docs/review/AIC001_S4_MODEL_CITATIONS_VERIFICATION_01_20270101/`（9 个文件）
- `docs/review/AIC001_S4_KNOWLEDGE_UPLOAD_EXTRACTION_01_20270101/`（10 个文件）
- `docs/review/AIC001_GITHUB_SECURITY_ENCRYPTION_ACCESS_20270101/`（10 个文件）
- `docs/review/AIC001_R4_ACCEPTANCE_AND_NEXT_STAGE_ROUTE_20270101/`（5 个文件）
- `docs/review/AIC001_PENDING_REVIEW_20270101/`（本入口、清单、校验、ZIP、源码快照）
- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_DRAFT_V1.1.md`（新增项目大纲版本；V1.0保留不改）
- `docs/governance/AIC-001_PROJECT_DEVELOPMENT_MASTER_PLAN_V1.1_REVISION_NOTE_20270101.md`（版本关系与变更说明）

R4 已接受包仍在：

- `docs/review/AIC001_FINAL_PLANNING_02_REMEDIATION_01_20261231/`（23 个核心文件 + 6 个上传元数据；不在本审核分支变更范围内）

## 四、本轮 S4 待审代码范围

`source_snapshot/` 包含当前待审 S4 相关源码和测试的**只读快照**，用于 ChatGPT 对照审核；它是审查辅助材料，不替代真实工作区或后续正式提交：

- 模型知识引用：`manager.py`、`professional.py`、manager/specialist schemas、`knowledge_citations` 相关模块与测试；
- 文件上传/抽取：`knowledge_extraction.py`、`knowledge.py`、`knowledge` 路由、知识 schema/API 测试；
- 依赖声明：`pyproject.toml`；
- 数据模型只读参考：`backend/src/ai_company/db/models.py`。

对应源码差异、测试 JUnit、摘要、机器证据和 SHA256 均在各项目包内。

## 五、安全与边界声明

- 仓库保持私有；本次上传未改为公开。
- 本入口与包内文件不包含 Token、私钥、密码或密钥值；密钥仅记录存在性、路径和权限。
- 未执行数据库迁移、生产服务启停/部署、认证/HBA 变更、D5-5、付费资源采购或新增角色/Worker。
- 本审核分支不修改 `main`、R4 交付分支或历史提交。
