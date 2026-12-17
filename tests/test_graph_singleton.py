"""P0-3 验收：图构建单例身份（构建不调 LLM，离线可验）。"""

from domain.agentic_rag import get_agentic_rag_graph
from domain.human_loop import get_human_loop_graph
from domain.multi_agent import get_multi_agent_graph


def test_agentic_rag_graph_singleton():
    assert get_agentic_rag_graph() is get_agentic_rag_graph()


def test_multi_agent_graph_singleton():
    assert get_multi_agent_graph() is get_multi_agent_graph()


def test_human_loop_graph_singleton():
    assert get_human_loop_graph() is get_human_loop_graph()


def test_checkpointer_is_memory_by_default(monkeypatch):
    """无 DATABASE_URL 时回退 InMemorySaver（测试零成本）。"""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from infra import checkpointer

    checkpointer._pg_checkpointer = None  # 重置注入态
    cp = checkpointer.get_checkpointer()
    assert type(cp).__name__ == "InMemorySaver"
