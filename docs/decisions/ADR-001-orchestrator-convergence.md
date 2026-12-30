# ADR-001 从多 router 收敛到单入口编排器

- **状态**：已采纳（M1 阶段执行）
- **日期**：2026-12

## 背景

项目早期按学习主题分别搭建了 7 个并列的业务 router（chat / tool / rag / agent / graph_agent / agentic_rag / multi_agent），每个 router 背后各建一套 Agent 实现。直接拼接暴露了三个问题：

1. 返回格式不一致（有的返回字符串，有的返回 `{code, data}`），前端与评测无法统一消费
2. 会话上下文在 router 之间无法复用，记忆、租户信息各自拼装
3. 每个请求处理函数里 `build_*_graph()`，图无法复用、无法持久化会话、并发浪费

## 决策

收敛为单一对话入口 `POST /v1/chat`，RAG、工具、多 Agent 降级为编排器背后的**可插拔能力**，由配置开关（`ENABLE_TOOLS`、`ENABLE_MULTI_AGENT`）控制，而不是并列成多个 HTTP 入口。

```
ChatOrchestrator
  ├─ resolve tenant/user/session   # 上下文一次解析，全程透传
  ├─ load memory                   # 短期 + 摘要 + 长期
  ├─ decide route                  # 直接回答 / RAG / 工具 / 多 Agent
  ├─ execute capability             # 统一接口
  └─ stream events                 # meta/token/citation/usage/done/error
```

## 理由

- **统一协议**：SSE 事件定为 meta / token / citation / usage / done / error，前端、评测、日志按同一协议消费
- **统一上下文**：tenant / user / session 用依赖注入 + contextvars 透传，RAG、记忆、工具全部从同一处取值
- **成本可控**：简单问答不路由到多 Agent，不付多 Agent 的 Token 成本；复杂任务才升级

## 后果

- 旧 router 在迁移期保留为兼容入口（deprecation shim），避免演示全部失效
- 编排器成为唯一复杂度集中点，需要重点保证其可测试性（路由决策可注入 fake 能力）
- 返回统一 `{code, data, message}` 包装，错误码集中定义
