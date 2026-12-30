import os
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(str, Enum):
    # 环境枚举
    DEV = "development"
    STAGING = "staging"
    PROD = "production"

class Settings(BaseSettings):
    # 全局配置
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent /".env", 
        env_file_encoding="UTF-8",
        extra="ignore"   # 忽略.env中有，但是Settings中没有定义的字段
    )

    env: Environment = Field(default=Environment.DEV, alias="ENV")  # 默认从环境变量，.env文件中找ENV，没有就赋值Environment.DEV
    service_name: str = Field(default="llm-agent-server", alias="SERVICE_NAME")
    version: str = Field(default="1.0.0", alias="VERSION")

    # 服务配置
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")
    workers: int = Field(default=2, alias="WORKERS")

    # LLM配置
    llm_base_url: str = Field(alias="LLM_BASE_URL")
    llm_api_key: SecretStr = Field(alias="LLM_API_KEY")
    llm_model: str = Field(default="deepseek-v4-flash", alias="LLM_MODEL")
    llm_timeout: int = Field(default=60, alias="LLM_TIMEOUT")
    llm_temperature: float = Field(default=0.1, alias="LLM_TEMPERATURE")      # 主链路默认（/v1/chat、RAG 链）
    judge_temperature: float = Field(default=0.0, alias="JUDGE_TEMPERATURE")  # judge 专用
    agent_temperature: float = Field(default=0.1, alias="AGENT_TEMPERATURE")  # Agentic/ReAct 基线（允许组织语言）
    # judge 专用模型（方案 B：裁判与被测分离，消除 self-preference bias）。
    # None = 回退 llm_model（旧行为）；配置 JUDGE_MODEL 后 judge 走独立模型。
    # 注意：换裁判模型必须重校 JUDGE_FAITHFULNESS_THRESHOLD（分数分布不可迁移）。
    judge_model: str | None = Field(default=None, alias="JUDGE_MODEL")
    # judge 独立端点：主链路换端点（如 teleai）时裁判模型可能不在同一平台，
    # 配置 JUDGE_BASE_URL/JUDGE_API_KEY 让 judge 走自己的端点（默认回退主链路）。
    judge_base_url: str | None = Field(default=None, alias="JUDGE_BASE_URL")
    judge_api_key: SecretStr | None = Field(default=None, alias="JUDGE_API_KEY")
    max_retry_times: int = Field(default=3, alias="MAX_RETRY_TIMES")

    # LangSmith配置
    langsmith_api_key: str = Field(default="", alias="LANGSMITH_API_KEY")
    langsmith_project: str = Field(default="default", alias="LANGSMITH_PROJECT")
    langsmith_tracing: bool = Field(default=False, alias="LANGSMITH_TRACING")

    # Embedding配置
    embedding_api_key: SecretStr = Field(alias="EMBEDDING_API_KEY")
    embedding_base_url: str = Field(default="https://api.siliconflow.cn/v1", alias="EMBEDDING_BASE_URL")
    embedding_model: str = Field(default="BAAI/bge-m3", alias="EMBEDDING_MODEL")

    # Rerank配置（cross-encoder 精排——与 embedding 同端点同 key）
    rerank_model: str = Field(default="Pro/BAAI/bge-reranker-v2-m3", alias="RERANK_MODEL")

    # 检索候选池大小（单一配置源）：BM25 构建 k 与 HybridRetriever.fetch_k 必须同值。
    # 构建时定死的 k 若小于 fetch_k，keyword 通道池子被掐死——实证：默认 k=5 vs
    # fetch_k=20，keyword @20 == @5，融合里 keyword 贡献被系统性低估。
    retrieval_pool_k: int = Field(default=20, alias="RETRIEVAL_POOL_K")

    # 生产级配置
    @property
    def log_level(self) -> str:
        return "DEBUG" if self.env == Environment.DEV else "INFO"

    @property
    def is_production(self) -> bool:
        return self.env == Environment.PROD

    @property
    def max_concurrent_requests(self)->int:
        return 50 if self.is_production else 100

    # 配置校验，启动时会检查配置是否合法
    # validator必须是一个类方法，类方法第一个参数必须是cls，类方法必须加 @classmethod 装饰器
    @field_validator("llm_api_key")
    @classmethod
    def check_api_key_not_empty(cls, v: SecretStr) -> SecretStr:
        raw = v.get_secret_value()
        if not raw or raw.strip() == "":
            raise ValueError("LLM_API_KEY不能为空, 请在.env中配置")
        return v

    @field_validator("embedding_api_key")
    @classmethod
    def check_embedding_api_key_not_empty(cls, v: SecretStr) -> SecretStr:
        raw = v.get_secret_value()
        if not raw or raw.strip() == "":
            raise ValueError("EMBEDDING_API_KEY不能为空，请在.env中配置")
        return v

    @field_validator("max_retry_times")
    @classmethod
    def check_retry_range(cls, v: int) -> int:
        if v <1 or v > 10:
            raise ValueError("重试次数必须在1-10之间")
        return v

# 第一次调用get_settings会创建settings对象，后面都是用缓存的对象
@lru_cache
def get_settings() -> Settings:
    s = Settings()
    # Langchain底层只去os.environ里查信息，统一在这里写入
    os.environ["LANGSMITH_TRACING"] = str(s.langsmith_tracing)
    os.environ["LANGSMITH_API_KEY"] = s.langsmith_api_key
    os.environ["LANGSMITH_PROJECT"] = s.langsmith_project
    return s


class _LazySettings:
    """导入时不触发校验；首次访问属性时才加载并 fail-fast。

    这样单元测试可以只 import 模块，不必提前准备完整 .env。
    """

    def __getattr__(self, item: str) -> Any:
        return getattr(get_settings(), item)


# 如果 .env里缺少任何一个必填项（比如忘了写 LLM_API_KEY），首次访问配置属性时会立刻报错并停止运行。
settings = _LazySettings()

"""
快速失败（Fail Fast）：与其等到调用 llm.invoke() 时收到 DeepSeek/OpenAI 返回的 401 Unauthorized 报错（日志难查），
不如在程序启动的瞬间就崩溃，并给出人类可读的中文提示。这能帮你节省大量排查时间。

防御性编程：你无法保证同事或部署人员在 .env 文件里填了什么。
加上这个校验，无论谁遗漏了配置，程序都不会带着“空钥匙”去请求 API，避免了无效的网络请求和资源浪费。
"""
