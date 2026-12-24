"""刷新 negative_probe.json 的 retrieved_context：重跑 hybrid 检索，重填三个字段。

用法：uv run python scripts/refresh_negative_probe.py

何时跑：改动 chunk / rerank / 融合权重 / 语料之后——retrieved_context 是检索快照，
不刷新会过期（hero_006 曾因 rerank 从 retrieval 层翻成 generation 层，实证）。

字段说明：
- expected_docs：人工维护的"正确答案所在文档"清单，expected_doc_hit 的判定依据
- expected_doc_hit：任一 expected_docs ∈ top5
- failure_layer：expected_doc_hit → generation（检索没问题，错在模型没按知识库答）；
  否则 → retrieval（检索漏了/错了，模型巧妇难为无米之炊）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.indexes.bm25 import build_bm25_retriever
from rag.retrieval.vector_retriever import (
    HybridRetriever,
    KeywordRetriever,
    SemanticRetriever,
)
from capabilities.rag_vector_store import get_vector_store
from infra.settings import settings  # 构建点单一配置源（retrieval_pool_k）

EVAL_TENANT = "11111111-1111-1111-1111-111111111111"
PROBE_PATH = Path("datasets/eval/negative_probe.json")


def _store_docs(store) -> list:
    """向量库全部文档（BM25 索引用——BM25 索引跨租户，检索后按 tenant 过滤）。"""
    got = store._collection.get(include=["documents", "metadatas"])
    from langchain_core.documents import Document

    return [
        Document(page_content=d, metadata=m or {})
        for d, m in zip(got["documents"] or [], got["metadatas"] or [])
    ]


def main() -> None:
    cases = json.loads(PROBE_PATH.read_text(encoding="utf-8"))
    store = get_vector_store()
    semantic_r = SemanticRetriever(vector_store=store)
    keyword_r = KeywordRetriever(bm25_retriever=build_bm25_retriever(_store_docs(store), top_k=settings.retrieval_pool_k))
    hybrid = HybridRetriever(semantic_r, keyword_r)

    flipped = []
    for case in cases:
        resp = hybrid.search(case["query"], top_k=5, tenant_id=EVAL_TENANT)
        sources = [r.document.metadata.get("source", "?") for r in resp.results]
        expected = case.get("expected_docs", [])
        hit = any(exp in s for s in sources for exp in expected)
        layer = "generation" if hit else "retrieval"
        old = case.get("retrieved_context", {}).get("failure_layer")
        if old and old != layer:
            flipped.append(f"{case['case_id']}: {old} → {layer}")
        case["retrieved_context"] = {
            "sources": sources,
            "expected_doc_hit": hit,
            "failure_layer": layer,
        }
        print(f"  {case['case_id']}: hit={hit} layer={layer}")

    PROBE_PATH.write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已刷新: {PROBE_PATH}")
    if flipped:
        print("层翻转（检索行为变了，排查是否预期内）：")
        for f in flipped:
            print(f"  {f}")


if __name__ == "__main__":
    main()
