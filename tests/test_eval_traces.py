"""trace 落盘测试：全文回答进 docs/eval_traces/，detail JSON 保持轻量。

不花钱：_run_v1_chat_with_usage 与 judge 均 monkeypatch 掉。
"""

import json

import pytest

from scripts import run_eval


@pytest.fixture
def tmp_paths(tmp_path, monkeypatch):
    """detail/trace 路径重定向到 tmp——测试不污染 docs/。"""
    monkeypatch.setattr(run_eval, "DETAIL_PATH", tmp_path / "eval_detail.json")
    monkeypatch.setattr(run_eval, "TRACE_DIR", tmp_path / "eval_traces")
    return tmp_path


def _patch_chat(monkeypatch, response="完整回答全文" * 10, tokens=100,
                citations=("检索文档甲", "检索文档乙"),
                ttft_sec=0.5, gen_sec=2.0):
    def fake(query):
        # 契约同步：_run_v1_chat_with_usage 返回 6 元组（timing + attempts 审计字段）
        return response, tokens, list(citations), ttft_sec, gen_sec, 1

    monkeypatch.setattr(run_eval, "_run_v1_chat_with_usage", fake)


@pytest.fixture
def no_real_judge(monkeypatch):
    """stage_regression 关键词 miss 会触发 judge 兜底——mock 掉，防真调 LLM。

    fake 返回 faithfulness=0.0：异常分支 task_success 保持 False（断言依赖此）。
    """
    class _FakeJudge:
        async def score(self, query, context, response):
            from infra.eval.llm_judge import JudgeResult

            return JudgeResult(
                hallucination_score=0.0, faithfulness=0.0,
                usefulness=0.0, reason="mock",
            )

    monkeypatch.setattr("infra.eval.llm_judge.judge", _FakeJudge())


def test_regression_trace_full_response(tmp_paths, monkeypatch, no_real_judge):
    _patch_chat(monkeypatch)
    result = run_eval.stage_regression()

    traces = result["traces"]
    total = sum(len(c) for c in run_eval.load_cases().values())
    assert len(traces) == total  # 每条用例一条 trace（含异常分支，见另一测试）
    first = traces[0]
    assert first["response_full"] == "完整回答全文" * 10  # 全文，不截断
    assert first["run_id"].startswith("run_")
    assert first["latency_sec"] >= 0
    assert first["context"] == "检索文档甲\n\n检索文档乙"  # 实际检索 context（citation text 拼接）
    assert first["ttft_sec"] == 0.5 and first["gen_sec"] == 2.0  # 时延分解落 trace
    assert result["details"][0]["ttft_sec"] == 0.5
    # detail 记录仍轻量（snippet ≤120 字）+ 指向 trace 的引用
    detail = result["details"][0]
    assert detail["response_snippet"] == "完整回答全文" * 10  # 50 字 < 120，无截断
    assert detail["trace_ref"] == f"regression_{first['run_id']}.jsonl"


def test_regression_trace_on_exception(tmp_paths, monkeypatch, no_real_judge):
    """调用异常分支也要有 trace——否则"LLM 挂了"的 case 又没证据可查。"""

    def boom(query):
        raise RuntimeError("LLM down")

    monkeypatch.setattr(run_eval, "_run_v1_chat_with_usage", boom)
    result = run_eval.stage_regression()

    assert result["traces"]
    failed = result["traces"][0]
    assert failed["response_full"] == ""
    assert failed["error"] == "LLM down"
    # 异常分支 detail 照常记录（现有行为不回归）
    assert result["details"][0]["task_success"] is False


def test_retry_saves_flaky_call(tmp_paths, monkeypatch, no_real_judge):
    """退避重试：前 2 次调用失败、第 3 次成功 → attempts=3 且评测通过。

    sleep 被 mock 掉——测试不真等退避；attempts 审计字段进 trace。
    """
    calls = {"n": 0}

    HERO001 = "FOB 和 CIF 的主要区别是什么"

    def flaky(query):
        if query == HERO001:
            calls["n"] += 1
        if query == HERO001 and calls["n"] < 3:
            raise RuntimeError("API 500 抖动")
        # 回答须含 hero_001 的期望关键词（风险转移/运费）才判通过
        # 契约同步：_do_chat 返回 5 元组（含 timing）
        return "重试后成功：风险转移与运费要点", 100, ["检索文档甲"], 0.5, 2.0

    monkeypatch.setattr(run_eval, "_do_chat", flaky)
    monkeypatch.setattr(run_eval.time, "sleep", lambda s: None)

    result = run_eval.stage_regression()
    detail = next(d for d in result["details"] if d["case_id"] == "hero_001")
    trace = next(t for t in result["traces"] if t["case_id"] == "hero_001")

    assert calls["n"] == 3  # 首次 + 2 次重试
    assert trace["attempts"] == 3  # 审计字段落 trace
    assert detail["task_success"] is True
    assert detail["response_snippet"].startswith("重试后成功")


def test_retry_exhausted_marks_fail(tmp_paths, monkeypatch, no_real_judge):
    """4 次调用全失败 → attempts=4、task_success False、error 进 trace。"""
    calls = {"n": 0}

    HERO001 = "FOB 和 CIF 的主要区别是什么"

    def always_down(query):
        if query == HERO001:
            calls["n"] += 1
        if query == HERO001:
            raise RuntimeError("API down")

    monkeypatch.setattr(run_eval, "_do_chat", always_down)
    monkeypatch.setattr(run_eval.time, "sleep", lambda s: None)

    result = run_eval.stage_regression()
    detail = next(d for d in result["details"] if d["case_id"] == "hero_001")
    trace = next(t for t in result["traces"] if t["case_id"] == "hero_001")

    assert calls["n"] == 4  # 首次 + 3 次重试
    assert trace["attempts"] == 4
    assert trace["error"] == "API down"
    assert detail["task_success"] is False


def test_persist_traces_writes_jsonl(tmp_paths, monkeypatch, no_real_judge):
    _patch_chat(monkeypatch)
    stages = {"regression": run_eval.stage_regression()}

    run_eval._persist_traces(stages)

    trace_files = list((tmp_paths / "eval_traces").glob("*.jsonl"))
    assert len(trace_files) == 1
    rec = json.loads(trace_files[0].read_text(encoding="utf-8").strip().splitlines()[0])
    assert rec["response_full"] == "完整回答全文" * 10


def test_judge_trace_stores_context_and_response(tmp_paths, monkeypatch):
    _patch_chat(monkeypatch)

    class _FakeJudge:
        async def score(self, query, context, response):
            from infra.eval.llm_judge import JudgeResult

            return JudgeResult(
                hallucination_score=10.0, faithfulness=10.0,
                usefulness=10.0, reason="ok",
            )

    monkeypatch.setattr("infra.eval.llm_judge.judge", _FakeJudge())
    result = run_eval.stage_judge()

    traces = result["traces"]
    assert len(traces) == len(result["details"])  # judge 成功的每条都有 trace
    first = traces[0]
    assert first["response_full"] == "完整回答全文" * 10
    assert first["context"] == "检索文档甲\n\n检索文档乙"  # judge 看的是实际检索 context
    assert first["hallucination"] == 10.0
    assert result["details"][0]["trace_ref"] == f"judge_{first['run_id']}.jsonl"
