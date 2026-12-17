"""M2-P0 验收：租户上下文与解析中间件（离线可验，DB 用 monkeypatch 隔离）。"""

import pytest
from starlette.testclient import TestClient

from infra import tenant_context


def test_tenant_context_roundtrip():
    tenant_context.set_tenant_context("tenant-a-id")
    assert tenant_context.get_tenant_id() == "tenant-a-id"
    tenant_context.clear_tenant_context()
    assert tenant_context.get_tenant_id() is None


def test_tenant_context_isolated_between_tasks():
    """并发隔离：两个"请求"各持各的 tenant，互不串。"""
    import asyncio

    async def task_a():
        tenant_context.set_tenant_context("tenant-a")

    async def task_b():
        tenant_context.set_tenant_context("tenant-b")

    async def main():
        await asyncio.gather(task_a(), task_b())
        # gather 完成后主上下文未被子任务污染
        return tenant_context.get_tenant_id()

    assert asyncio.run(main()) is None


class _FakeTenant:
    id = "tenant-b-id"


@pytest.fixture
def client(monkeypatch):
    from main import create_app

    async def fake_verify(api_key, db):
        if api_key == "key-b-001":
            return _FakeTenant()
        raise ValueError("invalid")

    monkeypatch.setattr(
        "infra.middleware.tenant_middleware.verify_tenant", fake_verify
    )

    app = create_app()

    @app.get("/probe-tenant")
    async def probe_tenant():
        from infra.tenant_context import get_tenant_id

        return {"tenant_id": get_tenant_id()}

    with TestClient(app) as c:
        yield c


def test_middleware_sets_tenant_for_valid_key(client):
    """有效 Key：下游业务层 get_tenant_id() 拿到租户（中间件写入 contextvars）。"""
    resp = client.get("/probe-tenant", headers={"X-Tenant-Api-Key": "key-b-001"})
    assert resp.status_code == 200
    assert resp.json()["tenant_id"] == "tenant-b-id"


def test_middleware_rejects_invalid_key(client):
    """无效 Key：401 统一包络短路，不进业务层。"""
    resp = client.get("/probe-tenant", headers={"X-Tenant-Api-Key": "bad-key"})
    assert resp.status_code == 401
    body = resp.json()
    assert body["code"] == 401
    assert body["data"] is None
    assert "租户密钥无效" in body["message"]


def test_middleware_passes_through_without_key(client):
    """无 Key：基础设施路由放行，tenant_id 为 None。"""
    resp = client.get("/probe-tenant")
    assert resp.status_code == 200
    assert resp.json()["tenant_id"] is None
