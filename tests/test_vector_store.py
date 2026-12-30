import os

import pytest
from langchain_core.documents import Document

pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.getenv("RUN_INTEGRATION") != "1",
    reason="需要真实 embedding 服务，设置 RUN_INTEGRATION=1 开启",
)
def test_vector_store_roundtrip():
    from capabilities.rag_vector_store import (
        add_documents_to_vector,
        get_vector_retriever,
        get_vector_store,
    )

    docs = [
        Document(
            page_content="韩电冰箱的整机保修期为 1 年，压缩机等主要部件保修 3 年。",
            metadata={"source": "manual.pdf", "page": 1},
        ),
        Document(
            page_content="若冰箱制冷效果差，请检查门封条是否密封不严或温控档位是否设置过低。",
            metadata={"source": "manual.pdf", "page": 5},
        ),
    ]
    add_documents_to_vector(docs)

    assert get_vector_store()._collection.count() >= len(docs)
    results = get_vector_retriever(k=2).invoke("冰箱保修多久？")
    assert results
