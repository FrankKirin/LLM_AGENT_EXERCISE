# 🤖 多租户企业知识库智能助手（SaaS AI Agent 平台）

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Framework-LangChain%20%7C%20LangGraph-000000?style=flat-square" alt="LangChain">
  <img src="https://img.shields.io/badge/API-FastAPI-009688?style=flat-square" alt="FastAPI">
  <img src="https://img.shields.io/badge/VectorDB-Chroma-FF6F61?style=flat-square" alt="Chroma">
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License">
</p>

> 一个从学习实验收敛而来的**多租户企业知识库智能助手**：以 LangGraph 为 Agent 编排核心，上层叠加 SaaS 平台化能力（租户隔离、配额、安全加固、可观测、评测闭环），而不是把多个 demo 简单拼成大杂烩。

---

## 📌 目录

- [✨ 核心特性](#-核心特性)
- [🏗️ 系统架构](#️-系统架构)
- [🛠️ 技术栈](#️-技术栈)
- [📂 目录结构](#️-目录结构)
- [🧪 测试与工程质量](#-测试与工程质量)
- [🚀 快速开始](#-快速开始)
- [🗺️ 演进规划](#️-演进规划)

---

## ✨ 核心特性

### 1. 🧠 LangGraph Agent 编排核心
- [x] **ReAct Agent**：手写思考-行动-观察循环（工具调用 → ToolMessage 回传 → 最多 3 轮），理解 Agent 底层机制
- [x] **Agentic RAG**：将 Semantic / BM25 / Hybrid / MMR 四种检索策略封装为 `StructuredTool`，由 LLM 自主决策调用；配合 Query 重写（关键词提取 + 指代消解）与检索质量评估节点，不满意时自动重写重试（上限 3 次）
- [x] **Supervisor 多 Agent**：任务拆解 → Worker 分工调研 → 结果汇总
- [x] **Human-in-the-loop**：人工审批子图（pending / approved / rejected 状态机），高风险操作需人工放行

### 2. 🗃️ 三级记忆体系 (`memory_manager.py`)
- [x] **短期记忆**：会话历史（InMemoryChatMessageHistory）
- [x] **中期记忆**：长对话压缩为结构化摘要，降低 Token 消耗
- [x] **长期记忆**：Chroma 向量库存储用户偏好与关键事实，跨会话语义检索；写入时强制携带 `tenant_id` 元数据，检索时过滤，实现租户隔离

### 3. 🏢 多租户 SaaS 平台层 (`saas_platform/`)
- [x] **租户管理**：租户 CRUD、API Key 鉴权、租户启停
- [x] **Token 配额**：按租户月度 Token 配额统计与扣减，超限拒绝服务
- [x] **按租户 Agent 配置**：system_prompt / model / temperature 从数据库读取，动态构建 Agent 图
- [x] **动态工具市场**：从数据库读取 JSON Schema + 执行代码，`jsonschema` 校验参数后动态生成 `StructuredTool`；系统上下文（tenant_id 等）注入但不暴露给 LLM

### 4. 🔒 安全加固
- [x] **滑动窗口限流**：每用户每分钟请求上限
- [x] **熔断器**：错误率超阈值快速失败，冷却后半开试探
- [x] **输入校验**：Prompt 注入检测
- [x] **输出过滤**：PII（个人可识别信息）脱敏

### 5. 📊 可观测与评测闭环
- [x] **Prometheus 指标**：`MetricsMiddleware` 采集请求量 / 延迟 / LLM 调用，`/metrics` 暴露
- [x] **离线评测引擎**：标杆 / 长尾 / 对抗三类用例集，批量评测 + 版本对比，自动识别退化
- [x] **LLM-as-Judge**：用 LLM 对回答质量打分
- [x] **AB 实验**：流量哈希分流 + scipy 显著性检验，验证改动效果
- [x] **结构化日志**：统一格式化错误 / 警告 / 信息日志

### 6. 🌊 服务层
- [x] **FastAPI + SSE 流式输出**：对话接口流式返回
- [x] **统一异常处理**：全局兜底，异常返回结构化错误
- [x] **惰性配置**：`Settings` 不在 import 时校验，首次访问 fail-fast，无 `.env` 也能跑单测

---

## 🏗️ 系统架构

```mermaid
graph TB
    Client["客户端 / curl"] -->|"HTTP / SSE"| API["FastAPI 路由层<br/>chat · tool · rag · agent · saas"]

    subgraph Platform["平台层"]
        Security["安全<br/>API Key 鉴权 · 限流 · 熔断<br/>注入校验 · PII 脱敏"]
        Tenant["多租户<br/>租户管理 · Token 配额<br/>按租户 Agent 配置 · 工具市场"]
        Obs["可观测<br/>Prometheus 指标 · 结构化日志"]
        Eval["评测<br/>离线评测 · LLM-Judge · AB 实验"]
    end

    subgraph Capability["能力层（LangGraph 编排）"]
        ReAct["ReAct Agent"]
        RAG["Agentic RAG<br/>四策略检索工具化 + Query 重写<br/>+ 检索质量自评重试"]
        Multi["Supervisor 多 Agent"]
        HITL["Human-in-the-loop"]
        Memory["三级记忆<br/>短期 / 摘要 / 长期向量"]
    end

    API --> Security
    API --> Tenant
    API --> ReAct
    API --> RAG
    API --> Multi
    API --> HITL
    ReAct --> Memory
    RAG --> Memory
    RAG --> VectorStore[("Chroma 向量库")]
    Memory --> VectorStore
    Tenant --> DB[("SQLite<br/>租户 / 配置 / 用量")]
    Obs -.-> API
    Eval -.-> RAG
```

**设计主线**：入口收敛为统一对话接口，RAG、工具、多 Agent 都是编排器背后的可插拔能力，由配置开关控制，而不是并列成多个 HTTP 入口。

---

## 🛠️ 技术栈

| 层 | 选型 |
| :--- | :--- |
| **Agent 框架** | LangChain, LangGraph |
| **服务框架** | FastAPI + Uvicorn（SSE 流式） |
| **向量数据库** | ChromaDB |
| **关系数据库** | SQLite（aiosqlite，SQLAlchemy 异步） |
| **大语言模型** | DeepSeek / OpenAI 兼容接口 |
| **Embedding** | BAAI/bge-m3（SiliconFlow） |
| **可观测性** | Prometheus + 结构化日志（LangSmith 可选接入） |
| **包管理** | uv / Python 3.11 |

---

## 📂 目录结构

```text
.
├── main.py                  # FastAPI 入口：create_app() 统一装配路由与中间件
├── apps/api/                # 入口层：HTTP 路由（只做协议转换，不含业务逻辑）
│   ├── chat_router.py       #   对话接口（SSE 流式）
│   ├── rag_router.py        #   RAG 检索
│   ├── agent_router.py      #   ReAct Agent
│   ├── agentic_rag_router.py#   Agentic RAG
│   ├── graph_agent_router.py#   LangGraph 图 Agent
│   ├── multi_agent_router.py#   多 Agent
│   └── tool_router.py       #   工具调用
├── domain/                  # 编排层：Agent 图定义与执行
│   ├── react_agent_new.py   #   ReAct 循环实现
│   ├── agentic_rag.py       #   Agentic RAG 流水线
│   ├── react_graph.py       #   LangGraph 状态机
│   ├── multi_agent.py       #   Supervisor 多 Agent
│   ├── human_loop.py        #   人工审批子图
│   └── memory_agent.py      #   记忆维护触发器编排
├── capabilities/            # 能力层：可插拔能力实现
│   ├── memory_manager.py    #   三级记忆管理器
│   ├── rag_vector_store.py  #   向量库 / 检索器（Chroma 适配器）
│   ├── rag_chain.py         #   基线 RAG（评测对照组，deprecated）
│   ├── tools.py / new_tools.py / tool_executor.py / error_tools.py
│   ├── retriever_manager.py #   检索器管理
│   └── performance_optimizer.py # 答案缓存等性能优化
├── infra/                   # 平台层：横切关注点（原 platform/，因与 Python
│   │                          #   标准库 platform 模块冲突而改名）
│   ├── config.py / llm_client.py / logger.py / structured_logger.py
│   ├── metrics/             #   Prometheus 指标
│   ├── security/            #   鉴权 / 限流 / 熔断 / 注入校验 / PII 脱敏
│   ├── rate_limiter.py      #   滑动窗口限流
│   ├── checkpointer.py      #   统一 checkpointer 工厂
│   ├── response.py          #   统一响应包装
│   ├── health_check.py      #   健康检查
│   ├── eval/                #   离线评测 / LLM-Judge / AB 实验
│   ├── chat_memory.py       #   兼容适配层（deprecated）
│   └── saas_platform/       #   多租户 SaaS 平台
│       ├── api.py           #     租户接口
│       ├── auth.py          #     租户鉴权 + Token 配额
│       ├── models/          #     租户 / Agent 配置 / 用量 / 插件模型
│       ├── agent_graph/     #     按租户配置构建 Agent 图
│       ├── graph/           #     租户图构建
│       ├── tool_market/     #     动态工具构建器
│       ├── plugins/         #     插件加载器 + 示例插件
│       └── db/              #     SQLAlchemy 异步引擎与会话
├── rag/                     # 检索契约层：BaseRetriever + RetrievalService
├── tests/                   # pytest 测试
├── examples/ scripts/       # 学习过程归档（只读，不参与主链路，
│                            #   保留旧 import 路径，不再维护）
├── arch_design/             # 架构设计文档与图
├── docs/                    # 架构文档 / ADR / 里程碑清单
└── combine_roadmap.md       # 整合路线图（现状盘点与演进规划）
```

> 分层依赖方向：`apps/` → `domain/` → `capabilities/` → `infra/`，自上而下单向。
> `examples/` 与 `scripts/` 是从早期练习代码归档而来，保留作为学习过程记录；产品代码集中在 `apps/`、`domain/`、`capabilities/`、`infra/`。

---

## 🧪 测试与工程质量

| 用例 | 覆盖点 |
| :--- | :--- |
| `test_tenant_isolation.py` | 两租户数据独立，互不串读 |
| `test_memory_manager.py` | 三级记忆的读写与摘要 |
| `test_chat_stream.py` | SSE 流式协议 |
| `test_vector_store.py` | 向量库检索 |
| `test_config.py` | 惰性配置 fail-fast |
| `test_query_policy.py` | Query 重写策略 |
| `test_graph_build.py` | 按租户配置构建 Agent 图 |
| `test_plugins_loader.py` / `test_tool_market.py` | 插件加载与动态工具 |
| `test_plugins_model.py` | 插件数据模型 |

**设计约束**：`Settings` 采用惰性加载——测试无需真实 `.env` 即可导入模块并执行；网络相关用例可标记后默认跳过，保证 CI 可跑。

---

## 🚀 快速开始

### 1. 安装依赖

```bash
uv sync
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 填写 LLM_API_KEY 与 EMBEDDING_API_KEY（必填，其余有默认值）
```

### 3. 启动服务

```bash
uv run python main.py
# 服务默认运行在 http://0.0.0.0:8000
# 交互式文档: http://0.0.0.0:8000/docs
# Prometheus 指标: http://0.0.0.0:8000/metrics
```

### 4. 可视化 UI（Streamlit）

```bash
# 另一个终端（服务须先起）
uv run streamlit run apps/ui/app.py
# 浏览器打开 http://localhost:8501
```

三页面：对话（SSE 流式渲染 + citation 引用回链卡片）、租户切换（隔离演示——citation 卡片消失即隔离生效）、会话列表。UI 消费 `/v1/chat` 的 SSE 事件协议——协议即渲染数据源。

### 5. 2 分钟演示脚本

```bash
bash scripts/demo_2min.sh   # 前置：服务已启动 + .env 的 key 有效
```

六幕 curl 链路：服务就绪 → 建租户 → 入库提单样本 → 带引用问答 → 切租户验证隔离 → 看指标。

---

## 🗺️ 演进规划

已实现核心能力后，下一步收敛方向（详见 [combine_roadmap.md](combine_roadmap.md) 与 [docs/decisions/](docs/decisions/)）：

- [ ] **M1 端到端链路**：统一 `/v1/chat` 入口 + 统一 SSE 事件协议（meta / token / citation / usage / done）
- [ ] **M2 能力层接入**：Function Calling → MCP → Supervisor 多 Agent，全部挂在编排器后，开关控制
- [ ] **M3 平台化**：租户隔离检索测试、评测接入 CI、真实指标（recall@5 / 首 token P95 / Token 成本）
- [ ] **M4 产品化**：最小 UI、Docker Compose、CI（ruff + pytest + eval smoke）

> 指标数据（recall、延迟、成本）待 M3 实测后补充，本 README 不预设数字。
