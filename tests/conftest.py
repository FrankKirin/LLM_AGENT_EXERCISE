import os

# 必须在导入 core.* 之前注入测试配置，避免依赖真实 .env
os.environ["ENV"] = "development"
os.environ["LLM_BASE_URL"] = "http://127.0.0.1:9/v1"
os.environ["LLM_API_KEY"] = "test-key"
os.environ["EMBEDDING_API_KEY"] = "test-key"

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import infra.saas_platform.models.plugin
import infra.saas_platform.models.tenant  # noqa: F401
from infra.saas_platform.db.base import Base


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: 需要真实外部服务")
    config.addinivalue_line("markers", "llm: 需要真实 LLM")


@pytest_asyncio.fixture
async def async_session():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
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

    with TestClient(create_app()) as test_client:
        yield test_client
