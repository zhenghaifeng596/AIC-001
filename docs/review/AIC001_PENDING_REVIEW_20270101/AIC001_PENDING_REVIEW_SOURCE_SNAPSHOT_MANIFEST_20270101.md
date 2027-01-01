# AIC-001｜待审 S4 源码只读快照清单（2027-01-01）

- 目录：`docs/review/AIC001_PENDING_REVIEW_20270101/source_snapshot/`
- 用途：供 ChatGPT 对照审核本轮 S4 模型引用校验与文件上传/抽取增量；快照只读展示，不替代实际工作区或正式提交。
- 文件：17 个；SHA256 如下。

| 相对路径 | 字节 | SHA256 |
|---|---:|---|
| `backend/src/ai_company/api/routes/knowledge.py` | 4214 | `dbdb6ae0b7ca832410903c848b4630246aa457b206e19bc0cf507ef8b17b1218` |
| `backend/src/ai_company/db/models.py` | 73641 | `bbb43c94ee18c293ef0d690d370cdb31c6560acbc005da0314980ecbeb4986e5` |
| `backend/src/ai_company/schemas/knowledge.py` | 4857 | `15d91cdebba5085ad5dc76a60633ece29c3b637d21a85e21f5cf98f44b49b294` |
| `backend/src/ai_company/schemas/knowledge_citations.py` | 574 | `20c221135151ddd2cfe9910725ecb64ef127e02560efa3b596552e5109fb7c0a` |
| `backend/src/ai_company/schemas/manager.py` | 3795 | `11f20b03852bb3ea389dab6d3d6f8f22945b24a6501df49ba5b46e3ed0716030` |
| `backend/src/ai_company/schemas/specialists.py` | 14596 | `a446e5775f56684477a900788ef4af7bfbdf74014fcbda6c99ad7780b8652c64` |
| `backend/src/ai_company/services/knowledge.py` | 20557 | `a00c49b29feade1b171bc9dc2607aca53bc4625571cf9f7bc2dcbb56284c9265` |
| `backend/src/ai_company/services/knowledge_extraction.py` | 10515 | `1a49e0a638785a620f8017d7ac9d87c1b7488db3f3b3b5840966747f496d78db` |
| `backend/src/ai_company/services/knowledge_model_citations.py` | 3468 | `31f40d524d82442ea334b69ea8ee0ec549226b63c633f9b58c4577102091001c` |
| `backend/src/ai_company/services/knowledge_task_context.py` | 5225 | `a12016558081af79d58946d7bb01b74f44c203956c64eee593030994161c7147` |
| `backend/src/ai_company/services/manager.py` | 37841 | `d4aa9dd916f2ef0e43bf7e8623cc22a47c175d818232d6d871d9d423c7bcedc1` |
| `backend/src/ai_company/services/professional.py` | 43914 | `b7d1d92471dfb8be6d3d25b0838c83c3d971c678b6b55dfb593725c0d0118459` |
| `backend/tests/test_knowledge_agent_api.py` | 35224 | `8b3becbb7a68d7f77ae001def8ac984f92927876457b402776367f58437ce351` |
| `backend/tests/test_knowledge_api.py` | 29135 | `05a6eaa9f72467d9852a5706dd790425572cc77db5648aed5f5ee4e96e0bc054` |
| `backend/tests/test_knowledge_extraction.py` | 5453 | `7cad11dae25709922a50c73743ed268a8040cc9900650773876e2c2bdbf1f091` |
| `backend/tests/test_knowledge_model_citations.py` | 3160 | `b6b07a56b41602d2345ab6d238cf967ef152f276c1b4ddc5599a95c31afa1ad3` |
| `pyproject.toml` | 1283 | `cde780e60191808326e61bebbb6ad6635be6a3dac9a7e3bd436f51d59654f3f3` |

说明：快照包含当前版本源码与测试；历史变更前后对比请查看各增量包内源码差异补丁。
