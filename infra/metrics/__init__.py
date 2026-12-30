"""Prometheus 指标与 FastAPI 监控中间件。

统一入口：`from infra.metrics import MetricsMiddleware, get_metrics_response`。
"""

import time

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware

from .metrics import (  # noqa: F401
    AGENT_ERRORS,
    AGENT_HTTP_REQUEST_DURATION,
    AGENT_HTTP_REQUESTS,
    AGENT_HTTP_REQUESTS_IN_PROGRESS,
    AGENT_ITERATION_COUNT,
    AGENT_LLM_CALLS,
    AGENT_LLM_DURATION,
    AGENT_LLM_TOKENS,
    AGENT_TOOL_CALLS,
)

_EXCLUDED_PATHS = {"/metrics", "/health", "/ready"}


class MetricsMiddleware(BaseHTTPMiddleware):
    """零侵入记录 HTTP 请求次数、延迟与并发数。"""

    async def dispatch(self, request: Request, call_next):
        if request.url.path in _EXCLUDED_PATHS:
            return await call_next(request)

        AGENT_HTTP_REQUESTS_IN_PROGRESS.inc()
        start = time.perf_counter()
        response = None
        try:
            response = await call_next(request)
            return response
        finally:
            # 路由模板比原始 path 的标签基数低，避免 /sessions/xxx 打爆指标
            route = request.scope.get("route")
            route_path = getattr(route, "path", request.url.path)
            if response is not None:
                AGENT_HTTP_REQUESTS.labels(
                    request.method, route_path, str(response.status_code)
                ).inc()
            AGENT_HTTP_REQUEST_DURATION.labels(
                request.method, route_path
            ).observe(time.perf_counter() - start)
            AGENT_HTTP_REQUESTS_IN_PROGRESS.dec()


def get_metrics_response() -> Response:
    """把进程内 Prometheus 指标转换成 HTTP 响应。"""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def record_llm_call(
    model: str,
    duration: float,
    status: str = "success",
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
):
    AGENT_LLM_CALLS.labels(model=model, status=status).inc()
    AGENT_LLM_DURATION.labels(model=model).observe(duration)
    if prompt_tokens:
        AGENT_LLM_TOKENS.labels(model=model, token_type="prompt").inc(prompt_tokens)
    if completion_tokens:
        AGENT_LLM_TOKENS.labels(
            model=model, token_type="completion"
        ).inc(completion_tokens)


def record_tool_call(tool_name: str, status: str = "success"):
    AGENT_TOOL_CALLS.labels(tool_name=tool_name, status=status).inc()


def record_agent_iteration(agent_type: str, iterations: int):
    AGENT_ITERATION_COUNT.labels(agent_type=agent_type).observe(iterations)
