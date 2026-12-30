# M1 改动清单：目录收敛与语义合并

> 目标：把"散落的实验"收敛为"一个产品 + 一套能力层"，每步保持可运行、可验证。
> 执行顺序即优先级：**P0 语义合并（改内容）→ P1 目录收敛（动位置）→ P2 兼容与清理**。
> 每步完成后跑 `pytest`（基线：16 passed, 1 skipped），红了就地修复再继续。

---

## P0：语义合并（阻塞 M2，必须先做）

### P0-1 记忆三套合一

**现状**：`chat_memory.py` 与 `memory_manager.py` 各有一套短期记忆 store（同一 session 两份历史）；`memory_agent.py` 直达 `memory_manager.long_term` 私有属性写入，且写入文档缺 `type` 键 → 检索过滤永远命中不了（真实 bug）。

**改动文件**：

| 文件 | 改动 |
|---|---|
| `core/chat_memory.py` | 降为兼容适配层：`ChatMemoryManager` 包装 `core.memory_manager` 单例，`get_history/add_HumanMessage/add_AIMessage` 转发到 `MemoryManager` 短期记忆。旧导入路径零改动继续工作 |
| `core/memory_manager.py` | 新增公开方法 `add_long_term_memories(documents) -> int`（长期记忆唯一写入入口）；`extract_long_term_memories` 内部改调它，行为不变；现有签名零改动 |
| `core/memory_agent.py` | `save_memories_node` 改走 `add_long_term_memories` 公开入口；metadata 键 `"importtance"` 拼写错误修正为 `"importance"`，补 `"type": "long_term_memory"`（修复检索命不中的 bug） |
| `tests/test_chat_memory_shim.py`（新增） | 两个用例验证适配层与真实管理器共享同一 store（双向写入互读） |

**不动**：`api/rag_router.py`、`core/react_agent_new.py` 零改动（导入名不变）；`MemoryManager` 现有方法零改动；memory_agent 的分析/提取 LLM 节点保留（合并的是存储，不是编排）。

**收益**：单一事实源；M2 tenant_id 只需改 `MemoryManager` 一处；修复长期记忆检索 bug；私有属性不再被外部直达；零破坏迁移。

**验证**：新增 2 例 + 全量 pytest 不破基线。

### P0-2 rag/ 接管检索

**现状**：`rag/`（`BaseRetriever` + `RetrievalService` 策略分发 + `RetrievalResponse` 统一格式）设计最好但无人引用；`agentic_rag.py` 的工具仍从 `core/rag_vector_store.py` 现造。

**改动文件**：

| 文件 | 改动 |
|---|---|
| `core/agentic_rag.py` | 检索工具源换为 `rag_factory.build_retrieval_tools(build_retrieval_service())`；`RetrievalResponse`（pydantic 对象）消费处逐字段对齐旧 dict 消费 |
| `core/rag_vector_store.py` | 收缩为 Chroma 适配器：只保留 `get_vector_store()`；`get_vector_retriever/get_bm25_retriever/get_hybrid_retriever` 降为 shim 转发到 `rag/` 对应 retriever |
| `core/rag_chain.py` | 标 deprecated（评测基线保留，行为不动） |

**不动**：`rag/` 全套契约（`BaseRetriever`/`RetrievalService`/`RetrievalResponse`/四 retriever/工具包装）零改动，它是被接管方。

**收益**：一个检索接口 = 一处 tenant_id 过滤；统一 `RetrievalResponse` 让 citation/评测可统一消费；消除"两套检索并存漂移"。

**验证**：rag/ 契约层离线可验（`test_vector_store.py`、`test_query_policy.py`）；agentic_rag 接线改动标 `integration` 冒烟（semantic 检索需 embedding 网络调用）。

### P0-3 图单例化 + 统一 checkpointer

**现状**：`api/agentic_rag_router.py`、`api/multi_agent_router.py` 每请求重建图；checkpointer 各自 `InMemorySaver()`，会话无法持久化。

**改动文件**：

| 文件 | 改动 |
|---|---|
| `core/checkpointer.py`（新增） | `get_checkpointer()`：`DATABASE_URL` 为 postgres → `AsyncPostgresSaver`（依赖已在 uv.lock），否则 `InMemorySaver` |
| `core/agentic_rag.py` | 加 `@lru_cache get_agentic_rag_graph()`；`build_agentic_rag_graph()` 保留为内部委托 |
| `core/multi_agent.py` | 同上，`get_multi_agent_graph()` |
| `core/human_loop.py` | 同上，`get_human_loop_graph()` |
| `api/agentic_rag_router.py`、`api/multi_agent_router.py` | 改调单例入口，请求内零构建 |

**收益**：图构建一次复用（并发不浪费）；会话经 Postgres checkpointer 持久化；thread_id 仍按 `{user_id}_{session_id}` 传入。

**验证**：单例身份测试（两次调用同一对象，构建不调 LLM，离线可验）；并发会话不串状态（集成冒烟）；`test_graph_build.py` 全绿。

---

## P1：目录收敛（结构可见化）

| # | 改动 | 理由 |
|---|---|---|
| 1 | `api/` → `apps/api/`；`core/` 拆为 `domain/`（编排器、图定义）+ `capabilities/`（rag/memory/tools/agents）+ `platform/`（config/security/metrics/saas 横切） | 架构变成物理事实：review 一眼看出平台层不该 import 能力层；~40 个文件 import 路径脚本批量改 + grep 验证残留 |
| 2 | LLM 出口统一：`lc_baseline.py`、`react_agent_new.py` 各自 new 的 `ChatOpenAI` 收敛到 `llm_client.py` 单一出口 | 换模型 / Token 成本统计 / M2 按租户注入 model_name/temperature 都只需改一处 |

## P2：兼容与收尾

| # | 改动 | 理由 |
|---|---|---|
| 3 | 旧路径 deprecation shim（`core/rag_chain.py` 等转发到新位置） | examples/ 与旧 demo 全部 import 旧路径，不加壳全崩；零成本保住演进证据 |
| 4 | `examples/` 冻结归档：标注只读，README 说明"产品代码在 apps/ 与 capabilities/" | 面试叙事加分项；防止新代码往归档里长 |
| 5 | ruff 基线清理（19 个既有错误：B008/RUF013 等） | 合并搬移会改行号，收尾一次清干净，保证 M2 开始时 CI 净 |

---

## M1 验收

- [ ] `pytest` 全绿（基线 16 passed / 1 skipped 不破，新增用例计入）
- [ ] 一条命令起服务（`uv run python main.py`）
- [ ] 旧 demo / examples 可跑（shim 生效）
- [ ] ruff check 干净
- [ ] 记忆/检索/图各只有一套实现（grep 验证无第二套 store / 检索工厂 / 图构建调用点）
