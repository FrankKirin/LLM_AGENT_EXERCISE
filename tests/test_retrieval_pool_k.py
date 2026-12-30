"""检索候选池单一配置源回归：BM25 构建 k 必须等于 HybridRetriever.fetch_k。

实证 bug：build_bm25_retriever 默认 top_k=5 在构建时定死 k，KeywordRetriever.search(top_k=20)
只能拿到 5 条——keyword 通道在融合里被系统性低估（评测 @20 == @5 恒等）。
本测试钉死失配：谁改配置不同步，构建点/融合器一失配测试就红。
"""
import hashlib

import pytest
from langchain_chroma import Chroma
from langchain_core.documents import Document

from infra.settings import settings
from rag.indexes.bm25 import build_bm25_retriever
from rag.retrieval.vector_retriever import (
    HybridRetriever,
    KeywordRetriever,
    SemanticRetriever,
)


class FakeEmb:
    """确定性假 embedding：同文本同向量，不同文本距离远，完全离线。"""

    def embed_query(self, text: str):
        h = hashlib.sha256(text.encode()).digest()
        return [h[0] / 255 - 0.5, h[1] / 255 - 0.5, h[2] / 255 - 0.5]

    def embed_documents(self, texts):
        return [self.embed_query(t) for t in texts]


@pytest.fixture
def vector_store():
    return Chroma(collection_name="test_pool_k", embedding_function=FakeEmb())


def _doc(text: str) -> Document:
    return Document(page_content=text, metadata={"tenant_id": "t", "source": "kb"})


def test_keyword_pool_matches_hybrid_fetch_k(vector_store):
    """BM25 构建 k == HybridRetriever.fetch_k == settings.retrieval_pool_k。"""
    pool_k = settings.retrieval_pool_k
    docs = [_doc(f"文档{i} 内容{i}") for i in range(pool_k + 10)]
    vector_store.add_documents(docs)

    keyword = KeywordRetriever(bm25_retriever=build_bm25_retriever(docs, top_k=pool_k))
    hybrid = HybridRetriever(SemanticRetriever(vector_store=vector_store), keyword)

    assert keyword.bm25_retriever.k == hybrid.fetch_k == pool_k

    # 功能验证：池子足够时 keyword 通道真能取满 fetch_k（旧 bug：被构建 k=5 掐死只拿 5 条）
    got = keyword.search("文档", top_k=hybrid.fetch_k).results
    assert len(got) == hybrid.fetch_k
