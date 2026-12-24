from collections.abc import Sequence

from langchain_core.documents import Document

from capabilities.rag_vector_store import get_vector_store
from infra.settings import settings
from rag.indexes.bm25 import build_bm25_retriever
from rag.retrieval.service import RetrievalService
from rag.retrieval.vector_retriever import (
    HybridRetriever,
    KeywordRetriever,
    MMRRetriever,
    SemanticRetriever,
)
from rag.tools.retrieval_tools import build_retrieval_tools as create_retrieval_tools


def _load_all_documents() -> list[Document]:
    data = get_vector_store().get(include=["documents", "metadatas"])
    return [
        Document(page_content=content, metadata=metadata or {})
        for content, metadata in zip(data["documents"], data["metadatas"])
    ]


def build_retrieval_service(
    documents: Sequence[Document] | None = None,
) -> RetrievalService:
    """构建检索服务。

    documents 为空时，从向量库读取全部文档用于构建 BM25 索引；
    向量库也为空时，keyword / hybrid 策略不可用。
    """
    store = get_vector_store()
    semantic = SemanticRetriever(vector_store=store)
    mmr = MMRRetriever(vector_store=store)

    docs = list(documents) if documents else _load_all_documents()
    keyword = hybrid = None
    if docs:
        keyword = KeywordRetriever(bm25_retriever=build_bm25_retriever(docs, top_k=settings.retrieval_pool_k))
        hybrid = HybridRetriever(semantic, keyword)

    return RetrievalService(
        semantic_retriever=semantic,
        keyword_retriever=keyword,
        hybrid_retriever=hybrid,
        mmr_retriever=mmr,
    )


def build_retrieval_tools():
    return create_retrieval_tools(build_retrieval_service())
