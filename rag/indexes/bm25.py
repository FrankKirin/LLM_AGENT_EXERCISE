# BM25 index
# 文档加载
from collections.abc import Sequence

import jieba
from langchain_community.retrievers import BM25Retriever

# from typing import Sequence 过渡产物不再推荐
from langchain_core.documents import Document


def build_bm25_retriever(documents: Sequence[Document], top_k:int=5) -> BM25Retriever:
    # 构建一个简易的BM25检索器
    if not documents:
        raise ValueError("documents 不能为空")

    # BM25Retriever会自动完成文档的Tokenization和BM25 Index
    # 中文必须 jieba 分词：langchain 默认按空格切分，中文整句无空格 → 整句一个
    # token → 与所有文档零匹配 → BM25 分数全 0 → 固定 top5（query 无关）。
    # 索引与 query 必须同一分词器（jieba.lcut），否则倒排索引对不上。
    retriever = BM25Retriever.from_documents(
        list(documents),
        preprocess_func=jieba.lcut,
    )

    retriever.k = top_k

    return retriever
