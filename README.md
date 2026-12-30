# 🤖 多租户企业知识库智能助手

> 面向**货代行业**的多租户 SaaS AI Agent 平台：基于 LangGraph 编排 RAG / 工具 / 多 Agent 能力，上层叠加租户隔离、配额、安全加固与评测闭环，服务货代企业的提单、Incoterms、HS 编码、运价、报关等知识库问答场景。

## 🏢 行业背景

货代企业知识库文档分散（提单规则、贸易术语、运价表、报关流程……），一线业务员查询效率低。本项目构建一个多租户知识库智能助手：文档入库 → 语义检索 → 带引用流式问答，并按租户隔离数据与配额，支撑多企业共享同一平台。

## ✨ 核心能力

### 🧠 Agent 编排核心（LangGraph）
- **ReAct Agent**：手写思考-行动-观察循环，理解底层机制
- **Agentic RAG**：Semantic / BM25 / Hybrid / MMR 四种检索策略封装为 `StructuredTool`，LLM 自主决策；Query 重写 + 检索质量自评重试（上限 3 次）
- **Supervisor 多 Agent**：任务拆解 → Worker 分工调研 → 汇总
- **Human-in-the-loop**：人工审批状态机，高风险操作需放行

### 🗃️ 三级记忆体系
短期（会话历史）→ 中期（结构化摘要降 Token）→ 长期（Chroma 向量库，跨会话语义检索）。写入强制携带 `tenant_id`，检索时过滤，实现租户隔离。

### 🏢 多租户 SaaS 平台层
租户 CRUD、API Key 鉴权、Token 配额扣减、按租户 Agent 配置（system_prompt / model / temperature 从 DB 读取）、动态工具市场（JSON Schema + jsonschema 校验）。

### 🔒 安全加固
滑动窗口限流、熔断器、Prompt 注入检测、PII 脱敏。

### 📊 可观测与评测闭环
Prometheus 指标、离线评测引擎（标杆 / 长尾 / 对抗三类用例）、LLM-as-Judge、AB 实验（流量哈希分流 + scipy 显著性检验）。

## 🚚 货代领域工具

检索之外的确定性能力，LLM 按需调用：

| 工具 | 能力 |
| :--- | :--- |
| `hs_code_lookup` | HS 编码段 + 监管条件查询（锂电池 / 服装 / 玩具等品类） |
| `bl_field_check` | 提单字段校验：收货人一致性 / 超重 / 港口代码 / 箱号格式 |
| `incoterms_explain` | Incoterms 2020 结构化解释：风险转移点 + 费用划分 |
| `freight_rate_query` | 海运运价查询（时效数据，接口形态已就绪） |

**分工原则**：答案是数据/计算（编码、校验、时效值）→ 工具；答案是知识/解释（规则、流程）→ 检索。两者重叠时先检索后工具，工具是检索覆盖不到时的补充，不是平行实现。

## 🏗️ 系统架构

```mermaid
graph TB
    Client["客户端"] -->|"HTTP / SSE"| API["FastAPI /v1/chat"]
    subgraph Platform["平台层"]
        Security["安全：鉴权·限流·熔断·注入·脱敏"]
        Tenant["多租户：CRUD·配额·配置·工具市场"]
        Obs["可观测：Prometheus·结构化日志"]
        Eval["评测：离线·LLM-Judge·AB"]
    end
    subgraph Capability["能力层（LangGraph 编排）"]
        ReAct["ReAct Agent"]
        RAG["Agentic RAG：四策略工具化 + 重写 + 自评重试"]
        Multi["Supervisor 多 Agent"]
        HITL["Human-in-the-loop"]
        Memory["三级记忆"]
    end
    API --> Security & Tenant & ReAct & RAG & Multi & HITL
    ReAct & RAG & Memory --> VectorStore[("Chroma 向量库")]
    Tenant --> DB[("SQLite / Postgres")]
```

**设计主线**：入口收敛为统一对话接口，RAG、工具、多 Agent 都是编排器背后的可插拔能力，由配置开关控制，而不是并列成多个 HTTP 入口。

## 📊 实测数据（评测报告见 `docs/eval_report.md`）

| 指标 | 数值 |
| :--- | :--- |
| 用例总数 | 28 条（hero 7 + long_tail 6 + adversarial 5 + private 6 + multi_hop 4） |
| 全链路通过率 | **100%**（hero / long_tail / adversarial / private / multi_hop 全通过） |
| hybrid_rerank recall@5 | **95.7%**（22/23） |
| hybrid_rerank recall@20 | 100%（23/23） |
| 生成模型 | deepseek-ai/DeepSeek-V3.2 |
| Embedding / Reranker | BAAI/bge-m3 + bge-reranker-v2-m3 |
| Judge 模型 | zai-org/GLM-5.3-Flash（与生成分离，无 self-preference bias） |

> 数据来自 `docs/eval_report.md`，可复现（3 条命令重建语料）。

## 🚀 快速开始

```bash
uv sync                          # 安装依赖
cp .env.example .env             # 填 LLM_API_KEY 与 EMBEDDING_API_KEY
uv run python main.py            # 启动服务 http://0.0.0.0:8000
bash scripts/demo_2min.sh        # 2 分钟演示：建租户 → 入库 → 问答 → 切租户验证隔离 → 看指标
```

可视化 UI（Streamlit）：`uv run streamlit run apps/ui/app.py` → http://localhost:8501

## 📁 代码组织

```
apps/api/        # 入口层：HTTP 路由，只做协议转换
domain/         # 编排层：LangGraph 状态机
capabilities/   # 能力层：记忆 · 检索 · 工具
infra/          # 平台层：租户 · 安全 · 指标 · 评测
examples/       # 历史版本归档（只读，产品代码不在此）
```

> 分层依赖方向：`apps/` → `domain/` → `capabilities/` → `infra/`，自上而下单向。
