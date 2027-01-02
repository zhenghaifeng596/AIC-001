# V3.1 技术中心升级 · 第 1 步：基础执行能力报告

- 项目：AIC-001
- 日期：2026-12-23（Asia/Shanghai）
- 状态：**第 1 步已实现并通过本地测试；用户已于 2026-12-23 验收通过，按顺序进入第 2 步。本报告保留第 1 步交付证据。**
- 架构审查：审查方已原则通过 V3.0/V3.1 架构；三组补充安全 Mock 测试 12/12 通过。
- 本步边界：只做技术中心基础执行能力；不创建数据库模型/迁移、不写 FastAPI 任务接口、不实现工具权限网关/审批后台、不调用真实 API，不购买服务。

## 一、本步实际交付

新增独立包 `backend/src/ai_company/tooling/`，未修改阶段 0–5 已验收模块：

| 模块 | 实际能力 | 安全约束 |
|---|---|---|
| `workspace.py` | 工作区相对路径读/写文本；父目录创建 | 执行 `Path.resolve` 实际解析；拒绝绝对路径、`../`、符号链接逃逸、向根目录写入、写入符号链接；读大小有上限 |
| `commands.py` | 结构化 argv 命令白名单（`pytest`、只读 Git、分支/提交）；真实子进程执行 | 拒绝 shell 字符串/组合；无 `shell=True`；真实路径校验 cwd 在工作区内；受限参数种类（路径/分支/提交消息）；只有白名单前缀可用；不复用父进程含密钥环境；超时杀进程组；记录允许/拒绝审计 |
| `gitops.py` | Git init/status/diff/当前分支/新分支/暂存/提交 | 不提供 push/merge/远端操作；拒绝暂存 `.env`（`.env.example` 例外）、`.git` 内部路径；通过受控 runner 执行 |
| `toolkit.py` | 技术中心第一步统一入口：读取/写入工作区、运行真实 pytest、Git 操作 | 项目 venv Python 入口不解析符号链接，确保使用项目环境；不暴露任意命令字符串接口 |
| `backend/tests/test_tooling.py` | 6 项真实测试 | 临时目录、真实本地 pytest 子进程、真实临时 Git 仓库 |

### 安全与环境细节

- 子进程环境由固定安全变量构成（`PATH/LANG/LC_ALL/PYTHONDONTWRITEBYTECODE/...`），**不继承**父进程的 `DEEPSEEK_API_KEY` / `JWT_SECRET`；每条审计记录只写环境变量名称，不写真实密钥。
- `shell=False`，stdin 关闭；超时由 `start_new_session=True` + 进程组终止处理；stdout/stderr 有长度上限。
- Git 使用临时 `HOME`，禁用系统/全局配置并设置 `core.hooksPath=/dev/null`，防止提交时执行仓库 hook。
- 命令白名单是**代码能力边界**，不是靠字符串匹配拦截：参数被解析为结构化 argv，路径/分支/消息分别验证；未知命令/选项拒绝。
- **本步不是完整安全沙箱：** 未实现 OS 级网络隔离、容器隔离、完整身份鉴权、数据库持久审计、可配置工具授权。`run_tests` 会执行被测 Python 代码，因此不能把它当作对不可信代码完全隔离的沙箱；完整工具权限网关按已批准顺序的第 4 步实现，本步不向外部任意用户/模型开放执行器。

## 二、实际执行命令与测试类型

| 测试类型 | 实际执行 | 结果 |
|---|---|---|
| 静态代码检查 | `.venv/bin/ruff format ...`、`.venv/bin/ruff check backend/src/ai_company/tooling backend/tests/test_tooling.py` | 通过；`scripts/check.sh` 报 86 files already formatted、lint 无错误 |
| 单元/本地集成 | `.venv/bin/pytest -q backend/tests/test_tooling.py -vv` | **6 passed in 1.28s**（真实临时目录/子进程/Git，无数据库） |
| 回归 | `scripts/check.sh` | **47 passed, 31 skipped, 30 subtests passed**；前端 oxlint 0、tsc 通过、2 项 Vitest、Vite build 通过 |
| Mock 补充安全测试 | `.venv/bin/python scripts/v3_security_mock_checks.py` | **12 passed / 0 failed**（A 3、B 3、C 6） |
| 真实 API | 未执行 | 本轮不调用任何真实模型/媒体 API |
| 数据库集成 | 本轮未重跑（无 DB/表结构修改）；沿用上轮 72 passed、30 subtests 基线 | 不把旧结果当本轮重跑 |
| 云端部署/生产验收 | 未执行 | 无云服务器、无部署授权 |

### 6 项真实测试覆盖

1. 安全工作区拒绝路径穿越、工作区外符号链接和绝对路径；工作区内读写正常。
2. 命令白名单拒绝 shell 字符串、`python -c`、任意脚本、命令组合、`curl`、`git push`、工作区外 cwd。
3. 真实 pytest 子进程运行并断言父进程伪造的 `DEEPSEEK_API_KEY`、`JWT_SECRET` 不在子进程环境；审计记录成功调用。
4. 测试超时（慢测试 5 秒、1 秒超时）被强制终止并标记 `timed_out`，审计记录。
5. 真实临时 Git：init → 分支 → 暂存 → 提交；状态/当前分支正确；提交时仓库 hook 未执行。
6. Git 拒绝暂存 `.env`，拒绝 `../escape` 分支。

## 三、测试发现并修复的问题

- 第一轮真实 pytest 子进程失败：代码把 `.venv/bin/python` 做了 `Path.resolve()`，实际执行了 Homebrew 基础解释器，`No module named pytest`。已修正为保留 venv 入口路径；随后真实 pytest 2 项断言通过。
- 第一轮静态检查有导入规范/未使用导入问题，已修复并重跑。
- 这些是本地真实测试暴露的实际问题，不是 Mock 结果。

## 四、尚未完成（按批准顺序保持未开始）

1. 第 2 步：真实媒体/技术数据库模型和迁移（当前只有设计文档，未新增任何表）。
2. 第 3 步：FastAPI 后端和任务管理接口。
3. 第 4 步：完整工具权限网关（身份、角色/授权、持久审计、网络隔离/沙箱、批准令牌）。
4. 第 5 步：人工审批后台。
5. 第 6 步：n8n 自动化中心。
6. 第 7–9 步：图片/视频/语音适配器、FFmpeg 后期、媒体资产存储。
7. 第 10 步：系统集成测试。
8. V3.1 阶段 A–F 尚未整体通过；本步只完成基础文件/命令/Git/测试执行能力。
9. 阶段 5 的正式验收确认仍未收到；阶段 5 成果保留，不影响本步。

## 五、证据与下一步

- 代码：`backend/src/ai_company/tooling/`（5 个模块）、`backend/tests/test_tooling.py`。
- Mock 补充：`scripts/v3_security_mock_checks.py`、`logs/v3_architecture/mock_security_test_results.json`、[V3 Mock 测试报告](V3_MOCK_TEST_REPORT.md)。
- 本步证据：`logs/v3_architecture/tech_center_step1_evidence.json`。
- **用户已确认第 1 步验收通过**，后续按顺序进入第 2 步真实数据库模型和迁移（见 [第 2 步报告](V3_TECH_CENTER_STEP2_REPORT.md)）。不需再次确认架构方向；不调用真实 API、不采购、不正式部署。
