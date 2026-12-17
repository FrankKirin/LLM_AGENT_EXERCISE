from types import SimpleNamespace


def _chunk(content=None, usage=None):
    choices = [] if content is None else [
        SimpleNamespace(delta=SimpleNamespace(content=content))
    ]
    return SimpleNamespace(choices=choices, usage=usage)


def test_stream_done_only_once(client, monkeypatch):
    def fake_stream(messages):
        yield _chunk("你")
        yield _chunk("好")
        yield _chunk(None, SimpleNamespace(total_tokens=3))

    monkeypatch.setattr("apps.api.chat_router.llm_stream_chat", fake_stream)

    with client.stream(
        "POST",
        "/chat/stream",
        json={"messages": [{"role": "user", "content": "hi"}]},
    ) as resp:
        body = "".join(resp.iter_text())

    assert body.count("[DONE]") == 1
    assert "你" in body and "好" in body
    assert "event: usage" in body
