"""SiliconFlow cross-encoder rerank：bi-encoder 候选池 → cross-encoder 精排 → top_k。

两阶段检索的标准第二阶段（行业主流：召回 top20 → rerank → top5）。
cross-encoder 对 (query, 文档) 逐对算匹配意图分数，不是词频——
surcharge_table 大表压短文档的 crowding case（hero_005）由 rerank 修正：
"滞期费和滞箱费怎么区分" 与 demurrage_vs_detention.md 的匹配意图高于
与 surcharge_table 的匹配意图（后者只是顺带提到这两个词）。

模型：Pro/BAAI/bge-reranker-v2-m3（SiliconFlow API，与 embedding 同 key 同端点；
模型名走 settings.rerank_model，.env RERANK_MODEL 可覆盖）。
"""
import requests

from infra.logger import logger
from infra.settings import settings


def rerank_documents(query: str, documents: list, top_k: int) -> list:
    """documents（list[Document]）→ cross-encoder 精排后 top_k。

    documents 数 <= top_k 时直接返回（免调用）。
    API 失败时 fail-safe 返回原序（宁可原序不可空——检索已花钱，重排失败
    不应丢掉全部结果）。
    """
    if len(documents) <= top_k:
        return documents

    try:
        resp = requests.post(
            f"{settings.embedding_base_url}/rerank",
            headers={
                "Authorization": f"Bearer {settings.embedding_api_key.get_secret_value()}",
            },
            json={
                "model": settings.rerank_model,
                "query": query,
                "documents": [d.page_content for d in documents],
                "top_n": top_k,
            },
            timeout=15,
        )
        resp.raise_for_status()
        ranked = resp.json()["results"]
        picked = [documents[r["index"]] for r in ranked]
        logger.info("rerank 完成", candidates=len(documents), top_k=top_k)
        return picked
    except Exception as e:  # noqa: BLE001  fail-safe：原序返回，不丢结果
        logger.warning("rerank 失败，返回原序", error=str(e))
        return documents
