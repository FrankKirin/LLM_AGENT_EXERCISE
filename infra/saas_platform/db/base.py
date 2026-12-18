import os

from sqlalchemy.orm import DeclarativeBase, MappedAsDataclass


class DBSettings:
    """数据库配置：DATABASE_URL 环境变量驱动。

    缺省 SQLite（本地/测试零成本）；compose 部署注入
    postgresql://agent:agent@postgres:5432/agent——
    SQLAlchemy 方言自动切换（aiosqlite → asyncpg），租户表与
    checkpointer 共用同一 PG 实例。
    """

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "sqlite+aiosqlite:///./agent_store.db",
    )
    DB_ECHO: bool = False


db_settings = DBSettings()


class Base(MappedAsDataclass, DeclarativeBase):
    pass
