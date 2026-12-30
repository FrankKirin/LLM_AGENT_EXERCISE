"""领域知识库批量入库：datasets/freight/ → 向量库（metadata 携带 tenant_id）。

用法：
    uv run python scripts/ingest_freight_kb.py --clean          # 清空向量库（删全部 collection）
    uv run python scripts/ingest_freight_kb.py --tenant tenant_demo
    uv run python scripts/ingest_freight_kb.py --tenant tenant_eval   # 评测专用租户

metadata 契约（与 M2-P1 检索过滤一致）：
    {"tenant_id": ..., "source": 文件名（相对 datasets/freight/）}
    {"scope": "client"|"general", "client": 客户别名（仅客户专属文档）}
没有带 tenant_id 的文档，检索 filter 命中 0 条——隔离是"什么都检索不到"的假隔离。

scope 打标纪律（客户隔离——mh_001 实证：通用 FOB 问题串台引用了 Acme
客户专属条款）：全部文档显式打标，检索层按 query 是否提及客户别名条件过滤。

注意：--clean 删除 collection 后，本进程内已导入的 get_vector_store() 单例
持有旧 collection 引用会失效——故 --clean 与入库在同一进程内连续执行，
或执行后重启服务进程。
"""

import argparse
import sys
from pathlib import Path

# 从 scripts/ 运行时项目根不在 sys.path——手动加入（与仓库其他脚本同模式）
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chromadb

from langchain_chroma import Chroma

from capabilities.rag_vector_store import (
    CHROMA_DIR,
    add_documents_to_vector,
    embedding,
    load_txt,
)

DATASETS_DIR = Path(__file__).resolve().parent.parent / "datasets" / "freight"

# 维护类文档不入库（业务边界防御——rglob 全扫的语义是"什么都收"，
# 语料目录混进维护文档即入库，挤占业务文档 top5 位置——FACT_CHECK_CHECKLIST
# 实证：它混在语料根目录，6 条 chunk 挤进多条用例 top5。已移至 docs/）。
EXCLUDED_FILES = {"FACT_CHECK_CHECKLIST.md"}

# 客户专属文档清单：文件相对路径 → (scope, client_id)。
# 其余文档一律 scope="general"（全公司通用 SOP 也是 general——它们不是
# 任何单一客户的专属条款）。
CLIENT_SOP_FILES = {
    "freight/internal/client_sop_acme.md": ("client", "acme"),
}


def _infer_scope(fp: Path) -> tuple[str, str | None]:
    """文档 scope 打标：客户专属 → scope="client" + client 别名；
    其余（含公司通用内部 SOP）→ scope="general"。

    显式打标所有文档——避免 Chroma 用 != 过滤时漏掉没有该字段的文档。
    """
    rel = str(fp.relative_to(DATASETS_DIR.parent))
    scope, client = CLIENT_SOP_FILES.get(rel, ("general", None))
    return scope, client


def clean() -> None:
    """清空向量库：删除 chromadb 持久化目录下的全部 collection。

    清掉的是不带 tenant_id 的历史脏数据（家电说明书、旧记忆测试数据）——
    它们污染 BM25 召回池（无 tenant_id，检索过滤绕不开它们）。
    """
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    for c in client.list_collections():
        client.delete_collection(c.name)  # delete_collection 要传名字字符串
        print(f"  已删除 collection: {c.name}")


def _reset_vector_store_singleton():
    """clean 删除 collection 后，rag_vector_store 的模块级单例仍持有
    旧 collection 引用——重建单例，让 add_documents 落到新 collection。"""
    import capabilities.rag_vector_store as rvs

    rvs.GLOBAL_VECTOR_STORE = Chroma(
        persist_directory=str(CHROMA_DIR),
        embedding_function=embedding,
    )


def ingest(tenant_id: str) -> int:
    """遍历 datasets/freight/**/*.md，切分后注入 tenant_id metadata 入库。

    EXCLUDED_FILES 排除维护类文档（业务边界防御，见常量区注释）。
    """
    files = [
        fp for fp in sorted(DATASETS_DIR.rglob("*.md"))
        if fp.name not in EXCLUDED_FILES
    ]
    if not files:
        raise SystemExit(f"未找到领域文档：{DATASETS_DIR}")

    total_chunks = 0
    for fp in files:
        docs = load_txt(str(fp))
        for idx, doc in enumerate(docs, 1):
            # 唯一 chunk_id：文件相对路径 + 序号——citation 事件回链用
            # （多 chunk 文件按序号区分，避免共享同一 chunk_id）
            doc.metadata["tenant_id"] = tenant_id
            doc.metadata["source"] = str(fp.relative_to(DATASETS_DIR.parent))
            doc.metadata["chunk_id"] = f"{fp.stem}#{idx}"
            # scope 打标（全部文档显式打标）：客户专属 → client + client 别名；
            # 其余 → general。检索层 apply_scope_filter 按 query 条件过滤
            scope, client = _infer_scope(fp)
            doc.metadata["scope"] = scope
            if client:
                doc.metadata["client"] = client
            # 术语表文档打 lookup_table 标记——semantic/mmr/hybrid 检索 filter 排除，
            # 它们是查找表非答案文档（keyword/BM25 已覆盖术语精确匹配）
            if "glossary" in fp.relative_to(DATASETS_DIR.parent).parts:
                doc.metadata["type"] = "lookup_table"
        add_documents_to_vector(docs)
        total_chunks += len(docs)  # add_documents_to_vector 只记日志不返回计数
        print(f"  {fp.relative_to(DATASETS_DIR.parent)}: {len(docs)} chunks")

    print(f"入库完成：tenant={tenant_id}，共 {total_chunks} chunks")
    return total_chunks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="货代领域知识库批量入库")
    parser.add_argument("--clean", action="store_true", help="清空向量库（删全部 collection）")
    parser.add_argument("--tenant", help="租户 ID（metadata 携带，评测用 tenant_eval）")
    args = parser.parse_args()

    if args.clean:
        clean()
        _reset_vector_store_singleton()
        if not args.tenant:
            raise SystemExit("已清空向量库；请继续执行 --tenant <id> 完成入库")
    if args.tenant:
        ingest(args.tenant)
