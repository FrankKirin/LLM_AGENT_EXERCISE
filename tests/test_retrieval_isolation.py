"""M2-P1 验收：检索级租户隔离（内存 Chroma，离线可验）。

从数据层（Tenant 行互不串读）升级到检索层：
- 向量检索：租户 A 写入的文档，租户 B 检索为空，租户 A 检索命中
- 长期记忆：租户 A 写入的记忆，租户 B 检索为空
- BM25：检索后过滤同样生效
- 中期摘要：key 带租户维度，B 看不到 A 的摘要
"""

import asyncio

import pytest
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage

from capabilities.memory_manager import MemoryManager
from rag.indexes.bm25 import build_bm25_retriever
from rag.retrieval.vector_retriever import KeywordRetriever, SemanticRetriever


class FakeEmb:
    """确定性假 embedding：同文本同向量，不同文本距离远，完全离线。"""

    def embed_query(self, text: str):
        import hashlib

        h = hashlib.sha256(text.encode()).digest()
        return [h[0] / 255 - 0.5, h[1] / 255 - 0.5, h[2] / 255 - 0.5]

    def embed_documents(self, texts):
        return [self.embed_query(t) for t in texts]


@pytest.fixture
def vector_store():
    return Chroma(collection_name="test_isolation", embedding_function=FakeEmb())


def _doc(text: str, tenant: str) -> Document:
    return Document(page_content=text, metadata={"tenant_id": tenant, "source": "kb"})


def test_semantic_retrieval_isolation(vector_store):
    """租户 A 的运价文档：B 检索为空，A 检索命中。"""
    A, B = "tenant_a", "tenant_b"
    vector_store.add_documents([
        _doc("上海到汉堡的海运费为每箱2000美元", A),
        _doc("深圳到洛杉矶的海运费为每箱1500美元", A),
        _doc("公司内部报销流程需要三级审批", B),
    ])

    retriever = SemanticRetriever(vector_store=vector_store)

    a_docs = retriever.search("海运费多少", tenant_id=A).results
    assert a_docs, "租户 A 应检索到自己的运价文档"
    assert all(d.document.metadata["tenant_id"] == A for d in a_docs)

    b_docs = retriever.search("海运费多少", tenant_id=B).results
    # 隔离的正确语义：B 的结果里不含 A 的文档（而非结果为空——B 有自己的文档可命中）
    leaked = [d for d in b_docs if d.document.metadata["tenant_id"] == A]
    assert leaked == [], "租户 B 不应检索到租户 A 的运价文档"


def test_keyword_retrieval_isolation(vector_store):
    """BM25 无原生 filter，检索后按 metadata 过滤同样隔离。"""
    A, B = "tenant_a", "tenant_b"
    docs = [
        _doc("滞期费 free detention 条款解释", A),
        _doc("员工考勤打卡制度说明", B),
    ]
    vector_store.add_documents(docs)
    retriever = KeywordRetriever(bm25_retriever=build_bm25_retriever(docs, top_k=5))

    a_docs = retriever.search("滞期费", tenant_id=A).results
    assert a_docs and all(d.document.metadata["tenant_id"] == A for d in a_docs)

    b_docs = retriever.search("滞期费", tenant_id=B).results
    leaked = [d for d in b_docs if d.document.metadata["tenant_id"] == A]
    assert leaked == [], "租户 B 不应检索到租户 A 的滞期费文档"


def test_long_term_memory_isolation():
    """长期记忆：写入携带 tenant_id，B 检索为空，A 检索命中。"""
    A, B = "tenant_a", "tenant_b"
    store = Chroma(collection_name="test_memory_isolation", embedding_function=FakeEmb())

    manager = MemoryManager()
    manager.long_term = store  # 注入内存实例，阻断真实向量库

    docs = [
        Document(page_content="用户偏好走FCA条款", metadata={"type": "long_term_memory", "tenant_id": A}),
        Document(page_content="用户偏好走CIF条款", metadata={"type": "long_term_memory", "tenant_id": B}),
    ]
    manager.add_long_term_memories(docs)

    a_memories = manager.retrieve_relevant_memories("贸易条款偏好", A)
    assert a_memories["long_term"] == ["用户偏好走FCA条款"]

    b_memories = manager.retrieve_relevant_memories("贸易条款偏好", B)
    assert b_memories["long_term"] == ["用户偏好走CIF条款"]


def test_medium_term_summary_isolation(monkeypatch):
    """中期摘要 key 带租户维度：B 的检索结果不含 A 的摘要内容。"""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock

    import capabilities.memory_manager as memory_module

    mock_llm = Mock()
    # 两次摘要调用（s1/A 与 s2/B）返回各自租户的内容
    mock_llm.ainvoke = AsyncMock(
        side_effect=[
            SimpleNamespace(content="A的会话摘要：讨论了Incoterms"),
            SimpleNamespace(content="B的会话摘要：讨论了报销流程"),
        ]
    )
    monkeypatch.setattr(memory_module, "llm", mock_llm)

    manager = MemoryManager()
    A, B = "tenant_a", "tenant_b"

    manager.add_to_short_term("s1", HumanMessage(content="A的用户问FOB和CIF区别"), A)
    manager.add_to_short_term("s1", AIMessage(content="A的助手回答Incoterms解释"), A)
    manager.add_to_short_term("s2", HumanMessage(content="B的用户问报销流程"), B)
    manager.add_to_short_term("s2", AIMessage(content="B的助手回答三级审批"), B)

    summary_a = asyncio.run(manager.generate_session_summary("s1", A))
    summary_b = asyncio.run(manager.generate_session_summary("s2", B))
    assert summary_a and summary_b  # 两租户摘要各自生成成功

    # B 的中期记忆只含自己的摘要，不含 A 的
    b_memories = manager.retrieve_relevant_memories("任意问题", B)
    assert b_memories["medium_term"], "B 应有自己的摘要"
    assert all("A的会话摘要" not in s for s in b_memories["medium_term"])

    a_memories = manager.retrieve_relevant_memories("任意问题", A)
    assert any("A的会话摘要" in s for s in a_memories["medium_term"])
    # 反向隔离：A 的记忆不含 B 的摘要
    assert all("B的会话摘要" not in s for s in a_memories["medium_term"])
