from rag.retrieval.base import BaseRetriever
from rag.retrieval.reranker import rerank_documents
from rag.schemas.retrieval import RetrievalResponse, RetrievalResult

# 客户别名 → client_id（query 提及别名 → 允许检索该客户专属文档）。
# 新增客户：CLIENT_SOP_FILES（入库打标）+ 此处别名表，两处同步加。
CLIENT_ALIASES = {
    "acme": "acme",
    "acme logistics": "acme",
}


def apply_scope_filter(query: str, docs: list) -> list:
    """客户隔离过滤（通用 query 串台防线——mh_001 实证：通用 FOB 问题回答
    串台引用了 Acme 客户专属条款）。

    - query 提及客户别名（如 "acme"，忽略大小写）→ 允许 general + 该客户文档
    - query 未提及任何客户 → 排除全部 scope="client" 文档

    过滤在子检索器层（semantic/mmr/keyword），hybrid/rerank 委派覆盖。
    无 scope 字段的文档按 general 放行（fail-open——重建前老 chunk 不回归）。
    """
    mentioned = {
        cid for alias, cid in CLIENT_ALIASES.items()
        if alias in query.lower()
    }
    if not mentioned:
        return [d for d in docs if d.metadata.get("scope") != "client"]
    return [
        d for d in docs
        if d.metadata.get("scope") != "client" or d.metadata.get("client") in mentioned
    ]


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

        # semantic 检索排除术语表（lookup_table）——它们是查找表非答案文档，
        # 任何术语 query 都和术语表语义相近（query 磁铁），挤占主题文档 top5 位置。
        # keyword/BM25 已覆盖术语精确匹配，术语表对 semantic 纯属干扰。
        docs = self.vector_store.similarity_search(
            query,
            k = top_k,
            # semantic 检索排除术语表（lookup_table）——它们是查找表非答案文档，
            # 任何术语 query 都和术语表语义相近（query 磁铁），挤占主题文档 top5 位置。
            # keyword/BM25 已覆盖术语精确匹配，术语表对 semantic 纯属干扰。
            # Chroma 多条件 where 必须嵌套 $and（扁平 dict 报"exactly one operator"）
            filter={"$and": [{"tenant_id": tenant_id}, {"type": {"$ne": "lookup_table"}}]}
                    if tenant_id else {"type": {"$ne": "lookup_table"}},
        )
        # 客户隔离：通用 query 排除客户专属文档（mh_001 串台防线）
        docs = apply_scope_filter(query, docs)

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
        # 客户隔离：通用 query 排除客户专属文档（mh_001 串台防线）
        docs = apply_scope_filter(query, docs)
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
            # MMR 同样排除术语表——候选池去掉磁铁，多样性锚点转向答案文档
            # Chroma 多条件 where 必须嵌套 $and
            filter={"$and": [{"tenant_id": tenant_id}, {"type": {"$ne": "lookup_table"}}]}
                    if tenant_id else {"type": {"$ne": "lookup_table"}},
        )
        # 客户隔离：通用 query 排除客户专属文档（mh_001 串台防线）
        docs = apply_scope_filter(query, docs)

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
      注意：fetch_k 必须 ≥ BM25 构建 k（settings.retrieval_pool_k 单一配置源保证），
      否则 KeywordRetriever.search(top_k=fetch_k) 被构建时定死的 k 掐死池子。
    """

    def __init__(
        self,
        semantic_retriever: SemanticRetriever,
        keyword_retriever: KeywordRetriever,
        fetch_k: int | None = None,
        rrf_k: int = 60,
        semantic_weight: float = 1.0,
        keyword_weight: float = 1.0,
    ):
        # fetch_k 默认读 settings.retrieval_pool_k（单一配置源）——
        # BM25 构建 k 与 fetch_k 失配时 keyword 通道池子被掐死（实证：k=5 vs fetch_k=20）。
        # 局部 import：避免模块导入期触发 settings 校验（测试无 .env 也能 import 本模块）。
        from infra.settings import settings

        self.semantic_retriever = semantic_retriever
        self.keyword_retriever = keyword_retriever
        self.fetch_k = fetch_k if fetch_k is not None else settings.retrieval_pool_k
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
            self.fetch_k,   # 候选池：融合后保留 fetch_k 条（rerank 的候选池）
        )

        # rerank 阶段（cross-encoder 精排）：融合候选池 → top_k。
        # bi-encoder（bge-m3）算相似度是粗粒度——surcharge_table 大表顺带提到
        # "滞期费"就能压过整篇讲滞期费的 demurrage_vs_detention.md；
        # cross-encoder 对 (query, 文档) 逐对算匹配意图，"怎么区分"问的是
        # 两个费的区别 → demurrage_vs_detention.md 匹配意图高于大表。
        merged = rerank_documents(
            query,
            [r.document for r in merged],
            top_k,
        )
        merged = [
            RetrievalResult(
                document=doc,
                rank=i + 1,
                strategy="hybrid",
                metadata=doc.metadata,
            )
            for i, doc in enumerate(merged)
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