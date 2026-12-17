# 架构设计

## 1. 总体分层

系统分为四层，依赖方向自上而下单向流动：

```
┌─────────────────────────────────────────┐
│  入口层    FastAPI 路由（api/）          │  只做协议转换：HTTP ↔ 核心调用
├─────────────────────────────────────────┤
│  编排层    LangGraph 状态机（core/）     │  ReAct / Agentic RAG / 多 Agent / HITL
├─────────────────────────────────────────┤
│  能力层    记忆 · 检索 · 工具           │  统一接口，可替换实现
├─────────────────────────────────────────┤
│  平台层    租户 · 安全 · 指标 · 评测    │  横切所有业务能力
└─────────────────────────────────────────┘
```

核心原则：**入口收敛，能力可插拔**。RAG、工具、多 Agent 不是并列的 HTTP 入口，而是编排器背后由配置开关控制的能力。

## 2. 请求生命周期

以一次对话请求为例：

```
1. 鉴权        Tenant API Key → verify_tenant → 租户对象（无效则 401）
2. 配额检查    check_token_quota → 本月已用 Token vs 月度配额（超限则拒绝）
3. 上下文解析  tenant_id / user_id / session_id 一次解析，全程透传
4. 记忆加载    三级记忆：会话历史 + 摘要 + 长期向量记忆（检索强制 tenant_id 过滤）
5. 路由决策    直接回答 / RAG 检索 / 工具调用 / 多 Agent（由问题复杂度决定）
6. 能力执行    LangGraph 图执行：Agent 推理 → 工具调用（ToolNode）→ 结果回传
7. 流式输出    SSE：meta → token* → citation → usage → done（错误走 event: error）
8. 落库        Token 用量写入 TokenUsageLog，供配额统计与成本分析
```

## 3. 关键数据模型

| 模型 | 用途 | 隔离维度 |
| :--- | :--- | :--- |
| `Tenant` | 租户、API Key、月度配额 | tenant_id |
| `TenantAgentConfig` | 按租户的 system_prompt / model / temperature | tenant_id |
| `TokenUsageLog` | Token 用量流水（配额与成本核算） | tenant_id |
| `Plugin` | 动态工具定义（JSON Schema + 执行代码） | tenant_id |
| 会话历史 / 向量记忆 | 对话与会话级记忆 | (tenant, user, session) |

隔离规则：**租户维度的一切数据（文档、长期记忆、工具、用量）写入时携带 tenant_id，检索时强制过滤**，并由 `tests/test_tenant_isolation.py` 验证。

## 4. LangGraph 编排

- 状态用 `TypedDict` 定义，消息列表用 `Annotated[list, operator.add]` reducer 自动合并
- 条件边实现循环控制（Agentic RAG 的"评估不满意 → 重写重试"环）
- Human-in-the-loop 用独立子图 + 审批状态机（pending / approved / rejected）实现
- 图构建按租户配置动态进行（`build_agent_with_tenant_config`）

## 5. 部署形态

单进程 FastAPI + SQLite + Chroma（本地文件），**明确不上微服务 / K8s**：

- 单体足够支撑个人项目与演示场景，过早拆分是负债
- SQLite 通过 `DATABASE_URL` 可切换，生产可平滑替换为 Postgres
- 评测与限流为进程内实现；多实例部署时限流 / 缓存需外置 Redis（已预留接口）

## 6. 相关决策

- [ADR-001 从多 router 收敛到单入口编排器](decisions/ADR-001-orchestrator-convergence.md)
- [ADR-002 三级记忆体系设计](decisions/ADR-002-three-level-memory.md)
- [ADR-003 Agentic RAG 策略工具化](decisions/ADR-003-agentic-rag-tool-ization.md)
