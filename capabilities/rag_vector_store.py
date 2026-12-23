"""Chroma 向量库适配器（deprecated 工厂已转发到 rag/）。

P0-2 检索收敛后：
- 本模块保留 Chroma 实例与文档加载/入库函数（memory_manager、rag_factory、
  入库 API、examples 都依赖 get_vector_store / add_documents_to_vector）
- get_vector_retriever / get_bm25_retriever / get_hybrid_retriever 降为
  shim，转发到 rag/ 的正式实现；新代码请直接使用 rag.rag_factory
"""
from pathlib import Path
from typing import Literal

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from infra.logger import logger
from infra.settings import settings

# 配置好硅基流动的embedding模型
embedding = OpenAIEmbeddings(
    base_url=settings.embedding_base_url,
    api_key=settings.embedding_api_key,
    model=settings.embedding_model
)

CHUNK_SIZE = 1300
CHUNK_OVERLAP = 200

# 递归尝试不同字符进行分割，找到一个有效的分割方式
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size = CHUNK_SIZE,
    chunk_overlap = CHUNK_OVERLAP,
    # "|" 在 "。" 之前：表格节超 chunk_size 时按行原子化（行是表格的语义单位），
    # 避免退化到句号级切断把表格行腰斩
    separators = ["\n\n", "\n", "|", "。", "，", "！", "？", ";", " ", ""],
    length_function = len
)

def load_pdf(file_path: str):
    loader = PyMuPDFLoader(file_path)
    docs = loader.load()
    logger.info(f"加载PDF原始页数：{len(docs)}")
    return text_splitter.split_documents(docs)

def load_txt(file_path: str):
    loader = TextLoader(file_path)
    docs = loader.load()
    return text_splitter.split_documents(docs)


# 本地持久化向量库
CHROMA_DIR = Path(__file__).resolve().parent.parent/"infra"/"chroma_db"
GLOBAL_VECTOR_STORE = Chroma(
    persist_directory=str(CHROMA_DIR),
    embedding_function=embedding
)

def get_vector_store() -> Chroma:
    """获取或创建Chroma数据库实例"""
    return GLOBAL_VECTOR_STORE

def add_documents_to_vector(docs):
    """批量写入向量库"""
    db = get_vector_store()
    db.add_documents(docs)
    logger.info(f"成功写入{len(docs)}块文档到向量库")


def init_pdf_file_to_vector(file_name: str):
    from pathlib import Path
    # resolve将文件的相对路径转为绝对路径
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    # PROJECT_ROOT是个PosixPath对象, 拼接直接用/
    file_loc = PROJECT_ROOT / "data" / file_name

    doc_list = load_pdf(str(file_loc))
    add_documents_to_vector(doc_list)


def _load_store_documents() -> list[Document]:
    """从向量库读出全部文档（BM25 索引构建用）"""
    data = get_vector_store().get(include=["documents", "metadatas"])
    return [
        Document(page_content=content, metadata=metadata or {})
        for content, metadata in zip(data["documents"], data["metadatas"])
    ]


class _RetrieverAdapter(BaseRetriever):
    """把 rag/ 的 search() 检索器适配为旧接口的 Runnable 检索器。

    继承 langchain BaseRetriever，支持 .invoke(query) 与 Runnable 管道（|），
    兼容 rag_chain 等旧消费方的 ``retriever | format_docs`` 写法。
    """

    def __init__(self, search_fn):
        super().__init__()
        # k 已由各 shim 闭包绑定，检索时忽略外部传入的 k
        self._search_fn = search_fn

    def _get_relevant_documents(self, query, *, run_manager):
        response = self._search_fn(query=query, top_k=5)
        return [r.document for r in response.results]

    def invoke(self, query: str, **kwargs):
        return super().invoke(query)


def get_vector_retriever(
    k: int=4,
    search_type:Literal["similarity", "mmr"] = "similarity",
    fetch_k: int=20,    # 候选池中含多少数量
    lambda_mult: float = 0.5,   # 多样性和相关性权重
) -> BaseRetriever:
    """deprecated：转发到 rag.retrieval.vector_retriever。"""
    from rag.retrieval.vector_retriever import MMRRetriever, SemanticRetriever

    store = get_vector_store()
    if search_type == "mmr":
        return _RetrieverAdapter(
            lambda q, top_k: MMRRetriever(vector_store=store).search(
                q, top_k=top_k, fetch_k=fetch_k, lambda_mult=lambda_mult
            )
        )
    return _RetrieverAdapter(
        lambda q, top_k: SemanticRetriever(vector_store=store).search(q, top_k=top_k)
    )

def get_bm25_retriever(k:int=4)->BaseRetriever:
    """deprecated：转发到 rag.indexes.bm25。"""
    from rag.indexes.bm25 import build_bm25_retriever

    docs = _load_store_documents()
    if not docs:
        raise ValueError("documents 不能为空")
    bm25 = build_bm25_retriever(docs, top_k=k)
    return _RetrieverAdapter(lambda q, top_k: bm25.invoke(q)[:top_k])

def get_hybrid_retriever(k: int=4)->BaseRetriever:
    """deprecated：转发到 rag.retrieval.vector_retriever.HybridRetriever。"""
    from rag.indexes.bm25 import build_bm25_retriever
    from rag.retrieval.vector_retriever import HybridRetriever, SemanticRetriever

    store = get_vector_store()
    semantic = SemanticRetriever(vector_store=store)
    keyword_docs = _load_store_documents()
    if not keyword_docs:
        raise ValueError("documents 不能为空")
    keyword = build_bm25_retriever(keyword_docs, top_k=k)
    hybrid = HybridRetriever(semantic, keyword)
    return _RetrieverAdapter(lambda q, top_k: hybrid.search(q, top_k=top_k))


if __name__ == "__main__":
    # 入库示例：init_pdf_file_to_vector('xxx.pdf')
    pass
