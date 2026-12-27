from dotenv import load_dotenv

# 必须在导入 core.* 之前加载 .env，否则配置会先被读取
load_dotenv()

import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from apps.api.agent_router import router as agent_react_router
from apps.api.agentic_rag_router import router as agentic_rag_router
from apps.api.chat_router import router as chat_router
from apps.api.chat_router import v1_router as v1_chat_router
from apps.api.graph_agent_router import router as graph_agent_router
from apps.api.kb_router import router as kb_router
from apps.api.multi_agent_router import router as multi_agent_router
from apps.api.rag_router import router as rag_router
from apps.api.tool_router import router as tool_router
from infra.checkpointer import init_pg_checkpointer
from infra.health_check import router as health_router
from infra.logger import logger
from infra.metrics import MetricsMiddleware, get_metrics_response
from infra.middleware.tenant_middleware import TenantResolutionMiddleware
from infra.saas_platform.api import router as saas_router
from db_init import init_tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时初始化：业务表（SQLite/PG 同链路，create_all 幂等）+ PG checkpointer。

    init_tables 建表自愈——消除"手动跑 db_init.py"依赖（token 入库失败
    根因：agent_store.db 空文件 + 启动不建表）。
    """
    await init_tables()
    if os.getenv("DATABASE_URL", "").startswith("postgresql"):
        await init_pg_checkpointer()
        logger.info("Postgres checkpointer 初始化完成")
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="LLM Agent Exercise API", lifespan=lifespan)

    app.add_middleware(MetricsMiddleware)
    # 租户解析最先执行：tenant_id 就绪是后续配额/记忆/检索的前提
    app.add_middleware(TenantResolutionMiddleware)

    for router in (
        health_router,
        chat_router,
        v1_chat_router,
        tool_router,
        rag_router,
        agent_react_router,
        graph_agent_router,
        kb_router,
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
            content={"code": 500, "data": None, "message": f"服务内部错误: {exc}"},
        )

    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
