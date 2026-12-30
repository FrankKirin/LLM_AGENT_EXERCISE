# M0 地基改造清单（可勾选）

> 项目：企业知识库智能助手（面试作品集）
> 阶段：M0 — 只修地基，不接业务链路
> 范围：语法、配置、指标、应用装配、SSE、测试基线
> 不包含：RAG 接入主链路、统一记忆、`/v1` API、前端、部署（这些属于 M1+）

## 使用说明

- 按 **Step 0 → Step 7** 顺序执行，每完成一项勾掉一项。
- 每完成一个 Step 跑一次该 Step 的「验收」，通过后再进入下一步。
- 建议每个 Step 单独 commit，消息格式见每节末尾。
- 本文档中的行号以当前仓库状态为准，改动后行号会漂移，以代码内容为准。

## M0 完成定义（DoD）

全部满足才算 M0 完成：

- [x] 全仓库 `ast.parse` 无语法错误
- [x] `uv run pytest -q` 全绿，且不访问真实 LLM / Embedding
- [x] `uv run uvicorn main:app` 能正常启动
- [x] `/health`、`/ready`、`/metrics` 三个端点可用
- [x] `core.metrics` 模块/包冲突消失，只有一个导入路径
- [x] `rag/` 包可 import，工厂能构造出 `RetrievalService`
- [x] 没有 `.env` 时，单测仍可运行（通过 conftest 注入假配置）
- [x] 本次改动文件 `ruff check` 干净（全仓库历史问题不在 M0 范围）

## 执行记录（2026-12-06）

- 状态：**Step 0–7 已完成**；Step 8（Docker）按计划未执行。
- 验证结果：
  - `AST OK`（全仓库）
  - `16 passed, 1 skipped`
  - 改动文件 `ruff check` 全部通过
  - `uvicorn` 启动成功，`/health` 200、`/ready` 200、`/metrics` 200
  - OpenAPI 共 14 个路径，无重复路由
- 提交状态：改动尚未 commit，等待确认。

### 执行中新增的修复（原清单未覆盖）

- [x] `examples/rag/rag_service.py` 空函数体补 `raise NotImplementedError`（重命名 `demo → examples` 后引入的语法错误）
- [x] `examples/rag/query_understanding.py`：`build_metadata_filter` 循环里漏了 `conditions.append(...)`，导致永远返回 `None`
- [x] `pyproject.toml` 增加 `testpaths = ["tests"]`，避免把 `scripts/`、`core/eval/ab_test.py` 当成测试收集
- [x] `api/tool_router.py`：移除未使用的 `client` import；assistant 的 `tool_calls` 消息只追加一次
- [x] `tests/tenant/test_tool_market.py`：适配 `build_dynamic_tool` 的新签名（JSON Schema + `ToolContext` + `await`）
- [x] `tests/tenant/test_plugins_loader.py`：改用真实插件 `FetchWeather`，修正无效的模块路径
- [x] `tests/tenant/test_plugins_model.py`：`TenantPluginRel.tenant_id` 改用 `uuid4()`
- [x] `tests/config_test.py` 重命名为 `tests/test_config.py`，fixture 统一移到 `conftest.py`
- [x] `uv sync --frozen` 补齐 `aiosqlite` 等开发依赖（原 `.venv` 缺失）

### 已知遗留（不属于 M0）

- `ruff check .` 全仓库仍有约 355 个历史问题，主要在 `examples/`、`scripts/`、旧 `core/` 模块；M0 只保证改动文件干净。
- `SADeprecationWarning`：`core/saas_platform/models/tenant.py` 的 `mapped_column(default=uuid4, init=False)` 写法在未来 SQLAlchemy 版本会报错，M1 统一模型时处理。
- `@app.on_event` / lifespan 尚未引入，配置 fail-fast 目前靠首次访问触发。

---

## Step 0：建立基线

改动前先记录当前状态，方便对比和回滚。

- [x] 记录当前分支与 commit：`git rev-parse --short HEAD`
- [x] 跑一次语法检查，保存输出（预期有 3 个错误）
- [x] 跑一次 `uv run pytest -q`，保存失败列表（预期多项失败/收集错误）
- [x] 跑一次 `uv run ruff check .`，保存输出
- [x] 确认 `git status` 干净，或有明确的未提交改动清单

基线命令：

```bash
git rev-parse --short HEAD
uv run python - <<'PY'
import ast, pathlib
bad = []
for p in pathlib.Path('.').rglob('*.py'):
    if '.venv' in p.parts:
        continue
    try:
        ast.parse(p.read_text(encoding='utf-8'))
    except SyntaxError as e:
        bad.append(f"{p}:{e.lineno}: {e.msg}")
print("\n".join(bad) or "OK")
PY
uv run pytest -q || true
uv run ruff check . || true
git status --short
```

**验收**：已保存基线输出，知道要修哪些失败项。

---

## Step 1：语法修复（3 个文件）

### 1.1 `rag/indexes/bm25.py`

- [x] 第 8 行函数定义补冒号

```python
# before
def build_bm25_retriever(documents: Sequence[Document], top_k:int=4) -> BM25Retriever

# after
def build_bm25_retriever(documents: Sequence[Document], top_k:int=4) -> BM25Retriever:
```

### 1.2 `core/metrics.py`

> 该文件最终会在 Step 4 被删除。如果希望先让语法检查通过，可临时补逗号；否则直接跳到 Step 4。

- [x] （可选）第 44 行 `["model"]` 后补逗号

```python
LLM_LATENCY = Histogram(
    "agent_llm_duration_seconds", "LLM调用延迟(秒)",
    ["model"],          # ← 补逗号
    buckets=(0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0)
)
```

### 1.3 `rag/rag_factory.py`

- [x] 整个文件重写，修复未定义变量、缺失逗号、参数不匹配

```python
from collections.abc import Sequence

from langchain_core.documents import Document

from rag.indexes.bm25 import build_bm25_retriever
from rag.retrieval.service import RetrievalService
from rag.retrieval.vector_retriever import (
    HybridRetriever,
    KeywordRetriever,
    MMRRetriever,
    SemanticRetriever,
)
from rag.tools.retrieval_tools import build_retrieval_tools as create_retrieval_tools
from core.rag_vector_store import get_vector_store


def _load_all_documents() -> list[Document]:
    data = get_vector_store().get(include=["documents", "metadatas"])
    return [
        Document(page_content=content, metadata=metadata or {})
        for content, metadata in zip(data["documents"], data["metadatas"])
    ]


def build_retrieval_service(
    documents: Sequence[Document] | None = None,
) -> RetrievalService:
    store = get_vector_store()
    semantic = SemanticRetriever(vector_store=store)
    mmr = MMRRetriever(vector_store=store)

    docs = list(documents) if documents else _load_all_documents()
    keyword = hybrid = None
    if docs:
        keyword = KeywordRetriever(bm25_retriever=build_bm25_retriever(docs))
        hybrid = HybridRetriever(semantic, keyword)

    return RetrievalService(
        semantic_retriever=semantic,
        keyword_retriever=keyword,
        hybrid_retriever=hybrid,
        mmr_retriever=mmr,
    )


def build_retrieval_tools():
    return create_retrieval_tools(build_retrieval_service())
```

- [x] 决定：`rag/` 的向量库复用 `core/rag_vector_store.py`
- [x] `rag/vectorstore/chroma.py` 文件头加注释：`# DEPRECATED: use core.rag_vector_store`（暂不删除）

**验收**：

```bash
uv run python -c "import rag.rag_factory"
uv run python -c "from rag.rag_factory import build_retrieval_service; print('ok')"
```

**Commit 建议**：`fix(rag): repair factory and bm25 syntax errors`

---

## Step 2：修复 `rag/` 的 4 个隐藏 bug

### 2.1 `rag/retrieval/service.py` — Enum 尾逗号

- [x] 去掉 4 个枚举值的尾逗号（尾逗号会让值变成 tuple）

```python
class RetrievalStrategy(str, Enum):
    SEMANTIC = "semantic"
    KEYWORD = "keyword"
    HYBRID = "hybrid"
    MMR = "mmr"
```

### 2.2 `rag/retrieval/service.py` — 允许未配置的检索器

- [x] 构造函数参数改成可选，过滤掉 `None`
- [x] `search` 报错时列出可用策略

```python
def __init__(
    self,
    semantic_retriever: BaseRetriever | None = None,
    keyword_retriever: BaseRetriever | None = None,
    hybrid_retriever: BaseRetriever | None = None,
    mmr_retriever: BaseRetriever | None = None,
):
    candidates = {
        RetrievalStrategy.SEMANTIC: semantic_retriever,
        RetrievalStrategy.KEYWORD: keyword_retriever,
        RetrievalStrategy.HYBRID: hybrid_retriever,
        RetrievalStrategy.MMR: mmr_retriever,
    }
    self._retrievers = {k: v for k, v in candidates.items() if v is not None}
```

```python
if retriever is None:
    available = [s.value for s in self._retrievers]
    raise ValueError(f"未配置检索策略: {strategy}, 可用: {available}")
```

### 2.3 `rag/retrieval/vector_retriever.py` — Hybrid 拼写错误

- [x] `self.key_word_retriever` → `self.keyword_retriever`
- [x] `strategy="hybird"` → `strategy="hybrid"`

```python
# before
keyword_result = self.key_word_retriever.search(query, top_k=top_k)
return RetrievalResponse(query=query, strategy="hybird", results=merged)

# after
keyword_result = self.keyword_retriever.search(query, top_k=top_k)
return RetrievalResponse(query=query, strategy="hybrid", results=merged)
```

### 2.4 `rag/retrieval/vector_retriever.py` — `KeywordRetriever.search` 补 `**kwargs`

- [x] 签名补齐，避免 `RetrievalService` 透传参数时报错

```python
def search(
    self,
    query: str,
    top_k: int = 5,
    **kwargs,
) -> RetrievalResponse:
```

**验收**：

```bash
uv run python - <<'PY'
from rag.retrieval.service import RetrievalService, RetrievalStrategy
svc = RetrievalService()
try:
    svc.search("x", RetrievalStrategy.SEMANTIC)
except ValueError as e:
    print("ok:", e)
print([s.value for s in RetrievalStrategy])
PY
```

**Commit 建议**：`fix(rag): correct strategy enum and hybrid retriever wiring`

---

## Step 3：配置与密钥

### 3.1 `core/llm_client.py` — 修复 SecretStr 导致的 401

- [x] `api_key = str(settings.llm_api_key)` 改为 `.get_secret_value()`

> 已实测：`str(SecretStr("sk-real-key"))` 返回 `'**********'`，会导致真实请求 401。

```python
# before
client = OpenAI(
    base_url=settings.llm_base_url,
    api_key=str(settings.llm_api_key),
    timeout=settings.llm_timeout,
)

# after
from functools import lru_cache

@lru_cache
def get_client() -> OpenAI:
    return OpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key.get_secret_value(),
        timeout=settings.llm_timeout,
    )
```

- [x] 两个 LLM 函数改用 `get_client().chat.completions.create(...)`
- [x] 删除模块顶层 `client = OpenAI(...)`

### 3.2 `core/config.py` — 改成惰性加载

- [x] 删除文件末尾的 `settings = get_settings()`
- [x] 删除模块顶层的三行 `os.environ["LANGSMITH_*"] = ...`
- [x] 把环境变量写入移到 `get_settings()` 内部
- [x] 新增 `_LazySettings` 代理，保持 `from core.config import settings` 兼容

```python
from typing import Any

@lru_cache
def get_settings() -> Settings:
    s = Settings()
    # LangChain 只认 os.environ，统一在这里写
    os.environ["LANGSMITH_TRACING"] = str(s.langsmith_tracing)
    os.environ["LANGSMITH_API_KEY"] = s.langsmith_api_key
    os.environ["LANGSMITH_PROJECT"] = s.langsmith_project
    return s


class _LazySettings:
    """导入时不触发校验；首次访问属性时才加载并 fail-fast。"""

    def __getattr__(self, item: str) -> Any:
        return getattr(get_settings(), item)


settings = _LazySettings()
```

- [x] （可选）加类型提示，保留 IDE 补全：

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.config import Settings as _Settings
    settings: _Settings
```

**验收**：

```bash
# 没有 .env 也不应报错
env -u LLM_API_KEY -u EMBEDDING_API_KEY uv run python -c "import core.config; print('config import ok')"
# 带假配置时能正常取属性
LLM_BASE_URL=http://127.0.0.1:9/v1 LLM_API_KEY=test EMBEDDING_API_KEY=test \
  uv run python -c "from core.config import settings; print(settings.service_name)"
```

**Commit 建议**：`fix(config): lazy settings and correct secret key usage`

---

## Step 4：合并 `core/metrics` 冲突

现状：`core/metrics.py`（有语法错误的文件）遮蔽 `core/metrics/metrics.py`，且包内没有 `__init__.py`。

### 4.1 迁移独有指标

- [x] 把 `core/metrics.py` 中独有的指标追加到 `core/metrics/metrics.py`

```python
AGENT_LLM_CALLS = Counter(
    "agent_llm_calls_total", "LLM调用总数", ["model", "status"]
)
AGENT_LLM_TOKENS = Counter(
    "agent_llm_tokens_total", "LLM Token消耗", ["model", "token_type"]
)
AGENT_LLM_DURATION = Histogram(
    "agent_llm_duration_seconds", "LLM调用延迟(秒)", ["model"],
    buckets=[0.5, 1, 2, 5, 10, 30, 60],
)
AGENT_TOOL_CALLS = Counter(
    "agent_tool_calls_total", "工具调用总数", ["tool_name", "status"]
)
AGENT_ERRORS = Counter(
    "agent_errors_total", "错误总数", ["error_type", "endpoint"]
)
AGENT_ITERATION_COUNT = Histogram(
    "agent_iterations", "Agent迭代轮次", ["agent_type"],
    buckets=[1, 2, 3, 5, 8, 10],
)
```

### 4.2 新建 `core/metrics/__init__.py`

- [x] 新建文件，包含中间件、`/metrics` 响应、手动埋点函数

```python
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
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def record_llm_call(model: str, duration: float, status: str = "success",
                    prompt_tokens: int = 0, completion_tokens: int = 0):
    AGENT_LLM_CALLS.labels(model=model, status=status).inc()
    AGENT_LLM_DURATION.labels(model=model).observe(duration)
    if prompt_tokens:
        AGENT_LLM_TOKENS.labels(model=model, token_type="prompt").inc(prompt_tokens)
    if completion_tokens:
        AGENT_LLM_TOKENS.labels(model=model, token_type="completion").inc(completion_tokens)


def record_tool_call(tool_name: str, status: str = "success"):
    AGENT_TOOL_CALLS.labels(tool_name=tool_name, status=status).inc()


def record_agent_iteration(agent_type: str, iterations: int):
    AGENT_ITERATION_COUNT.labels(agent_type=agent_type).observe(iterations)
```

### 4.3 删除旧文件

- [x] 删除 `core/metrics.py`
- [x] 确认仓库内无 `from core.metrics import ...` 的旧引用（当前无）

**验收**：

```bash
uv run python - <<'PY'
import core.metrics as m
print(m.__file__)
print(hasattr(m, "MetricsMiddleware"), hasattr(m, "get_metrics_response"))
PY
```

预期输出指向 `core/metrics/__init__.py`，两个 `True`。

**Commit 建议**：`refactor(metrics): merge module into package`

---

## Step 5：重写 `main.py` 应用装配

### 5.1 修装配问题

- [x] `load_dotenv()` 移到所有 `core.*` import 之前
- [x] 删除重复的 `from api.chat_router import router as agent_router`
- [x] 删除未使用的 import（如 `llm_chat_with_tools`）
- [x] 注册 `health_router`（否则 Dockerfile 的 `/health` 必失败）
- [x] 注册 `graph_agent_router`
- [x] 注册 `agentic_rag_router`
- [x] 抽出 `create_app()`
- [x] 加 `MetricsMiddleware`
- [x] 加 `/metrics` 端点
- [x] 保留全局异常处理器

目标代码：

```python
from dotenv import load_dotenv

load_dotenv()  # 必须在导入 core.* 之前

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api.agent_router import router as agent_react_router
from api.agentic_rag_router import router as agentic_rag_router
from api.chat_router import router as chat_router
from api.graph_agent_router import router as graph_agent_router
from api.multi_agent_router import router as multi_agent_router
from api.rag_router import router as rag_router
from api.tool_router import router as tool_router
from core.health_check import router as health_router
from core.logger import logger
from core.metrics import MetricsMiddleware, get_metrics_response
from core.saas_platform.api import router as saas_router


def create_app() -> FastAPI:
    app = FastAPI(title="LLM Agent Exercise API")

    app.add_middleware(MetricsMiddleware)

    for router in (
        health_router,
        chat_router,
        tool_router,
        rag_router,
        agent_react_router,
        graph_agent_router,
        agentic_rag_router,
        multi_agent_router,
        saas_router,
    ):
        app.include_router(router)

    @app.get("/metrics", include_in_schema=False)
    async def metrics():
        return get_metrics_response()

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error("全局未捕获异常", url=str(request.url), error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"code": 500, "msg": f"服务内部错误: {exc}"},
        )

    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
```

### 5.2 修 `core/health_check.py`

- [x] 修字符串插值 bug

```python
# before
checks["memory"] = f"warning (mem_percent)%"
# after
checks["memory"] = f"warning ({mem_percent}%)"
```

**验收**：

```bash
# 需要 .env
uv run uvicorn main:app --port 8000 &
sleep 2
curl -s localhost:8000/health | head
curl -s localhost:8000/ready | head
curl -s localhost:8000/metrics | head -20
curl -s localhost:8000/openapi.json | uv run python -c "import sys,json; print(len(json.load(sys.stdin)['paths']))"
kill %1
```

**Commit 建议**：`refactor(app): add create_app and register missing routers`

---

## Step 6：修 SSE 与路由 bug

### 6.1 `api/chat_router.py`

- [x] `[DONE]` 移出 `for` 循环，只在流结束时发送一次
- [x] 先判断 `chunk.choices` 再访问 `[0]`，避免 usage-only chunk 越界
- [x] 错误改成标准 SSE `event: error`
- [x] 删除无用的 `total_tokens` 变量

```python
import json


def stream_generator(messages):
    try:
        for chunk in llm_stream_chat(messages):
            # usage-only 的最后一个 chunk，choices 是空数组
            if chunk.choices and chunk.choices[0].delta.content:
                yield f"data: {chunk.choices[0].delta.content}\n\n"
            if chunk.usage:
                yield "event: usage\ndata: " + json.dumps(
                    {"total_tokens": chunk.usage.total_tokens},
                    ensure_ascii=False,
                ) + "\n\n"

        yield "data: [DONE]\n\n"
    except Exception as e:
        logger.error("流式输出异常", error=str(e))
        yield "event: error\ndata: " + json.dumps(
            {"message": str(e)}, ensure_ascii=False
        ) + "\n\n"
```

### 6.2 `api/rag_router.py`

- [x] HumanMessage 写入 `req.query`，不是 `answer`
- [x] 删除未使用的 `chat_rag_chain` import

```python
# before
await memory_manager.add_HumanMessage(req.session_id, answer)
# after
await memory_manager.add_HumanMessage(req.session_id, req.query)
```

### 6.3 `api/tool_router.py`（P1）

- [x] 成功分支统一返回 `{"code": 0, "data": {"reply": answer}}`
- [x] 无工具调用分支也统一返回

> M0 只统一格式，不改业务逻辑。

**验收**：

```bash
uv run pytest -q tests/test_chat_stream.py
```

**Commit 建议**：`fix(api): correct SSE termination and rag memory write`

---

## Step 7：测试基线

### 7.1 新建 `tests/conftest.py`

- [x] 新建文件，在 import 任何 `core.*` 之前注入假环境变量
- [x] 注册 `integration`、`llm` marker
- [x] 提供内存 SQLite 的 `async_session` fixture
- [x] 提供 `client` fixture

```python
import os

os.environ.setdefault("ENV", "development")
os.environ.setdefault("LLM_BASE_URL", "http://127.0.0.1:9/v1")
os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ.setdefault("EMBEDDING_API_KEY", "test-key")

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import core.saas_platform.models.plugin  # noqa: F401  注册表结构
import core.saas_platform.models.tenant  # noqa: F401
from core.saas_platform.db.base import Base


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: 需要真实外部服务")
    config.addinivalue_line("markers", "llm: 需要真实 LLM")


@pytest_asyncio.fixture
async def async_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from main import create_app

    with TestClient(create_app()) as c:
        yield c
```

### 7.2 修 `tests/test_tenant_isolation.py`

- [x] 修正 import 路径（`models.tenant.tenant` 不存在）
- [x] 改用 `async_session` fixture，不连真实 SQLite

```python
from core.saas_platform.models.tenant import Tenant

async def test_two_tenant_separate(async_session):
    db = async_session
    ...
```

### 7.3 修 `tests/rag_demo/test_query_policy.py`

- [x] 改成包内导入

```python
from demo.rag.query_understanding import (
    QuerySlots,
    build_metadata_filter,
    get_missing_required_slots,
)
```

### 7.4 修 `tests/test_memory_manager.py`

- [x] 补 `import pytest`
- [x] 补 `import core.memory_manager as memory_module`
- [x] 新增 `manager` fixture
- [x] 第二个测试中 mock `manager.long_term`，阻断真实 embedding 写入

```python
import pytest

import core.memory_manager as memory_module
from core.memory_manager import MemoryManager


@pytest.fixture
def manager():
    return MemoryManager("user_1")
```

```python
    monkeypatch.setattr(memory_module, "llm", mock_llm)
    manager.long_term = Mock()   # 阻断真实 embedding 写入
```

### 7.5 处理 `tests/test_vector_store.py`

- [x] 该文件目前没有测试函数，只有 `__main__` 脚本
- [x] 加 `pytestmark = pytest.mark.integration`，避免被当作单元测试

```python
import pytest

pytestmark = pytest.mark.integration
```

> 真正的检索测试在 M1 用 fake embedding 重写。

### 7.6 补 `tests/test_chat_stream.py`

- [x] 文件当前为空，补一个验证 `[DONE]` 只出现一次的用例

```python
from types import SimpleNamespace


def _chunk(content=None, usage=None):
    choices = [] if content is None else [
        SimpleNamespace(delta=SimpleNamespace(content=content))
    ]
    return SimpleNamespace(choices=choices, usage=usage)


def test_stream_done_only_once(client, monkeypatch):
    def fake_stream(messages):
        yield _chunk("你")
        yield _chunk("好")
        yield _chunk(None, SimpleNamespace(total_tokens=3))

    monkeypatch.setattr("api.chat_router.llm_stream_chat", fake_stream)

    with client.stream(
        "POST", "/chat/stream", json={"messages": [{"role": "user", "content": "hi"}]}
    ) as resp:
        body = "".join(resp.iter_text())

    assert body.count("[DONE]") == 1
    assert "你" in body and "好" in body
```

### 7.7 整理 `tests/config_test.py`

- [x] 重命名为 `tests/test_config.py`
- [x] fixture 已移到 conftest 后，删除文件内重复的 `async_session`
- [x] 只保留配置相关断言

**验收**：

```bash
uv run pytest -q
uv run pytest -q -m "not integration"
uv run ruff check .
```

预期：全部通过；至少包含 `test_short_term_memory`、`test_extract_memory`、`test_stream_done_only_once`、租户隔离、插件测试。

**Commit 建议**：`test: add conftest and repair broken test suite`

---

## Step 8（可选）：Dockerfile 修正

> 不影响本地 M0，可放到 M4。若 M0 想连容器验证，一并处理。

- [ ] `Dockerfile`：`WORKDIR ${APP_HOME}}` → `WORKDIR ${APP_HOME}`
- [ ] `Dockerfile`：`UV_PROJECT_ENVIROMENT` → `UV_PROJECT_ENVIRONMENT`
- [ ] `docker-compose.yml`：`./chroma_db` 与代码实际路径 `core/chroma_db` 不一致，统一
- [ ] `deploy/prometheus/prometheus.yml` 不存在，补齐或移除 compose 中的 prometheus 服务
- [ ] 新增 `.env.example`（README 已引用但文件不存在）

**验收**：

```bash
docker compose config
docker compose up --build -d
curl -s localhost:8000/health
docker compose down
```

**Commit 建议**：`chore(docker): fix workdir and compose mounts`

---

## 最终验收命令

全部 Step 完成后执行：

```bash
# 1. 语法
uv run python - <<'PY'
import ast, pathlib
bad = []
for p in pathlib.Path('.').rglob('*.py'):
    if '.venv' in p.parts:
        continue
    try:
        ast.parse(p.read_text(encoding='utf-8'))
    except SyntaxError as e:
        bad.append(f"{p}:{e.lineno}: {e.msg}")
print("\n".join(bad) or "OK")
PY

# 2. 单测
uv run pytest -q

# 3. 静态检查
uv run ruff check .

# 4. 启动与端点
uv run uvicorn main:app --port 8000
# 另开终端：
curl -s localhost:8000/health
curl -s localhost:8000/ready
curl -s localhost:8000/metrics | head -20
```

预期结果：

- 语法检查输出 `OK`
- pytest 全绿
- `/health` 返回 `status: healthy`
- `/metrics` 能看到 `agent_http_requests_total`

---

## 风险与注意点

- [ ] `settings` 改成代理对象后，确认没有 `isinstance(settings, Settings)` 的用法（当前无）
- [ ] 删除 `core/metrics.py` 前，确认无 import 引用（当前无）
- [ ] `rag_factory` 每次读全量文档建 BM25，数据量大时慢；M1 加缓存
- [ ] `conftest` 的假 key 只用于单测；集成测试用 `@pytest.mark.integration` 显式开启
- [ ] `load_dotenv()` 必须在所有 `core.*` import 之前
- [ ] M0 不重构 `core/rag_chain.py`、`core/memory_manager.py`，M1 再接主链路

---

## M0 明确不做

- [ ] 把 RAG 接到 `/v1/chat`（M1）
- [ ] 统一 `core/chat_memory` 和 `core/memory_manager`（M1）
- [ ] 设计新的 SSE `ChatEvent` 协议（M1）
- [ ] 改动 `demo/`、`scripts/`、`interview/`
- [ ] 重写 `rag/vectorstore/chroma.py`（只标 deprecated）
- [ ] 做前端、拆分微服务、上 K8s

---

## 执行记录（执行时填写）

| 日期 | Step | Commit | 验证结果 | 备注 |
|---|---|---|---|---|
| 2026-12-06 | Step 0–7 | 未提交 | 16 passed / 1 skipped；AST OK；端点 200 | 见上方「执行中新增的修复」 |
|  | Step 8 | — | 未执行 | Docker 为可选项，随 M4 处理 |
|  |  |  |  |  |
