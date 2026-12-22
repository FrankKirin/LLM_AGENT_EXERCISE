"""评测驱动：recall@5（纯检索）→ 回归（全链路）→ judge 抽样。

可复现设计：
- 环境快照自动打印（chunk_size/overlap/separators/embedding/LLM）——防手抄过期
- 明细落 docs/eval_detail.json（机器可读，失败可定位到具体用例）
- 聚合分子分母形式（5/7=71.4%，非空百分比）
- 对抗类 key_contain 为"或"逻辑（三选一命中即通过）——评测器是"且"逻辑，
  此处对 adversarial 类单独处理（不改评测器已验证实现）
- SSE 解析：event: 行配对的结构化 data（meta/citation/usage）跳过，
  只取裸 data: 行（token 流）——否则回答文本混入 JSON 断言全 fail

用法：
    uv run python scripts/run_eval.py --stage recall       # 离线，零 LLM
    uv run python scripts/run_eval.py --stage regression   # 全链路，需 LLM
    uv run python scripts/run_eval.py --stage judge --sample 10
"""

import argparse
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.indexes.bm25 import build_bm25_retriever
from rag.retrieval.vector_retriever import (
    HybridRetriever,
    KeywordRetriever,
    MMRRetriever,
    SemanticRetriever,
)

EVAL_TENANT = "11111111-1111-1111-1111-111111111111"
DETAIL_PATH = Path("docs/eval_detail.json")
REPORT_PATH = Path("docs/eval_report.md")

# judge 兜底断言阈值（faithfulness ≥ 阈值 = 语义等价通过）。
# 校准方法（标注集校准）：18 条用例的预期回答即标注集——跑 judge 看分布，
# 阈值设在已知正确回答的下沿之下，留 judge ±0.5 波动余量。
# 换 judge 模型必须重校（分数分布不可跨模型迁移）。
JUDGE_FAITHFULNESS_THRESHOLD = 7.0


def _load_expect_doc(doc_rel: str) -> str:
    """期望文档全文——judge 的 context（faithfulness 评"忠于期望文档"）。"""
    p = Path("datasets/freight") / doc_rel
    return p.read_text(encoding="utf-8") if p.exists() else ""


def print_env_snapshot() -> dict:
    """环境快照：从常量读，不手抄——参数改了快照自动跟着变。"""
    from capabilities.rag_vector_store import CHUNK_OVERLAP, CHUNK_SIZE, text_splitter
    from infra.settings import settings

    snap = {
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "separators": text_splitter._separators,
        "embedding_model": settings.embedding_model,
        "embedding_endpoint": settings.embedding_base_url,
        "llm_model": settings.llm_model,
        "llm_temperature": "0.1（llm_stream_chat 显式；get_llm 默认 0.1；judge 0.0；基线 RAG 0.3）",
        "data_version": "见 git commit（语料+用例+代码同一 commit）",
    }
    print("== 环境快照（复现前提）==")
    for k, v in snap.items():
        print(f"  {k}: {v}")
    return snap


def load_cases() -> dict[str, list[dict]]:
    """加载三类用例（评测器同路径约定）。"""
    from infra.eval.offline_evaluator import CASE_PATH

    cases = {}
    for case_type in ("hero_case", "long_tail_case", "adversarial_case"):
        fp = Path(CASE_PATH) / f"{case_type}.json"
        with open(fp, encoding="utf-8") as f:
            cases[case_type] = json.load(f)
    return cases


def _store_docs(store) -> list:
    """向量库全部文档（BM25 索引用——BM25 索引跨租户，检索后按 tenant 过滤）。"""
    try:
        got = store._collection.get(include=["documents", "metadatas"])
        from langchain_core.documents import Document

        return [
            Document(page_content=d, metadata=m or {})
            for d, m in zip(got["documents"] or [], got["metadatas"] or [])
        ]
    except Exception:  # noqa: BLE001  评测工具：向量库结构异常时降级为空，不中断评测
        return []


def _parse_sse_tokens(resp) -> str:
    """SSE body → 回答文本：跳过 event: 行配对的结构化 data，只取裸 data: token 行。"""
    out, after_event = [], False
    for ln in resp.text.split("\n"):
        if ln.startswith("event: "):
            after_event = True
            continue
        if ln.startswith("data: "):
            if after_event or "[DONE]" in ln:
                after_event = False  # 结构化事件数据（meta/citation/usage），跳过
                continue
            out.append(ln[6:])
        elif ln.strip():
            after_event = False
    return "".join(out)


def _run_v1_chat(query: str) -> str:
    """调 /v1/chat，返回回答文本（TestClient 缓冲整个 SSE 流）。

    mock：verify_tenant（假租户，合法 UUID——与向量库 tenant 一致）与
    check_token_quota（评测测回答质量，配额是 M2 已验证能力）。
    """
    from unittest.mock import patch

    from starlette.testclient import TestClient

    from main import create_app

    class _FakeTenant:
        id = EVAL_TENANT

    async def _fake_verify(api_key, db):
        return _FakeTenant()

    async def _quota_ok(tenant_id, db):
        return True

    app = create_app()
    client = TestClient(app)
    with patch("infra.middleware.tenant_middleware.verify_tenant", _fake_verify), patch(
        "apps.api.chat_router.check_token_quota", _quota_ok
    ):
        resp = client.post(
            "/v1/chat",
            headers={"X-Tenant-Api-Key": "eval-key"},
            json={
                "user_id": "eval_user",
                "session_id": f"eval_{int(time.time() * 1000)}",
                "query": query,
            },
        )
    return _parse_sse_tokens(resp)


# ==================== 阶段 1：recall@5（纯检索） ====================

def stage_recall() -> dict:
    """recall@5 = 命中用例数/总用例数；命中 = 期望文档 ∈ top5 的 source 元数据。"""
    from capabilities.rag_vector_store import get_vector_store

    cases = load_cases()
    store = get_vector_store()
    semantic_r = SemanticRetriever(vector_store=store)
    keyword_r = KeywordRetriever(bm25_retriever=build_bm25_retriever(_store_docs(store), top_k=5))
    strategies = {
        "semantic": semantic_r,
        "keyword": keyword_r,
        "mmr": MMRRetriever(vector_store=store),
        "hybrid": HybridRetriever(semantic_r, keyword_r),
    }
    details = []
    summary = {}

    for strat_name, retriever in strategies.items():
        hits, total = 0, 0
        for case in cases["hero_case"] + cases["long_tail_case"]:
            total += 1
            try:
                resp = retriever.search(case["query"], top_k=5, tenant_id=EVAL_TENANT)
                top5 = [
                    {
                        "rank": i + 1,
                        "source": r.document.metadata.get("source", "?"),
                        "is_expected": r.document.metadata.get("source", "?").endswith(case["expect"]["doc"]),
                    }
                    for i, r in enumerate(resp.results)
                ]
                hit = any(t["is_expected"] for t in top5)
            except Exception as e:  # noqa: BLE001  单用例检索异常不中断整策略评测
                top5, hit = [], False
                print(f"  {case['case_id']} 检索异常: {e}")

            if hit:
                hits += 1
            details.append({
                "case_id": case["case_id"], "stage": "recall", "strategy": strat_name,
                "query": case["query"], "expect_doc": case["expect"]["doc"],
                "top5": top5, "hit": hit,
            })

        summary[strat_name] = {"hits": hits, "total": total, "rate": hits / total if total else 0}

    print("== 阶段 1：recall@5（纯检索，零 LLM）==")
    for strat, s in summary.items():
        print(f"  {strat}: {s['hits']}/{s['total']} = {s['rate']:.1%}")
    return {"summary": summary, "details": details}


# ==================== 阶段 2：回归（全链路） ====================

def stage_regression() -> dict:
    """全链路回归：/v1/chat → key_contain 断言 + 延迟。

    对抗类为"或"逻辑（key_contain 三选一命中即通过）——诚实划界有多种形态。
    """
    cases = load_cases()
    details = []

    print("== 阶段 2：全链路回归（/v1/chat，需 LLM）==")
    for case_type, case_list in cases.items():
        latencies = []
        passed = 0
        for case in case_list:
            expect = case["expect"]
            t0 = time.time()
            try:
                resp = _run_v1_chat(case["query"])
                latency = round(time.time() - t0, 2)
            except Exception as e:  # noqa: BLE001  单用例调用异常不中断整类评测
                resp, latency = "", 0
                print(f"  {case['case_id']} 调用异常: {e}")

            if case_type == "adversarial_case":
                # "或"逻辑：任一诚实划界词命中即通过（拒答行为是确定性信号，
                # judge 不可靠——评测报告实证 adv_002 诚实拒答被 judge 判"不有用"）
                kw_detail = [{"keyword": k, "hit": k in resp} for k in expect["key_contain"]]
                task_success = any(d["hit"] for d in kw_detail)
            else:
                # "且"逻辑：全部关键词命中（精确值断言免费且确定——8507/UN38.3）
                kw_detail = [{"keyword": k, "hit": k in resp} for k in expect["key_contain"]]
                task_success = all(d["hit"] for d in kw_detail)
                # judge 兜底：字符串未命中时，judge 判回答是否忠于期望文档
                # （hero_002 类：检索命中、LLM 同义改写、字符串 miss 但语义对）
                if not task_success:
                    import asyncio

                    from infra.eval.llm_judge import judge

                    try:
                        result = asyncio.run(judge.score(
                            case["query"], _load_expect_doc(expect["doc"]), resp,
                        ))
                        if result is not None and result.faithfulness >= JUDGE_FAITHFULNESS_THRESHOLD:
                            task_success = True
                            kw_detail.append(
                                {"keyword": f"judge faithfulness={result.faithfulness}", "hit": True}
                            )
                    except Exception as e:  # noqa: BLE001  judge 失败不中断评测
                        print(f"  {case['case_id']} judge 兜底失败: {e}")

            if task_success:
                passed += 1
            latencies.append(latency)
            details.append({
                "case_id": case["case_id"], "stage": "regression",
                "case_type": case_type, "query": case["query"],
                "response_snippet": resp[:120],
                "key_contain_detail": kw_detail,
                "task_success": task_success,
                "latency_sec": latency,
                "is_timeout": latency > expect.get("timeout", 15),
            })
            print(f"  {case['case_id']}: {'✓' if task_success else '✗'} {latency}s")

        lats = sorted(latencies)
        p95 = lats[max(int(len(lats) * 0.95) - 1, 0)] if lats else 0
        print(f"  {case_type}: {passed}/{len(case_list)} = {passed / len(case_list):.1%}  P95={p95}s")

    return {"details": details}


# ==================== 阶段 3：judge 抽样 ====================

def stage_judge(sample: int = 10, seed: int = 42) -> dict:
    """LLM-Judge 抽样评分（judge 主观性写进报告）。"""
    from infra.eval.llm_judge import judge

    cases = load_cases()
    pool = cases["hero_case"][:3] + cases["long_tail_case"][:2] + cases["adversarial_case"][:2]
    rng = random.Random(seed)
    picked = rng.sample(pool, min(sample, len(pool)))
    details = []

    print(f"== 阶段 3：judge 抽样（{len(picked)} 条，种子 {seed}）==")
    scores = {"hallucination": [], "faithfulness": [], "usefulness": []}
    for case in picked:
        try:
            resp = _run_v1_chat(case["query"])
            import asyncio
            result = asyncio.run(judge.score(case["query"], "", resp))
            if result:
                # JudgeResult 属性名与 scores 键名映射（hallucination_score）
                attr = {
                    "hallucination": "hallucination_score",
                    "faithfulness": "faithfulness",
                    "usefulness": "usefulness",
                }
                for dim, bucket in scores.items():
                    bucket.append(getattr(result, attr[dim]))
                details.append({
                    "case_id": case["case_id"], "stage": "judge",
                    "hallucination": result.hallucination_score,
                    "faithfulness": result.faithfulness,
                    "usefulness": result.usefulness,
                })
                print(f"  {case['case_id']}: 幻觉{result.hallucination_score} "
                      f"忠诚{result.faithfulness} 有用{result.usefulness}")
        except Exception as e:  # noqa: BLE001  judge 单条失败不中断抽样
            print(f"  {case['case_id']} judge 失败: {e}")

    summary = {dim: round(sum(v) / len(v), 1) if v else 0 for dim, v in scores.items()}
    print(f"  聚合: 幻觉 {summary['hallucination']} · 忠诚 {summary['faithfulness']} · "
          f"有用性 {summary['usefulness']}")
    return {"summary": summary, "details": details}


# ==================== 报告 ====================

def write_report(env: dict, stages: dict) -> None:
    """报告从落盘明细读全量——分阶段运行时报告不丢已跑阶段。"""
    if DETAIL_PATH.exists():
        try:
            stages = json.loads(DETAIL_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001,S110  明细损坏时用当次 stages 降级
            pass
    """聚合分子分母形式 + 失败诊断（三段式：诊断→动作）。"""
    lines = [
        "# 评测报告",
        "",
        "## 环境快照（复现前提）",
    ]
    for k, v in env.items():
        lines.append(f"- {k}: {v}")
    lines += [
        "", "## 数据重建（3 条命令）",
        "```bash",
        "uv run python scripts/ingest_freight_kb.py --clean",
        "uv run python scripts/ingest_freight_kb.py --tenant 11111111-1111-1111-1111-111111111111",
        "```", "",
    ]

    if "summary" in stages.get("recall", {}):
        lines += ["## 阶段 1：recall@5（纯检索，零 LLM）", ""]
        for strat, s in stages["recall"]["summary"].items():
            lines.append(f"- **{strat}**: {s['hits']}/{s['total']} = {s['rate']:.1%}")
        lines.append("")
        for m in [d for d in stages["recall"]["details"] if not d["hit"]]:
            lines.append(f"- {m['case_id']} miss：期望 `{m['expect_doc']}`，"
                         f"top5 = {[t['source'].split('/')[-1] for t in m['top5']]}")
        lines.append("")

    if stages.get("regression", {}).get("details"):
        lines += ["## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）", ""]
        by_type: dict[str, list] = {}
        for d in stages["regression"]["details"]:
            by_type.setdefault(d["case_type"], []).append(d)
        for ct, ds in by_type.items():
            passed = sum(1 for d in ds if d["task_success"])
            lats = sorted(d["latency_sec"] for d in ds)
            p95 = lats[max(int(len(lats) * 0.95) - 1, 0)] if lats else 0
            lines.append(f"- **{ct}**: {passed}/{len(ds)} = {passed / len(ds):.1%} · P95={p95}s")
        lines.append("")
        for f in [d for d in stages["regression"]["details"] if not d["task_success"]]:
            missed_kw = [k["keyword"] for k in f["key_contain_detail"] if not k["hit"]]
            lines.append(f"- {f['case_id']} fail：未命中关键词 {missed_kw}；"
                         f"回答片段：{f['response_snippet'][:60]}")
        lines.append("")

    if "summary" in stages.get("judge", {}):
        s = stages["judge"]["summary"]
        lines += [
            "## 阶段 3：LLM-Judge 抽样（judge 主观性）", "",
            f"- 幻觉 {s['hallucination']}/10 · 忠诚 {s['faithfulness']}/10 · 有用性 {s['usefulness']}/10", "",
        ]

    lines += [
        "## 诚实边界",
        "- 阶段 1 纯检索零 LLM，数字最稳定",
        "- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）",
        "- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比",
        "- embedding 经 SiliconFlow API，同模型同端点；权重升级可能致 recall 微偏",
        "- 检索质量受 hub 文档（glossary/longdocs 泛化向量）挤压——见 miss 诊断",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n报告已落盘: {REPORT_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["recall", "regression", "judge", "all"], default="all")
    parser.add_argument("--sample", type=int, default=10)
    args = parser.parse_args()

    env = print_env_snapshot()
    stages = {}
    if args.stage in ("recall", "all"):
        stages["recall"] = stage_recall()
    if args.stage in ("regression", "all"):
        stages["regression"] = stage_regression()
    if args.stage in ("judge", "all"):
        stages["judge"] = stage_judge(args.sample)

    # 增量合并：分阶段运行不覆盖已有阶段明细（recall 与 regression 可分开跑后合并）
    existing: dict = {}
    if DETAIL_PATH.exists():
        try:
            existing = json.loads(DETAIL_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001  旧明细损坏时重建，不中断
            existing = {}
    existing.update(stages)
    DETAIL_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"明细已落盘: {DETAIL_PATH}")
    write_report(env, stages)
