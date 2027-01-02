# AIC-001 T0 源码快照说明

- 日期：2027-01-02（Asia/Shanghai）
- 用途：固定 T0 只读评估所检查的关键源码/测试/部署文件版本，便于复核报告结论；**不是已批准的产品源码基线，不是实施或验收记录。**
- 来源：本地工作区当前未提交工作树。T0 未修改代码或测试；S5 暂停快照记录该工作树为 32 个已跟踪修改、343 个未跟踪条目、0 个暂存（T0 本轮仅新增未跟踪文档/快照）。因此这些文件版本**不包含在当前远程基线分支中**；原始路径、原始 SHA256 与快照 SHA256 见证据索引 JSON。
- 约束：T1 实施前应另行建立获批准的不可变源码基线/提交；不得将本快照当作已提交基线或发布包。

## 快照内容（20 个文件，保留原项目相对路径）

- `backend/src/ai_company/services/`：`organization.py`、`specialist_catalog.py`、`manager.py`、`professional.py`、`tool_gateway.py`
- `backend/src/ai_company/api/routes/tools.py`
- `backend/src/ai_company/tooling/`：`toolkit.py`、`commands.py`、`gitops.py`、`workspace.py`
- `backend/src/ai_company/schemas/tools.py`
- `backend/src/ai_company/config.py`
- `backend/src/ai_company/db/models.py`
- `backend/tests/`：`test_tool_gateway_api.py`、`test_tooling.py`、`test_specialists_api.py`、`test_manager_api.py`
- `frontend/package.json`
- `deploy/minimal/README.md`、`deploy/minimal/compose.yaml`

## 脱敏副本

`deploy/minimal/README.md` 原文含一行本机项目根路径。快照仅将该行 `cd <本机项目绝对路径>` 替换为 `cd <PROJECT_ROOT>`，其余内容逐字节保留；原文 SHA256 为 `b319e34826ecdd53fd82cd7653cda61a3bb3e6d98deeb1259bc2434cf830946d`，脱敏快照 SHA256 为 `362c7043f26c60014775b11fe6ac01c6f8d933f3d47be7a3548abd7ab7f32618`。其余 19 个文件为原文逐字节副本。

## 公开仓库边界

本快照不含 `.env`、密钥、令牌或真实凭证。测试中的 `test@example.invalid` 等为合成测试数据；配置中的 DeepSeek API 基础地址为公开服务端点。快照未执行，也不因包含代码而构成任何执行授权。
