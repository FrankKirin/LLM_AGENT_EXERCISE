"""M2-P2 验收：统一对话入口 POST /v1/chat（离线冒烟，LLM/检索/配额均 mock）。

覆盖：
- meta 首帧事件
- 检索意图 → citation 事件 + RAG prompt
- token 流 + usage + done
- 402 配额拒绝（M0 的 QUOTA_EXCEEDED 首次启用）
- 401 无租户上下文
"""

import json
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient


class _FakeChunk:
    def __init__(self, content=None, usage=None):
        self.choices = (
            [SimpleNamespace(delta=SimpleNamespace(content=content))] if content else []
        )
        self.usage = usage


class _FakeUsage:
    def __init__(self, total=100, prompt=60, completion=40):
        self.total_tokens = total
        self.prompt_tokens = prompt
        self.completion_tokens = completion


_FAKE_TENANT_ID = "00000000-0000-0000-0000-000000000001"


class _FakeTenant:
    id = _FAKE_TENANT_ID


@pytest.fixture
def client(monkeypatch):
    from apps.api import chat_router
    from main import create_app

    # mock 中间件验证：任意 Key → 租户 t1（真实 DB 里没有测试租户）
    async def fake_verify(api_key, db):
        return _FakeTenant()

    monkeypatch.setattr(
        "infra.middleware.tenant_middleware.verify_tenant", fake_verify
    )

    # mock 流式 LLM：两段内容 + 末尾 usage
    stream_chunks = [
        _FakeChunk(content="上海到汉堡"),
        _FakeChunk(content="的海运费为每箱2000美元"),
        _FakeChunk(usage=_FakeUsage()),
    ]
    chat_router.llm_stream_chat = lambda messages: iter(stream_chunks)

    # mock 意图分类：强生成词 / 弱生成词组合 / 业务词快路径 + 未知 query 判 chat
    # （避免测试打真实 LLM）
    chat_router.classify_intent = (
        lambda q: "generation"
        if any(k in q for k in chat_router.STRONG_GENERATION_KEYWORDS)
        or (
            any(t in q for t in chat_router.WEAK_GENERATION_TERMS)
            and any(w in q for w in chat_router.WRITE_INSTRUCTIONS)
        )
        else "retrieval"
        if any(k in q for k in chat_router.RETRIEVAL_KEYWORDS)
        else "chat"
    )

    # mock 配额：充足
    async def fake_quota_ok(tenant_id, db):
        return True

    monkeypatch.setattr("apps.api.chat_router.check_token_quota", fake_quota_ok)

    app = create_app()
    return TestClient(app)


def _parse_sse(body: str) -> list[tuple[str, str | None]]:
    """SSE body → [(event, data)] 列表（data=None 表示裸 data: 行）。"""
    events = []
    for line in body.split("\n\n"):
        if not line.strip():
            continue
        event, data = None, None
        for ln in line.split("\n"):
            if ln.startswith("event: "):
                event = ln[7:]
            elif ln.startswith("data: "):
                data = ln[6:]
        events.append((event, data))
    return events


def test_v1_chat_streams_meta_tokens_citation_done(client):
    """meta 首帧 → citation（检索意图）→ token 流 → usage → done。"""
    # mock 检索：返回带 tenant metadata 的文档
    from langchain_core.documents import Document

    from rag.schemas.retrieval import RetrievalResponse, RetrievalResult

    response = RetrievalResponse(
        query="海运费多少",
        strategy="semantic",
        results=[
            RetrievalResult(
                document=Document(
                    page_content="上海到汉堡的海运费为每箱2000美元",
                    metadata={"tenant_id": "t1", "source": "freight.pdf", "chunk_id": "c1"},
                ),
                rank=1,
                strategy="semantic",
            )
        ],
    )

    from apps.api import chat_router

    class _FakeService:
        def search(self, **kwargs):
            assert kwargs["tenant_id"] == _FAKE_TENANT_ID  # tenant 透传到检索
            return response

    chat_router.build_retrieval_service = lambda: _FakeService()

    resp = client.post(
        "/v1/chat",
        headers={"X-Tenant-Api-Key": "key-ok"},
        json={"user_id": "u1", "session_id": "s1", "query": "海运费多少"},
    )
    # TestClient 默认缓冲整个流
    events = _parse_sse("".join(resp.iter_text()))

    kinds = [e for e, _ in events]
    assert "meta" in kinds, "首帧应为 meta"
    assert "citation" in kinds, "检索意图应触发 citation 事件"
    assert "[DONE]" in [d for _, d in events], "流结束应有 [DONE]"

    # citation 内容含 source（引用可回链）
    citation = next(d for e, d in events if e == "citation")
    citation_data = json.loads(citation)
    assert citation_data["source"] == "freight.pdf"
    assert citation_data["doc_id"] == "c1"


def test_v1_chat_direct_answer_without_citation(client):
    """非检索意图：直接回答，无 citation 事件。"""
    resp = client.post(
        "/v1/chat",
        headers={"X-Tenant-Api-Key": "key-ok"},
        json={"user_id": "u1", "session_id": "s2", "query": "你好呀"},
    )
    body = "".join(resp.iter_text())
    events = _parse_sse(body)
    kinds = [e for e, _ in events]
    assert "meta" in kinds
    assert "citation" not in kinds, "直接回答不应有 citation"
    assert "[DONE]" in [d for _, d in events]


def test_v1_chat_usage_event_has_timing(client):
    """usage 事件扩展 timing 字段：ttft_sec / gen_sec（区分首字慢 vs 生成慢）。"""
    resp = client.post(
        "/v1/chat",
        headers={"X-Tenant-Api-Key": "key-ok"},
        json={"user_id": "u1", "session_id": "s3", "query": "你好呀"},
    )
    events = _parse_sse("".join(resp.iter_text()))
    usage = json.loads(next(d for e, d in events if e == "usage"))
    assert usage["total_tokens"] == 100
    # mock 流瞬时返回——数值只需非负且字段存在（打点逻辑覆盖）
    assert usage["ttft_sec"] is not None and usage["ttft_sec"] >= 0
    assert usage["gen_sec"] is not None and usage["gen_sec"] >= 0


def test_v1_chat_quota_exceeded(monkeypatch):
    """配额超限：402 语义化错误包络（QUOTA_EXCEEDED 首次启用）。"""
    from main import create_app

    async def fake_quota_exceeded(tenant_id, db):
        return False

    monkeypatch.setattr("apps.api.chat_router.check_token_quota", fake_quota_exceeded)

    async def fake_verify(api_key, db):
        return _FakeTenant()

    monkeypatch.setattr(
        "infra.middleware.tenant_middleware.verify_tenant", fake_verify
    )

    app = create_app()
    with TestClient(app) as c:
        resp = c.post(
            "/v1/chat",
            headers={"X-Tenant-Api-Key": "key-ok"},
            json={"user_id": "u1", "session_id": "s1", "query": "海运费多少"},
        )
    assert resp.status_code == 402  # 语义化状态码
    body = resp.json()
    assert body["code"] == 402
    assert body["data"] is None
    assert "配额耗尽" in body["message"]


def test_v1_chat_without_tenant_key(client):
    """无租户上下文：401 拒绝。"""
    resp = client.post(
        "/v1/chat",
        json={"user_id": "u1", "session_id": "s1", "query": "海运费多少"},
    )
    body = resp.json()
    assert body["code"] == 401
    assert "租户上下文" in body["message"]
