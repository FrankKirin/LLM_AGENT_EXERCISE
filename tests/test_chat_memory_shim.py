"""P0-1 验收：chat_memory 适配层与 MemoryManager 共享同一 store。"""

from langchain.messages import HumanMessage

from capabilities.memory_manager import memory_manager as real_manager
from infra.chat_memory import memory_manager as shim_manager


async def test_single_store_shared():
    """适配层写入 → 真实管理器能读到（同一 store）。"""
    session_id = "shim_test_session"
    await shim_manager.add_HumanMessage(session_id, "用户消息")
    await shim_manager.add_AIMessage(session_id, "助手回复")

    history = real_manager.get_short_term(session_id)
    contents = [m.content for m in history.messages]
    assert contents == ["用户消息", "助手回复"]


async def test_reverse_direction_shared():
    """反向：真实管理器写入 → 适配层能读到。"""
    session_id = "shim_test_reverse"
    real_manager.add_to_short_term(session_id, HumanMessage(content="真实层写入"))

    contents = [m.content for m in shim_manager.get_history(session_id).messages]
    assert contents == ["真实层写入"]
