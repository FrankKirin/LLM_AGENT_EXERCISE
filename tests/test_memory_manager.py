from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain.messages import HumanMessage

import capabilities.memory_manager as memory_module
from capabilities.memory_manager import MemoryManager


@pytest.fixture
def manager():
    return MemoryManager()


# 测试短期记忆可存可取
def test_short_term_memory(manager):
    manager.add_to_short_term(
        "session_1",
        HumanMessage(content="你好"),
        "tenant_1",
    )

    messages = manager.get_short_term("session_1", "tenant_1").messages

    assert len(messages) == 1
    assert messages[0].content == "你好"


@pytest.mark.asyncio
async def test_extract_memory(monkeypatch, manager):
    for i in range(4):
        manager.add_to_short_term(
            "s1",
            HumanMessage(content=f"消息{i}"),
            "tenant_1",
        )

    mock_llm = Mock()
    mock_llm.ainvoke = AsyncMock(
        return_value=SimpleNamespace(content='["用户喜欢Python"]')
    )

    monkeypatch.setattr(memory_module, "llm", mock_llm)
    manager.long_term = Mock()  # 阻断真实 embedding 写入

    result = await manager.extract_long_term_memories("s1", "tenant_1")

    assert result == ["用户喜欢Python"]
    manager.long_term.add_documents.assert_called_once()
