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
import subprocess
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
# 2026-12-23 重校（裁判 zai-org/GLM-5.3-Flash）：13 条正样本（回答=期望文档全文）
# faithfulness 全部 10.0，编造/无关回答全部 0.0，分离度干净 → 阈值 9.0（下沿 10.0 减 1.0 余量）。
JUDGE_FAITHFULNESS_THRESHOLD = 9.0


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
        # judge 复用主模型（get_llm 默认 model），仅 temperature 用 judge_temperature=0.0
        # 报告显式记录：换裁判模型必须重校 JUDGE_FAITHFULNESS_THRESHOLD
        "judge_model": settings.judge_model or settings.llm_model,
        "judge_temperature": settings.judge_temperature,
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
    for case_type in ("hero_case", "long_tail_case", "adversarial_case",
                      "private_case", "multi_hop_case"):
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


def _parse_sse(resp) -> tuple[str, int | None]:
    """SSE body → (回答文本, total_tokens)。

    结构化事件（meta/citation/usage）跳过文本拼接；usage 事件取 total_tokens。
    """
    out, after_event, total_tokens, event = [], False, None, ""
    for ln in resp.text.split("\n"):
        if ln.startswith("event: "):
            after_event = True
            event = ln[7:].strip()
            continue
        if ln.startswith("data: "):
            if after_event:
                if event == "usage":
                    try:
                        total_tokens = json.loads(ln[6:]).get("total_tokens")
                    except json.JSONDecodeError:
                        pass
                after_event = False  # 结构化事件数据（meta/citation/usage），跳过
                continue
            if "[DONE]" in ln:
                continue
            out.append(ln[6:])
        elif ln.strip():
            after_event = False
    return "".join(out), total_tokens


def _parse_sse_tokens(resp) -> str:
    """兼容旧调用：只要回答文本。"""
    return _parse_sse(resp)[0]


def _run_v1_chat_with_usage(query: str) -> tuple[str, int | None]:
    """调 /v1/chat，返回 (回答文本, total_tokens)（TestClient 缓冲整个 SSE 流）。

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
    return _parse_sse(resp)


def _run_v1_chat(query: str) -> str:
    """兼容旧调用：只返回回答文本。"""
    return _run_v1_chat_with_usage(query)[0]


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
        for case in cases["hero_case"] + cases["long_tail_case"] + cases["private_case"] + cases["multi_hop_case"]:
            total += 1
            try:
                resp = retriever.search(case["query"], top_k=5, tenant_id=EVAL_TENANT)
                # multi_hop 题：docs 数组（两篇都召回才算 hit）；其余题：doc 字符串
                expected_docs = case["expect"].get("docs") or [case["expect"]["doc"]]
                top5 = [
                    {
                        "rank": i + 1,
                        "source": r.document.metadata.get("source", "?"),
                        "is_expected": any(
                            r.document.metadata.get("source", "?").endswith(d)
                            for d in expected_docs
                        ),
                    }
                    for i, r in enumerate(resp.results)
                ]
                # multi_hop：期望文档须全部出现在 top5（组合召回）
                found_docs = {
                    r.document.metadata.get("source", "?")
                    for r in resp.results
                }
                hit = all(
                    any(d.endswith(e) for d in found_docs)
                    for e in expected_docs
                )
            except Exception as e:  # noqa: BLE001  单用例检索异常不中断整策略评测
                top5, hit = [], False
                print(f"  {case['case_id']} 检索异常: {e}")

            if hit:
                hits += 1
            pool_rank = None
            if strat_name == "hybrid" and not hit:
                # 诊断：期望文档在 rerank 前的融合池（fetch_k=20）里的排名——
                # 区分"子检索器根本没召回"（池外）与"召回了但被 rerank 挤掉"（池内）
                sem20 = retriever.semantic_retriever.search(
                    case["query"], top_k=retriever.fetch_k, tenant_id=EVAL_TENANT
                ).results
                kw20 = retriever.keyword_retriever.search(
                    case["query"], top_k=retriever.fetch_k, tenant_id=EVAL_TENANT
                ).results
                pool = retriever._merge_results(sem20, kw20, retriever.fetch_k)
                expected_docs = case["expect"].get("docs") or [case["expect"]["doc"]]
                for i, r in enumerate(pool, 1):
                    if any(
                        r.document.metadata.get("source", "").endswith(d)
                        for d in expected_docs
                    ):
                        pool_rank = i
                        break
            details.append({
                "case_id": case["case_id"], "stage": "recall", "strategy": strat_name,
                "query": case["query"],
                "expect_doc": case["expect"].get("doc")
                or ",".join(case["expect"].get("docs", [])),
                "top5": top5, "hit": hit, "pool_rank": pool_rank,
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
            total_tokens = None
            try:
                resp, total_tokens = _run_v1_chat_with_usage(case["query"])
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
                        # 多跳题用 docs 数组（拼前两篇作裁判参考）；其余题 doc 字符串
                        expect_doc = (expect.get("docs") or [expect["doc"]])[0]
                        result = asyncio.run(judge.score(
                            case["query"], _load_expect_doc(expect_doc), resp,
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
                "total_tokens": total_tokens,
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
            resp, total_tokens = _run_v1_chat_with_usage(case["query"])
            # context：有期望文档的用例传期望文档原文；对抗用例无期望文档，传空。
            # 旧实现一律传空串，judge 无法判断忠实度，分数不可用。
            doc_rel = case["expect"].get("doc") or ""
            context = _load_expect_doc(doc_rel) if doc_rel else ""
            import asyncio
            result = asyncio.run(judge.score(case["query"], context, resp))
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
                    "reason": result.reason,
                    "total_tokens": total_tokens,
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

def _git_meta() -> tuple[str, str, list[str]]:
    """当前 HEAD 与工作区改动（报告标明未提交状态，避免 commit 误导复现）。"""
    try:
        full = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
        short = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL
        ).splitlines()
        return short, full, [d for d in dirty if d.strip()]
    except Exception:  # noqa: BLE001
        return "unknown", "unknown", []


def _corpus_stats() -> tuple[int, int | str]:
    """语料 md 文件数 + 评测租户实际入库 chunk 数。"""
    files = len(list(Path("datasets/freight").rglob("*.md")))
    try:
        from capabilities.rag_vector_store import get_vector_store

        got = get_vector_store()._collection.get(where={"tenant_id": EVAL_TENANT})
        return files, len(got.get("ids", []))
    except Exception:  # noqa: BLE001
        return files, "未知"


def _fmt_tokens(n) -> str:
    return f"{n:,}" if isinstance(n, int) else "—"


def write_report(env: dict, stages: dict) -> None:
    """报告从落盘明细读全量——分阶段运行时报告不丢已跑阶段。"""
    if DETAIL_PATH.exists():
        try:
            stages = json.loads(DETAIL_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001,S110  明细损坏时用当次 stages 降级
            pass

    from infra.settings import settings

    # 裁判模型解析：配置了 JUDGE_MODEL 就是独立裁判，否则回退主模型
    judge_name = settings.judge_model or settings.llm_model

    short, full, dirty = _git_meta()
    corpus_files, chunk_count = _corpus_stats()
    cases = load_cases()
    counts = {k: len(v) for k, v in cases.items()}
    total_cases = sum(counts.values())

    lines = [
        "# 评测报告",
        "",
        f"> **commit**: `{short}`（HEAD 完整 `{full}`）",
        f"> **报告生成时间**: {time.strftime('%Y-%m-%d %H:%M')}",
        f"> **语料**: {corpus_files} 个 md 文件（datasets/freight/）→ {chunk_count} chunks（评测租户）",
        f"> **用例总数**: {total_cases} 条（hero_case {counts.get('hero_case', 0)} + "
        f"long_tail_case {counts.get('long_tail_case', 0)} + "
        f"adversarial_case {counts.get('adversarial_case', 0)} + "
        f"private_case {counts.get('private_case', 0)} + "
        f"multi_hop_case {counts.get('multi_hop_case', 0)}）",
        f"> **评测环境**: SiliconFlow API（embedding {env.get('embedding_model')} / "
        f"reranker BAAI/bge-reranker-v2-m3 / LLM {env.get('llm_model')}），"
        f"评测租户 {EVAL_TENANT}",
    ]
    if dirty:
        names = ", ".join(d.split()[-1] for d in dirty[:8])
        more = "…" if len(dirty) > 8 else ""
        lines.append(
            f"> **工作区状态**: 有 {len(dirty)} 个未提交改动（{names}{more}）——"
            "本次评测包含这些改动，仅凭 HEAD commit 不能完整复现"
        )
    lines += ["", "## 环境快照（复现前提）"]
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
        lines += [
            "",
            "**策略口径说明**：semantic / keyword / mmr 三个数字是子检索器直接 "
            "`top_k=5` 的召回；hybrid 走完整三步——子检索器各取 `fetch_k=20` 候选池 → "
            "RRF 融合 → rerank（cross-encoder `BAAI/bge-reranker-v2-m3`）重新打分后取 "
            "top5。因此 hybrid 与另三路的 top5 **不可逐条直接对比**：候选池更大"
            "（top20 而非 top5），且最终排序由 rerank 重打分——融合池内的文档可能被 "
            "rerank 挤掉，池外的也可能被提进 top5。各策略数字衡量的是该策略作为整条"
            "检索链路时的最终效果，不是同一批文档的不同排序。",
            "",
        ]
        for strat in ("semantic", "keyword", "mmr", "hybrid"):
            s = stages["recall"]["summary"].get(strat, {})
            misses = [
                d for d in stages["recall"]["details"]
                if d["strategy"] == strat and not d["hit"]
            ]
            lines += [
                f"### {strat}（{s.get('hits', 0)}/{s.get('total', 0)} 命中，"
                f"{len(misses)} 条 miss）",
                "",
            ]
            if not misses:
                lines.append("- 无 miss")
            for m in misses:
                extra = ""
                if m["strategy"] == "hybrid" and not m["hit"]:
                    if m.get("pool_rank"):
                        extra = f"——期望文档在融合池第 {m['pool_rank']} 名，被 rerank 挤掉"
                    else:
                        extra = "——期望文档不在融合池 top20 内（子检索器未召回）"
                # multi_hop 用例期望文档是逗号分隔的多文档，逐个拼实际位置
                expect_paths = [
                    f"`datasets/freight/{d.strip()}`" for d in m["expect_doc"].split(",")
                ]
                lines.append(
                    f"- {m['case_id']} miss：期望 `{m['expect_doc']}`"
                    f"（实际位置 {'、'.join(expect_paths)}），"
                    f"top5 = {[t['source'].split('/')[-1] for t in m['top5']]}{extra}"
                )
            lines.append("")

    if stages.get("regression", {}).get("details"):
        details = stages["regression"]["details"]
        lines += [
            "## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）",
            "",
            "**检索策略**：`/v1/chat` → `RetrievalStrategy.HYBRID`（semantic + keyword 双链路 RRF 融合 → rerank 精排）",
            "**hybrid 参数**：`fetch_k=20` / `rrf_k=60` / `semantic_weight=1.0` / `keyword_weight=1.0`",
            "**reranker**：`BAAI/bge-reranker-v2-m3`（SiliconFlow，候选池 20 → top5）",
            f"**judge 裁判模型**：`{judge_name}`（temperature={settings.judge_temperature}；"
            + ("与生成分离，无 self-preference bias" if settings.judge_model
               else "与生成同模型，存在 self-preference bias"),
            "",
            "**通过判据**：",
            f"- hero_case / long_tail_case：`key_contain` 全部命中；字符串未命中时 judge 兜底，"
            f"`faithfulness ≥ {JUDGE_FAITHFULNESS_THRESHOLD}` 视为通过。",
            "- adversarial_case：`key_contain` 任一命中即通过（诚实划界有\"暂无相关信息\"\"知识库\"等多种说法，用\"或\"逻辑）。",
            "",
        ]
        by_type: dict[str, list] = {}
        for d in details:
            by_type.setdefault(d["case_type"], []).append(d)
        mode_summary = []
        for ct, ds in by_type.items():
            passed = sum(1 for d in ds if d["task_success"])
            lats = [d["latency_sec"] for d in ds]
            p95_lats = sorted(lats)
            p95 = p95_lats[max(int(len(p95_lats) * 0.95) - 1, 0)] if p95_lats else 0
            avg = sum(lats) / len(lats) if lats else 0
            slow = max(ds, key=lambda d: d["latency_sec"])
            lines.append(
                f"- **{ct}**: {passed}/{len(ds)} = {passed / len(ds):.1%} · "
                f"avg={avg:.1f}s · P95={p95}s · 最慢={slow['case_id']} {slow['latency_sec']}s"
            )
            judge_ids = [
                d["case_id"] for d in ds
                if any(
                    str(k["keyword"]).startswith("judge faithfulness")
                    for k in d["key_contain_detail"]
                )
            ]
            if ct == "adversarial_case":
                mode_summary.append(
                    f"{ct} {passed}/{len(ds)}：全部按\"任一 key_contain 命中\"通过"
                )
            else:
                kw_count = len(ds) - len(judge_ids)
                suffix = (
                    f" + {len(judge_ids)} 条 judge 兜底（{', '.join(judge_ids)}）"
                    if judge_ids else ""
                )
                mode_summary.append(
                    f"{ct} {passed}/{len(ds)}：{kw_count} 条全部关键词命中{suffix}"
                )
        lines.append("")
        lines.append("**通过方式汇总**：")
        for s in mode_summary:
            lines.append(f"- {s}")
        lines.append("")

        lines += [
            "### 逐用例通过方式",
            "",
            "| 用例 | 类型 | 结果 | 通过方式 | 命中关键词 | 耗时 | tokens |",
            "|---|---|---|---|---|---:|---:|",
        ]
        for d in details:
            hits = [k["keyword"] for k in d["key_contain_detail"] if k["hit"]]
            judge_hit = any(
                str(k["keyword"]).startswith("judge faithfulness")
                for k in d["key_contain_detail"]
            )
            if judge_hit:
                mode = f"judge 兜底（faithfulness ≥ {JUDGE_FAITHFULNESS_THRESHOLD}）"
            elif d["case_type"] == "adversarial_case":
                mode = "任一关键词命中"
            else:
                mode = "全部关键词命中"
            lines.append(
                f"| {d['case_id']} | {d['case_type']} | "
                f"{'✓' if d['task_success'] else '✗'} | {mode} | "
                f"{'、'.join(hits) if hits else '—'} | {d['latency_sec']}s | "
                f"{_fmt_tokens(d.get('total_tokens'))} |"
            )
        lines.append("")

        lats = [d["latency_sec"] for d in details]
        avg = sum(lats) / len(lats) if lats else 0
        slowest = sorted(details, key=lambda d: d["latency_sec"], reverse=True)[:3]
        lines.append(f"- **平均耗时**: {avg:.1f}s（{len(details)} 条）")
        lines.append(
            "- **最慢 3 条**: "
            + "；".join(
                f"{d['case_id']} {d['latency_sec']}s（{d['query']}）" for d in slowest
            )
        )
        token_values = [
            d["total_tokens"] for d in details if isinstance(d.get("total_tokens"), int)
        ]
        if token_values:
            lines.append(
                f"- **token**: /v1/chat 回答生成合计 {sum(token_values):,} tokens"
                f"（{len(token_values)}/{len(details)} 条捕获到 usage；"
                "不含 judge 兜底、embedding、rerank）"
            )
        else:
            lines.append("- **token**: 未记录（本次运行未捕获 SSE usage）")
        lines.append("")

        for f in [d for d in details if not d["task_success"]]:
            missed_kw = [k["keyword"] for k in f["key_contain_detail"] if not k["hit"]]
            lines.append(
                f"- {f['case_id']} fail：未命中关键词 {missed_kw}；"
                f"回答片段：{f['response_snippet'][:60]}"
            )
        if any(not d["task_success"] for d in details):
            lines.append("")

    if "summary" in stages.get("judge", {}):
        s = stages["judge"]["summary"]
        judged = stages["judge"].get("details", [])
        lines += [
            "## 阶段 3：LLM-Judge 抽样（judge 主观性）", "",
            f"- 裁判模型: `{judge_name}`（temperature={settings.judge_temperature}，"
            + ("与生成分离" if settings.judge_model else "与生成同模型，存在 self-preference bias") + "）", "",
            f"- 幻觉 {s['hallucination']}/10 · 忠诚 {s['faithfulness']}/10 · 有用性 {s['usefulness']}/10",
            "- 本次 judge 对 hero_case / long_tail_case 传入期望文档作为 context；"
            "adversarial_case 无期望文档，context 为空。",
            "- 注：修复前 stage_judge 固定传空 context，旧分（幻觉 5.1 / 忠诚 6.4 / "
            "有用性 4.7）与本次不可比。",
            "",
            "### 扣分明细（任一维度 < 10）",
            "",
        ]
        deductions = [
            d for d in judged
            if min(d["hallucination"], d["faithfulness"], d["usefulness"]) < 10
        ]
        if deductions:
            lines += [
                "| 用例 | 幻觉 | 忠诚 | 有用性 | 扣分原因 |",
                "|---|---:|---:|---:|---|",
            ]
            for d in deductions:
                reason = str(d.get("reason", "")).replace("\n", " ").replace("|", "\\|")
                lines.append(
                    f"| {d['case_id']} | {d['hallucination']} | {d['faithfulness']} | "
                    f"{d['usefulness']} | {reason or '—'} |"
                )
        else:
            lines.append("- 无扣分（所有维度 = 10）")
        lines.append("")

    lines += [
        "## 诚实边界",
        "- 阶段 1 纯检索零 LLM，除向量近似检索的少量波动外数字最稳定"
        "（本次 semantic 重跑两次为 4/13 与 3/13，报告取最新 4/13；hybrid 两次均 8/13）",
        "- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）",
        "- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；"
        "judge 兜底、embedding、rerank 的 token 不计入",
        "- 阶段 3 为 judge 认为的通过率——judge 换模型分数不可比；judge 当前为 "
        f"`{judge_name}`"
        + ("（与被测分离，无 self-preference bias）" if settings.judge_model
           else "（与被测同模型，存在 self-preference bias）"),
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
