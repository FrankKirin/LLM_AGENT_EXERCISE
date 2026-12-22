from rag.retrieval.base import BaseRetriever
from rag.schemas.retrieval import RetrievalResponse, RetrievalResult


class SemanticRetriever(BaseRetriever):

    def __init__(self, vector_store):
        self.vector_store = vector_store

    def search(
        self,
        query: str,
        top_k: int = 5,
        tenant_id: str | None = None,
        **kwargs,
    )-> RetrievalResponse:

        docs = self.vector_store.similarity_search(
            query,
            k = top_k,
            filter={"tenant_id": tenant_id} if tenant_id else None,
        )

        results = [
            RetrievalResult(
                document=doc,
                rank=i+1,
                strategy="semantic",
                metadata=doc.metadata,
            )
            for i, doc in enumerate(docs)
        ]

        # 这里返会strategy的作用是什么, 在混合检索中跟踪到检索的向量来自哪种策略
        return RetrievalResponse(
            query=query,
            strategy="semantic",
            results=results,
        )

class KeywordRetriever(BaseRetriever):

    def __init__(self, bm25_retriever):
        self.bm25_retriever = bm25_retriever

    def search(
        self,
        query: str,
        top_k: int=5,
        tenant_id: str | None = None,
        **kwargs,
    )->RetrievalResponse:

        docs = self.bm25_retriever.invoke(query)

        # BM25 索引跨租户（无原生 metadata filter），检索后按 metadata 过滤——
        # 隔离效果与向量检索相同，代价是召回池浪费在他租户文档上
        if tenant_id:
            docs = [d for d in docs if d.metadata.get("tenant_id") == tenant_id]
        docs = docs[:top_k]

        results = [
            RetrievalResult(
                document = doc,
                rank = i+1,
                strategy = "keyword",
                metadata = doc.metadata,
            )
            for i, doc in enumerate(docs)
        ]

        return RetrievalResponse(
            query=query,
            strategy="keyword",
            results = results,
        )

class MMRRetriever(BaseRetriever):

    def __init__(self, vector_store):
        self.vector_store = vector_store

    def search(
        self,
        query: str,
        top_k: int=5,
        fetch_k: int=20,
        lambda_mult: float=0.5,
        tenant_id: str | None = None,
        **kwargs,
    )->RetrievalResponse:

        docs = self.vector_store.max_marginal_relevance_search(
            query,
            k=top_k,
            fetch_k=fetch_k,
            lambda_mult=lambda_mult,
            filter={"tenant_id": tenant_id} if tenant_id else None,
        )

        results = [
            RetrievalResult(
                document=doc,
                rank = i+1,
                strategy = "mmr",
                metadata = doc.metadata
            )
            for i, doc in enumerate(docs)
        ]

        return RetrievalResponse(
            query=query,
            strategy="mmr",
            results=results,
        )

class HybridRetriever(BaseRetriever):
    """语义 + 关键词融合检索（RRF 融合）。

    三个修复（相对旧实现）：
    - Bug 1：RRF（Reciprocal Rank Fusion）替代"拼接即 break"——
      semantic 不再独占 topk 名额，keyword 结果有机会进入融合结果。
      经典 RRF：score = Σ weight_i / (k + rank_i)，k=60 社区经验值。
    - Bug 2：合并后重编号——rank 反映融合后的真实顺序，不出现两个 rank=1。
    - Bug 3：子检索器各取 fetch_k（候选池放大），合并去重后再截 top_k——
      keyword 链路 rank 6-fetch_k 的文档有机会进入融合结果。
    """

    def __init__(
        self,
        semantic_retriever: SemanticRetriever,
        keyword_retriever: KeywordRetriever,
        fetch_k: int = 20,
        rrf_k: int = 60,
        semantic_weight: float = 1.0,
        keyword_weight: float = 1.0,
    ):
        self.semantic_retriever = semantic_retriever
        self.keyword_retriever = keyword_retriever
        self.fetch_k = fetch_k
        self.rrf_k = rrf_k
        self.semantic_weight = semantic_weight
        self.keyword_weight = keyword_weight

    def search(
        self,
        query: str,
        top_k: int = 5,
        tenant_id: str | None = None,
        **kwargs,
    ) -> RetrievalResponse:
        # Bug 3 修复：子检索器各取 fetch_k（候选池放大），而非各取 top_k。
        # 旧实现两个子检索器各传 top_k——合并池上限 2×top_k，keyword 链路
        # rank 6-top_k 的文档（BM25 分数递减但仍相关）没机会进入融合结果。
        # fetch_k=20 让 keyword 的第 6-20 名进入候选池，合并去重后再截 top_k。
        semantic_result = self.semantic_retriever.search(
            query,
            top_k=self.fetch_k,
            tenant_id=tenant_id,
        )
        keyword_result = self.keyword_retriever.search(
            query,
            top_k=self.fetch_k,
            tenant_id=tenant_id,
        )

        merged = self._merge_results(
            semantic_result.results,
            keyword_result.results,
            top_k,
        )

        # Bug 2 修复：合并后重编号——rank 反映融合后的真实顺序。
        # 旧实现直接透传子检索器的 rank：semantic 第 1 条和 keyword 第 1 条
        # 都带 rank=1，最终响应里出现两个 rank 1，前端 citation 卡片排序失真。
        # model_copy(update=...) 是 pydantic 不可变更新——不 mutate 原对象。
        merged = [
            r.model_copy(update={"rank": i + 1})
            for i, r in enumerate(merged)
        ]

        return RetrievalResponse(
            query=query,
            strategy="hybrid",
            results=merged,
        )

    def _merge_results(
        self,
        semantic_results: list[RetrievalResult],
        keyword_results: list[RetrievalResult],
        topk: int,
    ) -> list[RetrievalResult]:
        # Bug 1 修复：RRF（Reciprocal Rank Fusion）替代"拼接即 break"。
        # 旧实现 semantic_results + keyword_results 列表拼接、semantic 在前、
        # 填满 topk 即 break——semantic 返回满 topk 条唯一文档时（评测库 46
        # chunks 无重复，几乎总是如此），keyword 结果从未被检查，hybrid ==
        # semantic 换个标签（实测 3/13 逐条一致）。
        # RRF：每条链路按 rank 累加 1/(k+rank)，两边都命中的文档分数叠加，
        # 不依赖 score 字段（当前四个检索器 score 永远 None）。
        scores: dict[str, float] = {}
        docs: dict[str, RetrievalResult] = {}

        def _accumulate(results: list[RetrievalResult], weight: float) -> None:
            for rank, item in enumerate(results, 1):
                ele = item.document.metadata.get("chunk_id", item.document.page_content)
                rrf_score = weight / (self.rrf_k + rank)
                scores[ele] = scores.get(ele, 0.0) + rrf_score
                docs.setdefault(ele, item)

        _accumulate(semantic_results, self.semantic_weight)
        _accumulate(keyword_results, self.keyword_weight)

        ranked = sorted(
            docs.values(),
            key=lambda r: -scores[r.document.metadata.get("chunk_id", r.document.page_content)],
        )
        return ranked[:topk]