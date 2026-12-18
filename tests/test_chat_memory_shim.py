"""P0-1 验收：chat_memory 适配层与 MemoryManager 共享同一 store。

M2-P1 后适配层要求请求带租户上下文（contextvars），
用例先 set_tenant_context 再验证共享 store。
"""

import pytest
from langchain.messages import HumanMessage

from capabilities.memory_manager import memory_manager as real_manager
from infra.tenant_context import clear_tenant_context, set_tenant_context


@pytest.fixture(autouse=True)
def tenant_ctx():
    set_tenant_context("tenant_shim_test")
    yield
    clear_tenant_context()


async def test_single_store_shared():
    """适配层写入 → 真实管理器能读到（同一 store）。"""
    from infra.chat_memory import memory_manager as shim_manager

    session_id = "shim_test_session"
    await shim_manager.add_HumanMessage(session_id, "用户消息")
    await shim_manager.add_AIMessage(session_id, "助手回复")

    history = real_manager.get_short_term(session_id, "tenant_shim_test")
    contents = [m.content for m in history.messages]
    assert contents == ["用户消息", "助手回复"]


async def test_reverse_direction_shared():
    """反向：真实管理器写入 → 适配层能读到。"""
    from infra.chat_memory import memory_manager as shim_manager

    session_id = "shim_test_reverse"
    real_manager.add_to_short_term(session_id, HumanMessage(content="真实层写入"), "tenant_shim_test")

    contents = [m.content for m in shim_manager.get_history(session_id).messages]
    assert contents == ["真实层写入"]


async def test_shim_fails_fast_without_tenant():
    """无租户上下文：fail-fast 报错，不静默用 None（None 会让检索过滤失效）。"""
    from infra.chat_memory import memory_manager as shim_manager

    clear_tenant_context()
    with pytest.raises(ValueError, match="无租户上下文"):
        await shim_manager.add_HumanMessage("s1", "msg")
