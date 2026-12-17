# 练习代码整合路线图

**方向**：SaaS 化的企业知识库智能助手
**目标**：面试作品集 / 简历项目

核心思路：不是把所有 demo 拼成一个大杂烩，而是收敛为 **一个产品 + 一套能力层 + 一个 examples 归档**。面试时最有价值的叙事是“如何把散落的实验收敛成可运营的系统”，而不是“写了多少个 Agent”。

---

## 一、现状判断：功能不缺，缺的是统一骨架

同一个能力存在多套实现，直接拼接只会把问题放大：

| 能力 | 现有实现 | 问题 |
|---|---|---|
| RAG | `core/rag_chain.py`、`core/rag_vector_store.py`、`core/agentic_rag.py`、`rag/`、`demo/rag/` | 五套入口，检索器接口不统一 |
| 记忆 | `core/chat_memory.py`、`core/memory_manager.py`、`core/memory_agent.py` | 两套 session 存储，key 规则不一致 |
| 指标 | `core/metrics.py` 与 `core/metrics/` 包 | 同名冲突，`import core.metrics` 行为有歧义 |
| Agent | `react_graph.py`、`react_agent_new.py`、`multi_agent.py`、`saas_platform/agent_graph/` | 每个请求都 `build_*_graph()`，无单例、无统一 checkpointer |
| API | 7 个 router | 返回格式不一致，`tool_router` 直接返回字符串，其余返回 `{code, data}` |

其中 `rag/` 是一套设计最好（`BaseRetriever` + `RetrievalService` 策略模式）但无人引用、且跑不起来的实现；真正在用的是 `core/rag_vector_store.py` 那套粗糙但可用的实现。

**决定**：以 `rag/` 为长期架构，修好它，把 `core/rag_vector_store.py` 降级为它的 Chroma 适配器。工作量不大（3 个语法错误 + 重写工厂），但架构叙事更清晰。

### 1.1 必须先修的地基问题

这些不是风格问题，而是直接跑不起来：

| 位置 | 问题 | 影响 |
|---|---|---|
| `core/metrics.py:44` | 少逗号，SyntaxError | **遮蔽了 `core/metrics/` 包**，`import core.metrics` 直接报错 |
| `rag/rag_factory.py:23` | 少逗号 + `keyword_retriever` 未定义 | 整套 `rag/` 不可用 |
| `rag/indexes/bm25.py:8` | 函数定义缺冒号 | 同上 |
| `core/config.py` | import 时强制要求 `LLM_API_KEY`、`EMBEDDING_API_KEY` | 无 `.env` 时 `main.py`、pytest、CI 全部无法启动 |
| `main.py` | `chat_router` 被 import 两次、注册两次 | 路由重复 |
| `api/chat_router.py` | `[DONE]` 写在 `for` token 循环里 | 每个 token 后都发一次结束标志 |
| `api/rag_router.py` | `add_HumanMessage` 写入的是 `answer` | 应为 `req.query` |
| 图构建 | 在请求处理函数里 `build_*_graph()` | 无法复用连接、无法持久化会话、并发浪费 |

---

## 二、目标形态：一个应用，三类接口

不再保留 7 个并列的业务 router，收敛为：

```
POST /v1/chat                  # 唯一对话入口，SSE
GET  /v1/sessions/{id}         # 会话与历史
POST /v1/kb/documents          # 知识库写入
POST /v1/evals/run             # 离线评测
/admin/*                       # 租户、配置、配额
GET  /health  /metrics
```

编排器只有一个，RAG、工具、多 Agent 都是它背后的可插拔能力：

```
ChatOrchestrator
  ├─ resolve tenant/user/session    # 上下文，一次解析，全程透传
  ├─ load memory                    # 短期 + 摘要 + 长期
  ├─ decide route                   # 直接回答 / RAG / 工具 / 多 Agent
  ├─ execute capability             # 每个能力背后是统一接口
  └─ stream events                  # meta/token/citation/usage/done/error
```

能力由配置开关控制（如 `ENABLE_TOOLS`、`ENABLE_MULTI_AGENT`），而不是并列成多个 HTTP 入口。

### 2.1 目录演进（渐进迁移，不推倒重来）

```
apps/api/            # 只做 HTTP：路由、SSE、鉴权、统一响应
domain/assistant/    # ChatOrchestrator、路由决策、图定义（单例）
capabilities/rag/    # 接管现有 rag/，BaseRetriever + RetrievalService
capabilities/memory/ # 接管 memory_manager
capabilities/tools/  # Function Calling + MCP + 租户插件
capabilities/agents/ # supervisor / worker
platform/            # config、llm_client、logging、metrics、security、storage
examples/            # 原 demo/、scripts/ 冻结归档，只读不删
tests/               # 单测 + 契约测试 + eval 集
```

`demo/`、`scripts/`、`interview/` 保持原样，作为学习过程归档，新代码不再往里面长。

### 2.2 复用取舍

- **保留**：`core/config`、`core/llm_client`、`core/logger`、`core/structured_logger`、`core/metrics/` 包（合并文件里的独有指标）、`core/security`、`core/rate_limiter`、`core/saas_platform`（tenant/db/auth/plugins/tool_market）、`core/memory_manager`、`core/agentic_rag`（作为一种检索策略）、`core/multi_agent`。
- **降级/吸收**：`core/rag_chain.py`（保留为简单基线，用于评测对照）、`core/memory_agent.py` 与 `core/memory_manager.py` 合成一套、`core/react_agent_new.py` 与 `react_graph.py` 合成一套、`core/chat_memory.py`、`core/rag_vector_store.py`（降为 Chroma 适配器）。
- **删除**：`core/metrics.py`（损坏的重复实现）。

---

## 三、必须先统一的契约

这三件事不统一，后面接什么都会拧巴：

1. **统一请求上下文**：`tenant_id / user_id / session_id` 一路透传，用 FastAPI 依赖注入或 `contextvars`，不要每个 router 自己拼。
2. **统一 LLM 与检索接口**：LLM 只留 `core/llm_client.py` 一个出口；检索定义 `Retriever` 协议（semantic / bm25 / hybrid / mmr），现有实现适配进来。记忆、RAG、Agent 都依赖抽象，测试可注入 fake。
3. **统一流式协议**：SSE 事件定为 `meta / token / citation / usage / error / done`，前端与评测都按此消费。

另外：

- 把 `build_*_graph()` 改成模块级单例 + `lru_cache`，checkpointer 统一（Postgres 依赖已具备）。
- 统一响应包装：`{code, data, message}`，错误码集中定义。
- 图谱数据模型：`tenant / user / session / message / document / chunk / usage_log`，现有 `saas_platform/models` 已覆盖大半。

---

## 四、里程碑：每一步都保持可运行

原则：**先做一条能演示的端到端链路，再横向加能力。**

### M0：先让项目“能启动、能测试”（1–2 天）

按顺序做，每步可验证：

1. 修 3 个语法错误：`core/metrics.py`、`rag/rag_factory.py`、`rag/indexes/bm25.py`。
2. 解决 `core/metrics` 冲突：删掉 `core/metrics.py`，把独有指标并入 `core/metrics/` 包，统一 import 路径。
3. 配置改惰性加载：`Settings` 不在 import 时校验，改为 `create_app()` 的 lifespan 中调用 `get_settings()` 做 fail-fast；测试用 `conftest.py` 注入假配置。这一条决定能否上 CI。
4. `main.py` 改成 `create_app()`：只注册一次路由，加 `/health`、`/metrics`、CORS、统一异常处理。
5. 修 SSE：`[DONE]` 移到流结束；错误用 `event: error`，不再发裸字符串。
6. 修 `api/rag_router.py`：HumanMessage 改用 `req.query`。
7. 建立基线：`pytest` 全绿（网络相关测试打 `@pytest.mark.integration` 并默认跳过），`ruff check` 干净。
8. 给旧模块加 deprecation shim：例如 `core/rag_chain.py` 转发到 `capabilities.rag`，避免 demo 全部失效。

**验收**：没有 `.env` 也能跑单测；有 `.env` 一条命令起服务；`/health` 与 `/metrics` 正常。

### M1：一条能演示的端到端链路（作品集核心）

只做 `/v1/chat`，但做完整：

- **统一 Schema**：`ChatRequest`、`ChatEvent`（`meta / token / citation / usage / done / error`）。
- **统一上下文**：`tenant_id / user_id / session_id` 用依赖注入 + `contextvars`，RAG、记忆、工具全部从这里取。
- **RAG**：修好 `rag/` 后接入；检索结果带 `doc_id / source / score`，SSE 输出 `citation` 事件。
- **记忆**：`memory_manager` 三级保留，key 统一为 `(tenant, user, session)`；长期记忆写向量库时带 `tenant_id` metadata，检索时强制过滤。
- **会话持久化**：图用单例 + checkpointer（`langgraph-checkpoint-postgres` 已具备），不在请求里建图。
- **多租户隔离测试**：租户 A 的检索结果不能出现租户 B 的文档，复用并扩展 `tests/test_tenant_isolation.py`。

**验收（写进 README 的数字）**：

- 30 篇文档、20 条 QA，`recall@5 ≥ 0.8`；
- SSE 首 token P95 < 1.5s，完整回答 P95 < 8s；
- 租户隔离测试通过，5 路并发会话不串；
- 无引用不回答（返回“暂无相关信息”），引用可回链原文。

### M2：能力层接入

Function Calling → MCP → Supervisor 多 Agent，全部挂在编排器后面，用开关控制。复杂任务才路由到多 Agent，简单问答不付这个成本。

### M3：平台化

租户鉴权、Token 配额、限流（`rate_limiter` 已有）、Prometheus 指标、离线评测接 CI。**这一层是面试区分度最高的部分**，多数人只写到 M1。

### M4：产品化

Streamlit 最小 UI（对话 + 引用 + 会话列表）、Docker Compose、CI（`ruff + pytest + eval smoke`）。

---

## 五、面试作品集怎么包装

代码之外准备四样东西，比多写两个 Agent 有用：

1. **一张架构图**：入口 → 编排器 → 能力层 → 平台层，标注哪些自研、哪些是 LangGraph / Chroma。
2. **一份演进说明（ADR）**：为什么从“多 router + 多套 RAG”收敛到“单入口 + 能力层”；为什么选 Agentic RAG；记忆为什么分三级。展示工程判断力。
3. **一组真实指标**：延迟、Token 成本、recall@5、评测通过率、限流/配额效果。数据量小没关系，真实即可。
4. **一个 2 分钟演示**：上传文档 → 提问 → 流式回答与引用 → 切租户验证隔离 → 看 `/metrics`。

`demo/` 和 `scripts/` 不删，移到 `examples/`，并在 README 说明“学习过程归档，产品代码在 `apps/` 与 `capabilities/`”。面试官看到“有实验记录 + 有收敛结果”是加分项。

### 可讲清楚的三个亮点

- 多租户 RAG 隔离（检索与长期记忆都带 `tenant_id` 过滤）。
- 可观测性与评测闭环（指标 + 离线评测 + CI）。
- Agentic RAG 的成本与质量权衡（何时路由到多 Agent、何时直接回答）。

---

## 六、几条明确的“不要做”

- 不要重写 RAG，先修好 `rag/` 复用。
- 不要把所有 demo 都接进主链路，每个能力只保留最成熟的一份。
- 不要先做前端，SSE 协议稳定之前 UI 是负债。
- 不要拆微服务、不要上 K8s，单 FastAPI + Postgres + Chroma 足够。
- 不要为了“看起来完整”保留两套 memory、两套 metrics、两套 RAG——**收敛本身就是作品集亮点**。
- 不要一开始就做过度抽象，接口以“当前有一个真实调用方”为准。
