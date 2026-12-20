# 这一层用来创建SSE流式请求客户端
# 实现流式请求业务逻辑
# 核心：LLM调用 + 指数退避重试
from functools import lru_cache

from langchain_openai import ChatOpenAI
from openai import APIError, APITimeoutError, OpenAI
from tenacity import (
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from infra.logger import logger
from infra.settings import settings


@lru_cache
def get_client() -> OpenAI:
    """惰性创建 OpenAI 客户端，避免 import 阶段就要求完整配置。"""
    return OpenAI(
        base_url=settings.llm_base_url,
        # SecretStr 直接 str() 会得到 '**********'，必须取真实值
        api_key=settings.llm_api_key.get_secret_value(),
        timeout=settings.llm_timeout,
    )


def _retrying() -> Retrying:
    """调用时再读取配置，保证模块 import 不依赖 .env。"""
    return Retrying(
        stop=stop_after_attempt(settings.max_retry_times),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        retry=retry_if_exception_type((APITimeoutError, APIError)),
        before_sleep=lambda retry_state: logger.warning(
            f"LLM调用失败，准备重试 {retry_state.attempt_number}"
        ),
    )


def llm_chat_with_tools(messages: list, tools: list | None = None):
    """同步接口，支持原生Function Calling"""
    resp = None
    for attempt in _retrying():
        with attempt:
            resp = get_client().chat.completions.create(
                model=settings.llm_model,
                messages=messages,
                tools=tools,
                tool_choice="auto",  # auto 表示有现成tool，none 表示没有现成tool
                stream=False,
                timeout=settings.llm_timeout,
            )
    return resp


def llm_stream_chat(messages: list):
    logger.info("发起LLM流式请求", messages=messages)
    # temperature 显式 0.1：与 Agentic RAG 链路（get_llm 默认）一致——
    # 不传时走 API 默认（DeepSeek 默认偏高），是评测回归链路波动与
    # 长回答倾向（拒答防线被击穿）的真实来源
    stream = get_client().chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        temperature=settings.llm_temperature,
        stream=True,
        stream_options={"include_usage": True},
    )
    return stream

@lru_cache
def get_llm(**overrides) -> ChatOpenAI:
    """ChatOpenAI 唯一出口（LangChain 生态用；与 get_client 并列，
    后者是 OpenAI 原生 SDK，供 SSE 流式 llm_stream_chat 用）。

    overrides 供按租户配置的动态场景传参（model/temperature 等），
    缺省走 settings 单例配置。
    """
    kwargs: dict = {
        "base_url": settings.llm_base_url,
        "api_key": settings.llm_api_key,
        "model": settings.llm_model,
        "temperature": settings.llm_temperature,
        "timeout": settings.llm_timeout,
    }
    kwargs.update(overrides)
    return ChatOpenAI(**kwargs)
