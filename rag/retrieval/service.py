from enum import Enum

from rag.retrieval.base import BaseRetriever
from rag.schemas.retrieval import RetrievalResponse


class RetrievalStrategy(str, Enum):
    # 职责分离：相当于一本“菜单”
    SEMANTIC = "semantic"
    KEYWORD = "keyword"
    HYBRID = "hybrid"
    MMR = "mmr"

class RetrievalService:
    # 相当于后厨
    def __init__(
        self,
        semantic_retriever: BaseRetriever | None = None,
        keyword_retriever: BaseRetriever | None = None,
        hybrid_retriever: BaseRetriever | None = None,
        mmr_retriever: BaseRetriever | None = None,
    ):
        candidates = {
            RetrievalStrategy.SEMANTIC: semantic_retriever,
            RetrievalStrategy.KEYWORD: keyword_retriever,
            RetrievalStrategy.HYBRID: hybrid_retriever,
            RetrievalStrategy.MMR: mmr_retriever,
        }
        self._retrievers = {
            strategy: retriever
            for strategy, retriever in candidates.items()
            if retriever is not None
        }

    def search(
        self,
        query: str,
        strategy: RetrievalStrategy,
        top_k: int=5,
        **kwargs,
    ) -> RetrievalResponse:

        retriever = self._retrievers.get(strategy)

        if retriever is None:
            available = [s.value for s in self._retrievers]
            raise ValueError(
                f"未配置检索策略: {strategy.value}, 可用: {available}"
            )

        return retriever.search(
            query=query,
            top_k=top_k,
            **kwargs,
        )