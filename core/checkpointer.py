"""统一 checkpointer 工厂：Postgres 时持久化会话，否则内存。

设计：
- 默认返回 InMemorySaver（测试/本地零成本，现有测试不受影响）
- DATABASE_URL 为 postgresql 时，由 main.py lifespan 调用 init_pg_checkpointer()
  完成建表并注入；未注入而直接调用 get_checkpointer() 会 fail-fast，
  避免静默降级为内存态导致"以为持久化了其实没有"
"""
import os

from langgraph.checkpoint.memory import MemorySaver

_pg_checkpointer = None


def get_checkpointer():
    """获取当前生效的 checkpointer（模块级单例）。

    输出：MemorySaver 或已注入的 AsyncPostgresSaver
    """
    if _pg_checkpointer is not None:
        return _pg_checkpointer
    url = os.getenv("DATABASE_URL", "")
    if url.startswith("postgresql"):
        raise RuntimeError(
            "DATABASE_URL 指向 Postgres，但 checkpointer 尚未初始化；"
            "请确认服务经 create_app() lifespan 启动（init_pg_checkpointer）"
        )
    return MemorySaver()


async def init_pg_checkpointer():
    """在 lifespan 中调用：建表并注入 PG checkpointer。"""
    global _pg_checkpointer
    if _pg_checkpointer is not None:
        return _pg_checkpointer
    url = os.getenv("DATABASE_URL", "")
    if not url.startswith("postgresql"):
        return None
    from langgraph.checkpoint.postgres import AsyncPostgresSaver

    checkpointer = AsyncPostgresSaver.from_conn_string(url)
    await checkpointer.setup()
    _pg_checkpointer = checkpointer
    return checkpointer
