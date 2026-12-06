from prometheus_client import Counter, Gauge, Histogram

# 1. HTTP请求指标
AGENT_HTTP_REQUESTS = Counter(
    "agent_http_requests_total",
    "HTTP 请求累计次数",
    ["method", "route", "status_code"],
)

AGENT_HTTP_REQUEST_DURATION = Histogram(
    "agent_http_request_duration_seconds",
    "HTTP 请求处理耗时",
    ["method", "route"],
    buckets=[0.1, 0.3, 0.5, 1, 2, 5, 10, 30, 60],
)

AGENT_HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "agent_http_requests_in_progress",
    "当前正在处理的 HTTP 请求数量",
)

# 2.Agent执行指标
AGENT_GRAPH_CALLS = Counter(
    "agent_graph_calls_total",
    "LangGraph 执行累计次数",
    ["outcome"],
)

AGENT_GRAPH_DURATION = Histogram(
    "agent_graph_duration_seconds",
    "LangGraph 执行耗时",
    buckets=[0.5, 1, 2, 5, 10, 20, 30, 60, 120],
)


# ==================================================
# 3. 转人工业务指标
# ==================================================

AGENT_ESCALATION_DECISIONS = Counter(
    "agent_escalation_decisions_total",
    "Agent 判断需要转人工的累计次数",
)

# 4. LLM / Tool / Agent 细粒度指标（手动埋点）
AGENT_LLM_CALLS = Counter(
    "agent_llm_calls_total",
    "LLM 调用总数",
    ["model", "status"],
)

AGENT_LLM_TOKENS = Counter(
    "agent_llm_tokens_total",
    "LLM Token 消耗",
    ["model", "token_type"],
)

AGENT_LLM_DURATION = Histogram(
    "agent_llm_duration_seconds",
    "LLM 调用延迟(秒)",
    ["model"],
    buckets=[0.5, 1, 2, 5, 10, 30, 60],
)

AGENT_TOOL_CALLS = Counter(
    "agent_tool_calls_total",
    "工具调用总数",
    ["tool_name", "status"],
)

AGENT_ERRORS = Counter(
    "agent_errors_total",
    "错误总数",
    ["error_type", "endpoint"],
)

AGENT_ITERATION_COUNT = Histogram(
    "agent_iterations",
    "Agent 迭代轮次",
    ["agent_type"],
    buckets=[1, 2, 3, 5, 8, 10],
)
