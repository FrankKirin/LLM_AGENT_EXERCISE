# M2 改动清单：SaaS 化核心（租户透传 + 数据隔离 + 接口收敛）

> 目标：让 tenant_id 从 API Key 解析后全程透传，落到记忆 key、向量检索过滤、配额检查和统一 `/v1/chat` 入口——多租户从"数据模型里有 Tenant 表"变成"检索结果真的隔离"。
> 执行顺序即优先级：**P0 透传地基（阻塞全部）→ P1 数据隔离（简历核心证据）→ P2 接口收敛（消费前两层）**。
> 每步完成后跑 `pytest`（基线：29 passed, 1 skipped），红了就地修复再继续。

---

## P0：租户上下文透传（阻塞全部，改动最小）

### #1 `infra/tenant_context.py`（新增）

**分类**：基础设施

**实际改动内容**：

```python
"""租户上下文：中间件解析一次，contextvars 全程透传。"""
from contextvars import ContextVar

tenant_id_var: ContextVar = ContextVar("tenant_id", default=None)
user_id_var: ContextVar = ContextVar("user_id", default=None)
session_id_var: ContextVar = ContextVar("session_id", default=None)

def set_request_context(tenant_id, user_id=None, session_id=None): ...
def get_tenant_id() -> str | None: ...
```

**带来的影响**：tenant_id/user_id/session_id 的**唯一定义处**——P1/P2 全部隔离改动都从这里取值；contextvars 让异步链路天然隔离，不需要手动传参穿 5 层函数。

### #2 `infra/middleware/tenant_middleware.py`（新增）+ 挂 `create_app()`

**分类**：基础设施

**实际改动内容**：FastAPI 中间件从 `X-Tenant-Api-Key` Header 解析租户（复用 `infra/saas_platform/auth.py` 的 `verify_tenant`），写入 contextvars，请求结束清理；`main.py` 的 `create_app()` 加一行 `add_middleware`，先于所有路由。

**带来的影响**：一次解析全程透传——此前每个 router 各自拼租户信息，7 个入口 7 份拼装逻辑；中间件挂载后新旧 router 统一受益。

**排序理由**：没有它，P1/P2 全部拿不到 tenant_id——整个 M2 的地基，且改动最小（两个新文件 + 一行 add_middleware）。

---

## P1：数据隔离层（简历叙事的核心证据）

### #3 `capabilities/memory_manager.py`：记忆 key 带租户维度

**分类**：数据隔离

**实际改动内容**：
- `MemoryManager.__init__` 去掉构造时绑定的 `user_id="default_user"`，改为方法参数透传
- 短期记忆 key：`session_id` → `(tenant_id, session_id)`（`get_short_term(session_id, tenant_id)`）
- 长期记忆写入（`extract_long_term_memories` / `add_long_term_memories`）：metadata 从 `{"user_id": ...}` 改为携带 `tenant_id`
- 检索过滤（`retrieve_relevant_memories`）：filter 从 `{"type": "long_term_memory"}` 扩为 `{"type": ..., "tenant_id": ...}` 双条件
- 中期记忆 dict key 同步带 tenant

**带来的影响**：**修掉真实隐患**——现状 `MemoryManager(user_id="default_user")` 构造时绑定，所有会话共享一个 user 维度，租户 A 的长期记忆租户 B 检索得到；改后写入+过滤双保险。

**波及**：方法签名加 tenant 参数，`domain/react_agent_new.py`、`apps/api/agentic_rag_router.py` 等调用方逐一改传参，pytest 兜底。

### #4 `rag/` 四检索器透传 tenant 过滤

**分类**：数据隔离

**实际改动内容**：
- `rag/retrieval/base.py` 的 `search(query, top_k, **kwargs)` 已留 kwargs 口——`SemanticRetriever`/`MMRRetriever`/`KeywordRetriever`/`HybridRetriever` 把 `tenant_id` 透传给 `similarity_search(metadata_filter=...)` / BM25 检索后过滤
- `rag/rag_factory.py` 构建时接受 tenant 维度（或检索时传 filter）
- `RetrievalResult.metadata` 已带 document metadata，citation 事件直接复用

**带来的影响**：**一处改动覆盖四策略**——Agentic RAG 的工具（semantic/keyword/hybrid/mmr）自动继承过滤；"租户 A 检索不到租户 B 运价表"的直接实现。

### #5 `POST /v1/kb/documents`（新增 router）：文档入库 API

**分类**：数据隔离 + 接口

**实际改动内容**：上传文档 → 复用 `capabilities/rag_vector_store.py` 的 `load_pdf/load_txt` + `add_documents_to_vector` → 写入时 metadata 强制携带 tenant_id。

**带来的影响**：检索过滤生效的**数据前提**——没有它，向量库里根本没有带 tenant_id 的文档，过滤无从谈起；让知识库从"手工脚本入库"变成"可运营"。

### #6 `tests/test_tenant_isolation.py` 扩展：检索级隔离用例

**分类**：验证

**实际改动内容**：新增用例——租户 A 写入文档/长期记忆 → 租户 B 检索 → 断言结果为空；同租户检索 → 断言命中。用内存 Chroma 实例，离线可验。

**带来的影响**："经测试验证"从数据层（Tenant 行互不串读）升级到**检索层**——面试可现场跑给面试官看。

**排序理由**：#3/#4 是隔离的物理实现，#5 是数据前提，#6 是证据闭环——四者构成完整证据链，缺一即叙事不成立。

---

## P2：接口收敛层（消费 P0+P1）

### #7 `apps/api/chat_router.py` 新增 `POST /v1/chat` 统一入口

**分类**：接口收敛

**实际改动内容**：`ChatRequest(tenant_api_key, user_id, session_id, query)`，编排流程：租户解析（中间件）→ 配额检查 → 记忆加载（带 tenant）→ 路由决策（直接回答/RAG/工具）→ SSE 流式。事件协议：现有 `data: {token}` + `event: usage` + `event: error` 保留，**新增 `event: meta`（首帧 session_id/model）和 `event: citation`（检索结果 doc_id/source/score）**。旧 7 个 router 保留为兼容入口（README 标注 deprecated 路径）。

**带来的影响**：7 个并列 router 收敛为单一入口——前端/评测一套协议；`citation` 事件让"引用可回链原文"从口号变成协议字段；旧 router 兼容不破坏现有调用。

### #8 配额接入 `/v1/chat` 入口

**分类**：接口收敛

**实际改动内容**：入口在记忆加载前调 `check_token_quota(tenant_id, db)`（复用 `infra/saas_platform/auth.py` 现有实现），超限返回 `fail(ErrorCode.QUOTA_EXCEEDED, ...)`。

**带来的影响**：M0 建的 `ErrorCode.QUOTA_EXCEEDED` **首次启用**；月度 Token 超限拒绝服务，402 语义化区别于 429 限流。

**排序理由**：统一入口是前面所有能力的消费者——tenant 没透传、隔离没生效就做入口，等于把旧问题原样搬进新入口。

---

## 执行顺序与验证

**#1 → #2 → #3 → #4 → #5 → #6（P1 证据链闭环）→ #7 → #8**

- 每步 pytest 兜底（基线 29 passed / 1 skipped）
- #3 签名改动波及 `domain/react_agent_new.py`、`apps/api/agentic_rag_router.py` 等调用方，逐一改传参
- 风险点：Chroma where 多键过滤语法需实测确认；`MemoryManager` 去 `default_user` 后无 tenant 的旧调用路径需显式报错而非静默共享

## M2 验收

- [ ] 租户 A 检索不到租户 B 的文档/长期记忆（检索级隔离用例通过）
- [ ] `POST /v1/chat` 单一入口可用，SSE 协议含 meta/token/citation/usage/done/error
- [ ] 月度 Token 配额超限返回 402 语义化错误
- [ ] 文档入库 API 可用，写入 metadata 携带 tenant_id
- [ ] pytest 全绿（基线 29 passed / 1 skipped 不破）
- [ ] ruff check 净
