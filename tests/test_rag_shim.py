"""P0-2 验收：rag_vector_store shim 转发与 agentic_rag 格式契约（离线可验）。"""

from langchain_core.documents import Document

from rag.schemas.retrieval import RetrievalResponse, RetrievalResult


def test_adapter_returns_documents():
    """_RetrieverAdapter 把 RetrievalResponse 还原为 list[Document]。"""
    from capabilities.rag_vector_store import _RetrieverAdapter

    response = RetrievalResponse(
        query="q",
        strategy="semantic",
        results=[
            RetrievalResult(
                document=Document(page_content="内容A", metadata={"source": "doc.pdf"}),
                rank=1,
                strategy="semantic",
            )
        ],
    )
    adapter = _RetrieverAdapter(lambda query, top_k: response)
    docs = adapter.invoke("q")
    assert len(docs) == 1
    assert docs[0].page_content == "内容A"
    assert docs[0].metadata == {"source": "doc.pdf"}


def test_format_search_results_preserves_contract():
    """agentic_rag 的适配器输出与旧契约完全一致（LLM 看到的格式不变）。"""
    from domain.agentic_rag import format_search_results

    response = RetrievalResponse(
        query="q",
        strategy="semantic",
        results=[
            RetrievalResult(
                document=Document(page_content="内容" * 300, metadata={"source": "doc.pdf"}),
                rank=1,
                strategy="semantic",
            )
        ],
    )
    res = format_search_results(response)
    assert res == [
        {
            "rank": 1,
            "content": "内容" * 250,  # 500 字截断
            "metadata": {"source": "doc.pdf"},
            "strategy": "semantic",
        }
    ]
