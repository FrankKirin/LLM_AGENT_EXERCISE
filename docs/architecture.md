# 架构地图（后端）

> 基于 M1 目录收敛 + M2 租户透传后的真实代码结构生成。
> 前端（apps/ui/app.py）不在本文档范围。

---

## 1. 总体分层

四层结构，依赖方向自上而下单向流动：

```
┌─────────────────────────────────────────────────────────┐
│  入口层    apps/api/                                     │  HTTP 路由，只做协议转换
├─────────────────────────────────────────────────────────┤
│  编排层    domain/                                       │  LangGraph 状态机
├─────────────────────────────────────────────────────────┤
│  能力层    capabilities/ + rag/                          │  记忆 · 检索 · 工具
├─────────────────────────────────────────────────────────┤
│  平台层    infra/                                        │  租户 · 安全 · 指标 · 评测
└─────────────────────────────────────────────────────────┘
```

核心原则：**入口收敛，能力可插拔**。RAG、工具、多 Agent 不是并列的 HTTP 入口，而是编排器背后由配置开关控制的能力。

---

## 2. 真实目录结构

### 入口层 `apps/api/`

| 文件 | 路由 | 状态 |
|---|---|---|
| `chat_router.py` | `POST /v1/chat`（SSE 统一入口）、`POST /chat/stream`（旧） | ✅ 核心 |
| `kb_router.py` | `POST /v1/kb/documents`（文档入库） | ✅ |
| `agentic_rag_router.py` | `POST /agentic-rag/chat` 等 | 兼容入口 |
| `rag_router.py` | `POST /rag/chat` | deprecated |
| `agent_router.py` | `POST /agent/chat` | deprecated |
| `graph_agent_router.py` | `POST /graph-agent/chat` | deprecated |
| `tool_router.py` | `POST /tool/chat` | deprecated |
| `multi_agent_router.py` | `POST /multi-agent/task` | deprecated |

### 编排层 `domain/`

| 文件 | 内容 |
|---|---|
| `agentic_rag.py` | Agentic RAG LangGraph 图（Query 重写 → 工具决策 → 检索 → 评估 → 重试环） |
| `react_graph.py` | LangGraph 版 ReAct Agent |
| `react_agent_new.py` | 手写 ReAct 循环 |
| `multi_agent.py` | Supervisor 多 Agent（任务拆解 → Worker → 汇总） |
| `human_loop.py` | Human-in-the-loop 审批子图 |
| `memory_agent.py` | 记忆提取子图（analyze → extract → deduplicate → save） |

### 能力层

**`capabilities/`**（业务能力）：

| 文件 | 内容 |
|---|---|
| `memory_manager.py` | 三级记忆管理器（短期/中期/长期，tenant 维度贯穿） |
| `rag_vector_store.py` | Chroma 适配器（deprecated shim，转发到 rag/） |
| `rag_chain.py` | 简单基线 RAG（评测对照组，deprecated） |
| `freight_tools.py` | 货代领域工具（HS 编码 / Incoterms / 提单校验 / 运价） |
| `tools.py` / `new_tools.py` / `error_tools.py` | 通用工具集 |
| `tool_executor.py` | 工具执行器 |
| `performance_optimizer.py` | 答案缓存等性能优化 |
| `retriever_manager.py` | 检索器管理 |

**`rag/`**（检索架构）：

| 文件 | 内容 |
|---|---|
| `retrieval/base.py` | `BaseRetriever` ABC（search 方法契约） |
| `retrieval/vector_retriever.py` | Semantic / Keyword / MMR / Hybrid 四检索器 |
| `retrieval/service.py` | `RetrievalService` 策略分发 |
| `schemas/retrieval.py` | `RetrievalResult` / `RetrievalResponse` 统一数据模型 |
| `rag_factory.py` | `build_retrieval_service()` / `build_retrieval_tools()` 装配入口 |
| `tools/retrieval_tools.py` | 四策略 → @tool 包装 |
| `indexes/bm25.py` | BM25 索引构建 |
| `vectorstore/chroma.py` | Chroma 实例（deprecated，实际用 capabilities 版） |

### 平台层 `infra/`

| 文件 | 内容 |
|---|---|
| `settings.py` | 配置管理（pydantic Settings + 惰性加载 + fail-fast 校验） |
| `llm_client.py` | LLM 出口（OpenAI SDK + 指数退避重试 + ChatOpenAI 单例） |
| `lc_baseline.py` | LangChain 基线 LLM |
| `tenant_context.py` | tenant_id/user_id/session_id 的 contextvars 定义处 |
| `middleware/tenant_middleware.py` | `X-Tenant-Api-Key` → 租户对象 → contextvars |
| `middleware/version_middleware.py` | 灰度版本路由 |
| `checkpointer.py` | 统一 checkpointer 工厂（Postgres 持久化 / 内存回退） |
| `saas_platform/` | 多租户 SaaS：租户 CRUD、API Key 鉴权、Token 配额、Agent 配置、动态工具市场、插件 |
| `security/security.py` | 输入校验（Prompt 注入检测）/ 输出脱敏（PII） |
| `security/api_manager.py` | API Key 管理器 |
| `rate_limiter.py` | 滑动窗口限流 + 熔断器 |
| `metrics/` | Prometheus 指标 + MetricsMiddleware |
| `eval/` | 离线评测引擎 / LLM-Judge / AB 实验 / 失败采集 |
| `structured_logger.py` | 结构化日志 + 请求上下文 |
| `response.py` | 统一响应包络 `{code, data, message}` + ErrorCode |
| `health_check.py` | /health /ready |
| `chat_memory.py` | 记忆适配层（转发到 memory_manager） |
| `alert_manager.py` / `version_manager.py` | 告警 / 版本管理 |

### 兼容层 `core/`（已移除）

M1 收敛后曾保留转发壳，让 `examples/`、`scripts/` 归档脚本通过 `core/*` 保持可导入。
归档脚本的导入已统一改写为 `infra.*` / `domain.*` / `capabilities.*`，`core/` 目录随之整体删除——
**收敛完成，项目不再有兼容层**。

---

## 3. 请求生命周期

以一次 `POST /v1/chat` 为例：

```
1. 中间件      TenantResolutionMiddleware：X-Tenant-Api-Key → verify_tenant → contextvars
              MetricsMiddleware：请求量 / 延迟埋点
2. 配额检查    check_token_quota → 本月已用 Token vs 月度配额（超限 402）
3. 记忆加载    build_memory_context(query, tenant_id)
              ├─ 长期记忆：Chroma 语义检索 + tenant filter 双条件
              └─ 中期记忆：medium_term[(tenant, session)] 摘要
4. 路由决策    关键词规则（含"多少/怎么/是什么"→ RAG 检索，否则直接回答）
5. 能力执行    检索（rag/ 四策略，tenant 过滤）→ LLM 流式生成
6. 流式输出    SSE：meta → token* → citation → usage → [DONE]（错误走 event: error）
7. 落库        TokenUsageLog（thread_id=session_id，供配额统计）
8. 短期记忆    add_to_short_term(session_id, message, tenant_id)
```

---

## 4. 关键数据模型

| 模型 | 位置 | 隔离维度 |
|---|---|---|
| `Tenant` | `infra/saas_platform/models/tenant.py` | tenant_id |
| `TenantAgentConfig` | 同上 | tenant_id |
| `TokenUsageLog` | 同上 | tenant_id |
| `Plugin` | 同上 | tenant_id |
| 短期记忆 | `capabilities/memory_manager.py` 内存字典 | (tenant_id, session_id) |
| 中期记忆 | 同上 | (tenant_id, session_id) |
| 长期记忆 | Chroma（metadata） | tenant_id（写入携带 + 检索过滤） |
| 向量文档 | Chroma（metadata） | tenant_id |

隔离规则：**租户维度的一切数据写入时携带 tenant_id，检索时强制过滤**——由 `tests/test_retrieval_isolation.py`、`tests/test_tenant_isolation.py` 验证。

---

## 5. LangGraph 编排

- 状态用 `TypedDict` 定义，消息列表用 `Annotated[list, operator.add]` reducer 自动合并
- 条件边实现循环控制（Agentic RAG 的"评估不满意 → Query 重写重试"环，上限 3 次）
- Human-in-the-loop 用独立子图 + 审批状态机（pending / approved / rejected）
- 图构建单例化 + 统一 checkpointer（`infra/checkpointer.py`：Postgres 持久化或内存回退）
- 会话定位：`config = {"configurable": {"thread_id": ...}}`

---

## 6. 部署形态

单进程 FastAPI + SQLite/Postgres + Chroma（本地文件），**明确不上微服务 / K8s**：

- 单体足够支撑面试项目与演示场景，过早拆分是负债
- `DATABASE_URL` 切换 SQLite → Postgres（checkpointer 同步切换）
- 评测与限流为进程内实现；多实例部署时限流 / 缓存需外置 Redis（已预留接口）

---

## 7. 相关决策

- [ADR-001 从多 router 收敛到单入口编排器](decisions/ADR-001-orchestrator-convergence.md)
- [ADR-002 三级记忆体系设计](decisions/ADR-002-three-level-memory.md)
- [ADR-003 Agentic RAG 策略工具化](decisions/ADR-003-agentic-rag-tool-ization.md)
- [ADR-004 请求中间件（中间件 + contextvars）](decisions/ADR-004-request-middleware.md)
- [ADR-005 RAG 参数](decisions/ADR-005-rag-param.md)
- [ADR-006 领域工具（数据/计算型回答走工具）](decisions/ADR-006-domain-tools.md)
