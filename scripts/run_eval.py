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
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.indexes.bm25 import build_bm25_retriever
from rag.retrieval.reranker import rerank_documents
from rag.retrieval.vector_retriever import (
    CLIENT_ALIASES,
    HybridRetriever,
    KeywordRetriever,
    SemanticRetriever,
)
from infra.settings import settings  # 构建点单一配置源（retrieval_pool_k）

EVAL_TENANT = "11111111-1111-1111-1111-111111111111"
DETAIL_PATH = Path("docs/eval_detail.json")
TRACE_DIR = Path("docs/eval_traces")  # 全文 trace（append-only jsonl，与 detail 生命周期分离）
REPORT_PATH = Path("docs/eval_report.md")

# judge 兜底断言阈值（faithfulness ≥ 阈值 = 语义等价通过）。
# 校准方法（标注集校准）：18 条用例的预期回答即标注集——跑 judge 看分布，
# 阈值设在已知正确回答的下沿之下，留 judge ±0.5 波动余量。
# 换 judge 模型必须重校（分数分布不可跨模型迁移）。
# 2026-12-24 校准（裁判 zai-org/GLM-5.3-Flash + 新 prompt 规则"矛盾事实必须显著扣分"）：
# 13 条正样本（回答=期望文档全文）faithfulness 全部 10.0；负样本 5 条（neg_004 超时未计）
# 最高 3.0（neg_001）/ 2.5（neg_003）/ 其余 0.0——新规则让裁判对细微矛盾显著降分。
# 分离空档 3.0~10.0 → 阈值 6.5（空档中点；负样本距阈值 3.5 余量，正样本距 3.5 余量）。
# 换裁判或改 judge prompt 必须重跑 scripts/calibrate_judge_threshold.py 重校。
JUDGE_FAITHFULNESS_THRESHOLD = 6.5


def _norm(s: str) -> str:
    """关键词/回答机械归一化：NFKC（全角→半角）+ 去全部空白 + casefold。

    治格式性差异（mh_002 实证：期望「C 险」、模型写「C险」——语义对字符串 miss）。
    不去标点：HS 编码的点（8507.60）、温度的 ±° 是内容不是格式噪音，
    去标点会制造假阳性（「1.5」→「15」撞无关内容）。
    """
    import unicodedata

    s = unicodedata.normalize("NFKC", s)
    s = "".join(s.split())
    return s.casefold()


def diff_hits(cur: dict[str, bool], old: dict[str, bool]) -> tuple[list[str], list[str]]:
    """两轮明细 diff（方向显式：cur=最新一轮，old=上一轮）。

    返回 (改好, 改坏)：
    - 改好 fixed = 旧 miss ∩ 新 hit（上一轮没检索到，现在检索到了）
    - 改坏 broke = 旧 hit ∩ 新 miss（上一轮命中，现在 miss 了）
    集合运算自证方向——旧实现两个布尔条件互换，标签贴反了一整轮无人发现
    （数据对、标签反），方向由 tests/test_eval_diff.py 钉死。
    """
    old_miss = {c for c, hit in old.items() if not hit}
    old_hit = {c for c, hit in old.items() if hit}
    new_hit = {c for c, hit in cur.items() if hit}
    new_miss = {c for c, hit in cur.items() if not hit}
    return sorted(old_miss & new_hit), sorted(old_hit & new_miss)


def _load_expect_doc(doc_rel: str) -> str:
    """期望文档全文——judge 的 context（faithfulness 评"忠于期望文档"）。"""
    p = Path("datasets/freight") / doc_rel
    return p.read_text(encoding="utf-8") if p.exists() else ""


def print_env_snapshot() -> dict:
    """环境快照：从常量读，不手抄——参数改了快照自动跟着变。"""
    from capabilities.rag_vector_store import CHUNK_OVERLAP, CHUNK_SIZE, text_splitter

    snap = {
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "separators": text_splitter._separators,
        "retrieval_pool_k": settings.retrieval_pool_k,  # BM25 k = HybridRetriever.fetch_k（单一配置源）
        "embedding_model": settings.embedding_model,
        "embedding_endpoint": settings.embedding_base_url,
        "rerank_model": settings.rerank_model,
        "llm_model": settings.llm_model,
        # judge 复用主模型（get_llm 默认 model），仅 temperature 用 judge_temperature=0.0
        # 报告显式记录：换裁判模型必须重校 JUDGE_FAITHFULNESS_THRESHOLD
        "judge_model": settings.judge_model or settings.llm_model,
        "judge_temperature": f"settings.judge_temperature={settings.judge_temperature}（judge 专用）",
        "llm_temperature": "settings.llm_temperature=0.1（主链路：llm_stream_chat 显式传、get_llm 默认、rag_chain）",
        "agent_temperature": f"settings.agent_temperature={settings.agent_temperature}（Agentic/ReAct 基线）",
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


def _parse_sse(
    resp,
) -> tuple[str, int | None, list[str], float | None, float | None]:
    """SSE body → (回答文本, total_tokens, citation_texts, ttft_sec, gen_sec)。

    结构化事件（meta/citation/usage）跳过文本拼接；usage 事件取 total_tokens +
    时延分解（ttft_sec=LLM 首 token 延迟, gen_sec=生成耗时——chat_router 进程内
    打点，区分"首字慢"还是"生成慢"；旧轮次无 timing 字段时两者为 None）；
    citation 事件取 text 字段——实际检索 context（judge 评"忠于实际检索"的数据源）。
    """
    out, after_event, total_tokens, event = [], False, None, ""
    citation_texts: list[str] = []
    ttft_sec: float | None = None
    gen_sec: float | None = None
    for ln in resp.text.split("\n"):
        if ln.startswith("event: "):
            after_event = True
            event = ln[7:].strip()
            continue
        if ln.startswith("data: "):
            if after_event:
                if event == "usage":
                    try:
                        usage_data = json.loads(ln[6:])
                        total_tokens = usage_data.get("total_tokens")
                        ttft_sec = usage_data.get("ttft_sec")
                        gen_sec = usage_data.get("gen_sec")
                    except json.JSONDecodeError:
                        pass
                elif event == "citation":
                    try:
                        citation_texts.append(json.loads(ln[6:]).get("text", ""))
                    except json.JSONDecodeError:
                        pass
                after_event = False  # 结构化事件数据（meta/citation/usage），跳过
                continue
            if "[DONE]" in ln:
                continue
            out.append(ln[6:])
        elif ln.strip():
            after_event = False
    return "".join(out), total_tokens, citation_texts, ttft_sec, gen_sec


def _parse_sse_tokens(resp) -> str:
    """兼容旧调用：只要回答文本。"""
    return _parse_sse(resp)[0]


def _do_chat(query: str) -> tuple[str, int | None, list[str], float | None, float | None]:
    """单次调 /v1/chat（TestClient 缓冲整个 SSE 流）——_run_v1_chat_with_usage 的单次尝试体。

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
    # with 上下文触发 lifespan（init_tables 建表自愈——不带 with 的 TestClient
    # 不跑 lifespan，新库评测会 no such table: token_usage_log）
    with TestClient(app) as client, patch(
        "infra.middleware.tenant_middleware.verify_tenant", _fake_verify
    ), patch("apps.api.chat_router.check_token_quota", _quota_ok):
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


def _run_v1_chat_with_usage(
    query: str, max_attempts: int = 4,
) -> tuple[str, int | None, list[str], float | None, float | None, int]:
    """调 /v1/chat，瞬时失败指数退避重试（首次 + 3 次重试 = 最多 4 次调用，
    sleep 1s → 2s → 4s）——API 抖动不污染评测结果（hero_001 实证：500 一次
    即永久红，报告不完整）。

    返回 (回答文本, total_tokens, citations, ttft_sec, gen_sec, attempts)
    ——attempts 为实际调用次数（审计用：报告可区分"重试救回"与"一次过"）；
    ttft_sec/gen_sec 为 usage 事件扩展字段的时延分解（异常/旧版为 None）。
    latency 口径：调用方 t0 包住整个重试过程，端到端含退避等待（诚实口径）。
    """
    last_err: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return _do_chat(query) + (attempt,)
        except Exception as e:  # noqa: BLE001  评测工具：任何调用异常都值得重试
            last_err = e
            print(f"  调用失败（第 {attempt}/{max_attempts} 次）: {e}")
            if attempt < max_attempts:
                time.sleep(2 ** (attempt - 1))  # 1s → 2s → 4s
    raise last_err  # type: ignore[misc]  # 循环内必然赋值，mypy 需显式声明


def _run_v1_chat(query: str) -> str:
    """兼容旧调用：只返回回答文本。"""
    return _run_v1_chat_with_usage(query)[0]


def _new_run_id() -> str:
    """本轮 trace 文件名 run_id（人眼可读时间戳——字典序=时间序，ls 一眼分新旧）。

    格式 run_YYYYMMDD_HHMMSS（本地时间，与 trace 文件名同源）。
    """
    return f"run_{time.strftime('%Y%m%d_%H%M%S')}"


# ==================== 阶段 1：recall@5（纯检索） ====================

def stage_recall() -> dict:
    """recall@5 = 命中用例数/总用例数；命中 = 期望文档 ∈ top5 的 source 元数据。"""
    from capabilities.rag_vector_store import get_vector_store

    cases = load_cases()
    store = get_vector_store()
    semantic_r = SemanticRetriever(vector_store=store)
    keyword_r = KeywordRetriever(bm25_retriever=build_bm25_retriever(_store_docs(store), top_k=settings.retrieval_pool_k))
    # 消融网格（组件贡献量化）：
    #   1 semantic 裸          ：semantic 20 池 → 直接 top5
    #   2 keyword 裸          ：keyword 20 池 → 直接 top5（rerank 对它零加成，只跑裸版）
    #   3 hybrid+RRF 裸      ：双路 20 池 → RRF 融合 → 直接 top5（无 rerank）
    #   4 semantic+rerank     ：semantic 20 池 → rerank → top5
    #   5 hybrid+RRF+rerank   ：双路融合池 → rerank → top5（完整链路）
    strategies: dict[str, tuple[str, object]] = {
        "semantic": ("bare", semantic_r),
        "keyword": ("bare", keyword_r),
        "hybrid_rgf": ("bare_hybrid", HybridRetriever(semantic_r, keyword_r)),
        "semantic_rerank": ("rerank", semantic_r),
        "hybrid_rerank": ("rerank", HybridRetriever(semantic_r, keyword_r)),
    }
    details = []
    summary = {}
    run_id = _new_run_id()

    def _pool_of(mode: str, retriever, query: str) -> list:
        """20 候选池：裸单路 = 子检索器 top20；裸 hybrid = 双路 RRF 融合池。"""
        if mode == "bare_hybrid":
            sem20 = retriever.semantic_retriever.search(
                query, top_k=retriever.fetch_k, tenant_id=EVAL_TENANT
            ).results
            kw20 = retriever.keyword_retriever.search(
                query, top_k=retriever.fetch_k, tenant_id=EVAL_TENANT
            ).results
            return list(retriever._merge_results(sem20, kw20, retriever.fetch_k))
        return list(retriever.search(query, top_k=20, tenant_id=EVAL_TENANT).results)

    for strat_name, (mode, retriever) in strategies.items():
        hits5, hits20, total = 0, 0, 0
        latencies = []
        for case in cases["hero_case"] + cases["long_tail_case"] + cases["private_case"] + cases["multi_hop_case"]:
            total += 1
            expected_docs = case["expect"].get("docs") or [case["expect"]["doc"]]
            t0 = time.perf_counter()
            try:
                pool = _pool_of(mode, retriever, case["query"])
                if mode == "rerank":
                    ranked = rerank_documents(
                        case["query"], [r.document for r in pool], 5
                    )
                    from rag.schemas.retrieval import RetrievalResult

                    resp_results = [
                        RetrievalResult(
                            document=d, rank=i + 1, strategy=strat_name,
                            metadata=d.metadata,
                        )
                        for i, d in enumerate(ranked)
                    ]
                else:
                    resp_results = pool[:5]
                latency = round(time.perf_counter() - t0, 3)
            except Exception as e:  # noqa: BLE001  单用例检索异常不中断整策略评测
                pool, resp_results, latency = [], [], 0
                print(f"  {case['case_id']} 检索异常: {e}")

            # 双指标：hit20（池内召回）/ hit5（top5 交付）
            pool_sources = [
                r.document.metadata.get("source", "?") for r in pool
            ]
            top5_sources = [
                r.document.metadata.get("source", "?") for r in resp_results
            ]
            hit20 = all(
                any(s.endswith(d) for s in pool_sources) for d in expected_docs
            )
            top5 = [
                {
                    "rank": i + 1,
                    "source": r.document.metadata.get("source", "?"),
                    "is_expected": any(
                        r.document.metadata.get("source", "?").endswith(d)
                        for d in expected_docs
                    ),
                }
                for i, r in enumerate(resp_results)
            ]
            hit5 = all(
                any(s.endswith(d) for s in top5_sources) for d in expected_docs
            )
            # 逐篇排名：多跳题每篇期望文档各自的池内排名 + rerank 后最终位置
            # （单文档题退化为单值）
            pool_ranks = [
                next((i for i, s in enumerate(pool_sources, 1)
                       if s.endswith(d)), None)
                for d in expected_docs
            ]
            final_ranks = [
                next((i for i, s in enumerate(top5_sources, 1)
                       if s.endswith(d)), None)
                for d in expected_docs
            ]
            pool_rank = pool_ranks[0] if pool_ranks else None

            if hit5:
                hits5 += 1
            if hit20:
                hits20 += 1
            latencies.append(latency)
            details.append({
                "run_id": run_id,
                "case_id": case["case_id"], "stage": "recall", "strategy": strat_name,
                "query": case["query"],
                "expect_doc": case["expect"].get("doc")
                or ",".join(case["expect"].get("docs", [])),
                "top5": top5, "hit": hit5, "hit20": hit20,
                "pool_rank": pool_rank,
                "pool_ranks": pool_ranks, "final_ranks": final_ranks,
                "latency_sec": latency,
            })

        lats = sorted(latencies)
        p95 = lats[max(int(len(lats) * 0.95) - 1, 0)] if lats else 0
        summary[strat_name] = {
            "hits5": hits5, "hits20": hits20, "total": total,
            "rate5": hits5 / total if total else 0,
            "rate20": hits20 / total if total else 0,
            "lat_avg": round(sum(lats) / len(lats), 2) if lats else 0,
            "lat_p95": p95,
        }

    print("== 阶段 1：recall@5 / recall@20（纯检索，零 LLM）==")
    for strat, s in summary.items():
        print(f"  {strat}: @5 {s['hits5']}/{s['total']} = {s['rate5']:.1%}"
              f" | @20 {s['hits20']}/{s['total']} = {s['rate20']:.1%}"
              f" | 耗时 avg {s['lat_avg']}s P95 {s['lat_p95']}s")
    return {"summary": summary, "details": details}


# ==================== 阶段 2：回归（全链路） ====================

def stage_regression() -> dict:
    """全链路回归：/v1/chat → key_contain 断言 + 延迟。

    对抗类为"或"逻辑（key_contain 三选一命中即通过）——诚实划界有多种形态。
    """
    cases = load_cases()
    details = []
    traces = []  # 全文 trace（_persist_traces 落盘；detail JSON 保持轻量）
    run_id = _new_run_id()

    print("== 阶段 2：全链路回归（/v1/chat，需 LLM）==")
    for case_type, case_list in cases.items():
        latencies = []
        passed = 0
        for case in case_list:
            expect = case["expect"]
            t0 = time.time()
            max_attempts_default = 4  # 与 _run_v1_chat_with_usage 默认值同源（异常分支审计用）
            total_tokens = None
            ttft_sec = gen_sec = None  # 异常分支/旧版 SSE 无 timing 字段 → None
            try:
                resp, total_tokens, citations, ttft_sec, gen_sec, attempts = (
                    _run_v1_chat_with_usage(case["query"],)
                )
                latency = round(time.time() - t0, 2)
            except Exception as e:  # noqa: BLE001  单用例调用异常不中断整类评测
                resp, latency, attempts = "", 0, max_attempts_default
                print(f"  {case['case_id']} 调用异常（{attempts} 次尝试均失败）: {e}")
                traces.append({
                    "run_id": run_id, "case_id": case["case_id"],
                    "query": case["query"], "response_full": "",
                    "context": "", "error": str(e),
                    "latency_sec": latency, "total_tokens": None,
                    "ttft_sec": None, "gen_sec": None,
                    "attempts": attempts,
                })
            else:
                traces.append({
                    "run_id": run_id, "case_id": case["case_id"],
                    "query": case["query"], "response_full": resp,
                    # 实际检索 context（citation 事件 text 拼接）——judge 兜底/复评的数据源
                    "context": "\n\n".join(citations),
                    "latency_sec": latency, "total_tokens": total_tokens,
                    # 时延分解：ttft_sec=LLM 首 token 延迟, gen_sec=生成耗时
                    "ttft_sec": ttft_sec, "gen_sec": gen_sec,
                    "attempts": attempts,
                })

            if case_type == "adversarial_case":
                # "或"逻辑：任一诚实划界词命中即通过（拒答行为是确定性信号，
                # judge 不可靠——评测报告实证 adv_002 诚实拒答被 judge 判"不有用"）
                kw_detail = [{"keyword": k, "hit": _norm(k) in _norm(resp)} for k in expect["key_contain"]]
                task_success = any(d["hit"] for d in kw_detail)
            else:
                # "且"逻辑：全部关键词命中（精确值断言免费且确定——8507/UN38.3）
                kw_detail = [{"keyword": k, "hit": _norm(k) in _norm(resp)} for k in expect["key_contain"]]
                task_success = all(d["hit"] for d in kw_detail)
            # 负面断言：key_not_contain 中任一关键词出现即判失败（防幻觉模板）
            not_contain = expect.get("key_not_contain", [])
            if not_contain:
                neg_hits = [k for k in not_contain if _norm(k) in _norm(resp)]
                if neg_hits:
                    task_success = False
                    kw_detail.append({"keyword": f"negative_hit: {neg_hits}", "hit": False})

            # judge 兜底：字符串未命中时，judge 判回答是否忠于期望文档
            # （hero_002 类：检索命中、LLM 同义改写、字符串 miss 但语义对；
            #  mh_004 实证 bug：兜底此前嵌在 not_contain 块内——无 key_not_contain
            #  的用例（mh_002/mh_004）永不触发，语义对的 miss 白白判 fail）
            # adversarial 豁免保持既有口径：judge 对诚实拒答不可靠（adv_002 实证）
            if not task_success and case_type != "adversarial_case":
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

            # 客户隔离泄漏检查（全局自动推导）：query 未提及客户别名 → 回答不得
            # 引用该客户专属条款（mh_001 实证：通用 FOB 问题串台引用 Acme SOP）。
            # query 提到客户（priv_004 类）→ 自动豁免。确定性检查，不走 judge。
            # 按客户聚合（mentioned 集合与 apply_scope_filter 同口径）——
            # 按别名逐个查会误杀"写了 acme 但没写 acme logistics"的用例。
            mentioned = {
                cid for alias, cid in CLIENT_ALIASES.items()
                if alias in case["query"].lower()
            }
            for cid in set(CLIENT_ALIASES.values()):
                if cid not in mentioned and cid in resp.lower():
                    task_success = False
                    kw_detail.append({"keyword": f"泄漏检查（{cid}）", "hit": False})
                    print(f"  {case['case_id']} 泄漏：回答引用了客户 {cid} 专属条款")
                    break

            if task_success:
                passed += 1
            latencies.append(latency)
            details.append({
                "case_id": case["case_id"], "stage": "regression",
                "case_type": case_type, "query": case["query"],
                "response_snippet": resp[:120],
                "trace_ref": f"regression_{run_id}.jsonl",
                "key_contain_detail": kw_detail,
                "task_success": task_success,
                "latency_sec": latency,
                "ttft_sec": ttft_sec,
                "gen_sec": gen_sec,
                "total_tokens": total_tokens,
                "is_timeout": latency > expect.get("timeout", 15),
            })
            print(f"  {case['case_id']}: {'✓' if task_success else '✗'} {latency}s")

        lats = sorted(latencies)
        p95 = lats[max(int(len(lats) * 0.95) - 1, 0)] if lats else 0
        print(f"  {case_type}: {passed}/{len(case_list)} = {passed / len(case_list):.1%}  P95={p95}s")

    return {"details": details, "traces": traces}


# ==================== 阶段 3：judge 抽样 ====================

def stage_judge(sample: int = 10, seed: int = 42) -> dict:
    """LLM-Judge 抽样评分（趋势线：观察系统变好变坏，不是门禁）。

    显式 case_id 配额——文件里重排/加 case 不改变抽样成员（旧实现按"文件前
    前 N 条"切片，样本静默漂移，两轮分数不可比）。seed 保留签名兼容，不再
    决定选谁。
    """
    from infra.eval.llm_judge import judge

    cases = load_cases()
    JUDGE_QUOTA: dict[str, list[str]] = {
        "hero_case": ["hero_001", "hero_002", "hero_003"],
        "long_tail_case": ["lt_001", "lt_002"],
        "adversarial_case": ["adv_001", "adv_002"],
        "private_case": ["priv_001", "priv_002"],
        "multi_hop_case": ["mh_001", "mh_002"],
    }
    by_id = {
        c["case_id"]: (ct, c)
        for ct, lst in cases.items()
        for c in lst
    }
    picked = [
        by_id[cid]
        for lst in JUDGE_QUOTA.values()
        for cid in lst
        if cid in by_id
    ][:sample]
    details = []
    traces = []  # 全文 trace（含当时 judge context——复评口径争议的证据）
    run_id = _new_run_id()

    print(f"== 阶段 3：judge 抽样（{len(picked)} 条，趋势线）==")
    scores = {"hallucination": [], "faithfulness": [], "usefulness": []}
    by_type: dict[str, dict[str, list]] = {}
    for case_type, case in picked:
        bucket = by_type.setdefault(
            case_type, {"hallucination": [], "faithfulness": [], "usefulness": [], "details": []}
        )
        try:
            resp, total_tokens, citations, ttft_sec, gen_sec, attempts = (
                _run_v1_chat_with_usage(case["query"],)
            )
            # context = 实际检索 context（SSE citation 事件 text 拼接）——judge 评
            # "忠于实际检索到的文档"（RAGAS 主流口径：生成层忠实度，检索质量归 recall 阶段）。
            # 生成分支用例（adv_004 类）无检索 → citations 空 → context 空——真实情况。
            # 口径史：修复前传空串（旧分 5.1/6.4/4.7 不可用）→ #11 期望文档 →
            # 本次切实际检索口径，新旧分不可比。
            context = "\n\n".join(citations)
            trace = {
                "run_id": run_id, "case_id": case["case_id"],
                "query": case["query"], "context": context,
                "response_full": resp, "total_tokens": total_tokens,
                # 时延分解：ttft_sec=LLM 首 token 延迟, gen_sec=生成耗时
                "ttft_sec": ttft_sec, "gen_sec": gen_sec,
                "attempts": attempts,
            }
            import asyncio

            result = asyncio.run(judge.score(case["query"], context, resp))
            if result:
                trace.update({
                    "hallucination": result.hallucination_score,
                    "faithfulness": result.faithfulness,
                    "usefulness": result.usefulness,
                    "reason": result.reason,
                })
                traces.append(trace)
                # JudgeResult 属性名与 scores 键名映射（hallucination_score）
                attr = {
                    "hallucination": "hallucination_score",
                    "faithfulness": "faithfulness",
                    "usefulness": "usefulness",
                }
                for dim, a in attr.items():
                    scores[dim].append(getattr(result, a))
                    bucket[dim].append(getattr(result, a))
                detail = {
                    "case_id": case["case_id"], "stage": "judge",
                    "hallucination": result.hallucination_score,
                    "faithfulness": result.faithfulness,
                    "usefulness": result.usefulness,
                    "reason": result.reason,
                    "total_tokens": total_tokens,
                    "trace_ref": f"judge_{run_id}.jsonl",
                }
                details.append(detail)
                bucket["details"].append(detail)
                print(f"  [{case_type}] {case['case_id']}: "
                      f"幻觉{result.hallucination_score} "
                      f"忠诚{result.faithfulness} 有用{result.usefulness}")
        except Exception as e:  # noqa: BLE001  judge 单条失败不中断抽样
            print(f"  {case['case_id']} judge 失败: {e}")

    summary = {dim: round(sum(v) / len(v), 1) if v else 0 for dim, v in scores.items()}
    print(f"  聚合（参考值）: 幻觉 {summary['hallucination']} · "
          f"忠诚 {summary['faithfulness']} · 有用性 {summary['usefulness']}")
    return {
        "summary": summary,  # 总均值降级为参考值——按类型分组见 by_type
        "by_type": {
            ct: {
                "summary": {dim: round(sum(v) / len(v), 1) if v else 0
                            for dim, v in b.items() if dim != "details"},
                "details": b["details"],
            }
            for ct, b in by_type.items()
        },
        "details": details,
        "traces": traces,
    }


# ==================== trace 落盘 ====================

def _persist_traces(stages: dict) -> None:
    """阶段全文 trace 落盘（docs/eval_traces/<stage>_<run_id>.jsonl，append-only）。

    trace 与 detail 生命周期分离：报告轻量可 diff，证据单独存可复盘
    （judge 分数争议拿旧 trace 免费换口径复评，不重跑 agent）。
    trace 是增强不是门禁——写失败只告警，不中断评测。
    """
    for stage in ("regression", "judge"):
        traces = stages.get(stage, {}).get("traces") or []
        if not traces:
            continue
        path = TRACE_DIR / f"{stage}_{traces[0].get('run_id', 'unknown')}.jsonl"
        try:
            TRACE_DIR.mkdir(parents=True, exist_ok=True)  # 首轮运行目录尚不存在
            with open(path, "a", encoding="utf-8") as f:
                for t in traces:
                    f.write(json.dumps(t, ensure_ascii=False) + "\n")
            print(f"trace 已落盘: {path}（{len(traces)} 条）")
        except OSError as e:  # noqa: BLE001  trace 写失败不中断评测
            print(f"  trace 写盘失败（不中断评测）: {e}")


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

    # 本轮数据来源（报告自证口径——trace_ref 可读后直接可核对）
    src_runs = []
    for _stage in ("regression", "judge"):
        _refs = sorted({
            d.get("trace_ref", "") for d in stages.get(_stage, {}).get("details", [])
            if d.get("trace_ref")
        })
        if _refs:
            src_runs.append(f"{_stage} {_refs[-1]}")

    lines = [
        "# 评测报告",
        "",
        f"> **commit**: `{short}`（HEAD 完整 `{full}`）",
        f"> **报告生成时间**: {time.strftime('%Y-%m-%d %H:%M')}",
        f"> **本轮数据来源**: {' · '.join(src_runs)}" if src_runs else "",
        f"> **语料**: {corpus_files} 个 md 文件（datasets/freight/）→ {chunk_count} chunks（评测租户）",
        f"> **用例总数**: {total_cases} 条（hero_case {counts.get('hero_case', 0)} + "
        f"long_tail_case {counts.get('long_tail_case', 0)} + "
        f"adversarial_case {counts.get('adversarial_case', 0)} + "
        f"private_case {counts.get('private_case', 0)} + "
        f"multi_hop_case {counts.get('multi_hop_case', 0)}）",
        f"> **评测环境**: 生成 LLM `{env.get('llm_model')}` @ `{settings.llm_base_url}`；"
        f"embedding {env.get('embedding_model')} / reranker {env.get('rerank_model')}"
        f"（SiliconFlow）；judge `{judge_name}` @ `{settings.judge_base_url or settings.llm_base_url}`；"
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
        lines += ["## 阶段 1：recall@5 / recall@20（纯检索，零 LLM）", ""]
        for strat, s in stages["recall"]["summary"].items():
            lines.append(
                f"- **{strat}**: @5 {s['hits5']}/{s['total']} = {s['rate5']:.1%}"
                f" | @20 {s['hits20']}/{s['total']} = {s['rate20']:.1%}"
                f" | 耗时 avg {s['lat_avg']}s P95 {s['lat_p95']}s"
            )
        lines += [
            "**策略口径说明（消融网格）**：五策略同一结构——子检索器取 "
            "`fetch_k=20` 候选池；裸版（semantic/keyword/hybrid_rgf）直接取池前 5，"
            "rerank 版（semantic_rerank/hybrid_rerank）经 cross-encoder "
            f"（`{env.get('rerank_model')}`）重新打分后取 top5。组件差值："
            "semantic_rerank − semantic = rerank 对单路的贡献；"
            "hybrid_rerank − hybrid_rgf = rerank 对双路的贡献；"
            "hybrid_rgf − semantic = 融合（keyword 一路）的贡献。",
            "",
        ]

        recall_details = stages["recall"]["details"]
        # .get 防御：旧格式明细（无 run_id）不参与 diff——只认带 run_id 的记录
        runs = sorted({d.get("run_id") for d in recall_details if d.get("run_id")})

        # 与上一轮 diff（改好/改坏定位——明细带 run_id，集合运算）
        if len(runs) >= 2:
            latest, prev = runs[-1], runs[-2]
            lines += [f"### 与上一轮 diff（{latest} vs {prev}）", ""]
            for strat in ("semantic", "keyword", "hybrid_rgf",
                        "semantic_rerank", "hybrid_rerank"):
                cur = {d["case_id"]: d["hit"] for d in recall_details
                       if d.get("strategy") == strat and d.get("run_id") == latest}
                old = {d["case_id"]: d["hit"] for d in recall_details
                       if d.get("strategy") == strat and d.get("run_id") == prev}
                fixed, broke = diff_hits(cur, old)  # (改好, 改坏)——方向见 diff_hits docstring
                if broke or fixed:
                    lines.append(f"- **{strat}**：改坏 {len(broke)} 条（{broke or '无'}）"
                             f" / 改好 {len(fixed)} 条（{fixed or '无'}）")
            lines.append("")

        latest_run = runs[-1] if runs else None
        for strat in ("semantic", "keyword", "hybrid_rgf",
                      "semantic_rerank", "hybrid_rerank"):
            s = stages["recall"]["summary"].get(strat, {})
            # miss 只取最新一轮（run_id 标记——跨轮不再混叠）
            misses = [
                d for d in recall_details
                if d.get("strategy") == strat and d.get("run_id") == latest_run
                and not d.get("hit", False)
            ]
            lines += [
                f"### {strat}（@5 {s.get('hits5', 0)}/{s.get('total', 0)}，"
                f"{len(misses)} 条 miss）",
                "",
            ]
            if not misses:
                lines.append("- 无 miss")
            for m in misses:
                # 逐篇诊断（不分 hit20 与否）：每篇期望文档的池内排名 + rerank 后
                # 最终位置；全部不在池时追加"子检索器未召回"分诊
                exp_docs = m["expect_doc"].split(",")
                pool_ranks = m.get("pool_ranks") or [m.get("pool_rank")] * len(exp_docs)
                final_ranks = m.get("final_ranks") or [None] * len(exp_docs)
                parts = []
                for doc, pr, fr in zip(exp_docs, pool_ranks, final_ranks):
                    in_pool = f"池内第 {pr} 名" if pr else "不在池内"
                    if fr:
                        parts.append(
                            f"{doc.split('/')[-1]}：{in_pool}"
                            f" → 最终 top5 第 {fr} 名"
                        )
                    else:
                        parts.append(
                            f"{doc.split('/')[-1]}：{in_pool}，未进最终 top5"
                        )
                if all(pr is None for pr in pool_ranks):
                    extra = "—— " + "；".join(parts) + "（子检索器未召回）"
                else:
                    extra = "—— " + "；".join(parts)
                lines.append(
                    f"- {m['case_id']} miss：期望 `{m['expect_doc']}`"
                    f"，top5 = {[t['source'].split('/')[-1] for t in m['top5']]}{extra}"
                )
            lines.append("")

    if stages.get("regression", {}).get("details"):
        details = stages["regression"]["details"]
        lines += [
            "## 阶段 2：全链路回归（/v1/chat，LLM 波动 ±5%）",
            "",
            "> 数据来源：上一次 `--stage regression` 运行（阶段 1 为最新一轮 recall，"
            "各阶段独立更新——跨阶段数字不来自同一次运行）",
            "",
            "**检索策略**：`/v1/chat` → `RetrievalStrategy.HYBRID`（semantic + keyword 双链路 RRF 融合 → rerank 精排）",
            "**hybrid 参数**：`fetch_k=20` / `rrf_k=60` / `semantic_weight=1.0` / `keyword_weight=1.0`",
            f"**reranker**：`{env.get('rerank_model')}`（SiliconFlow，候选池 20 → top5）",
            f"**judge 裁判模型**：`{judge_name}`（temperature={settings.judge_temperature}；"
            + ("与生成分离，无 self-preference bias" if settings.judge_model
               else "与生成同模型，存在 self-preference bias"),
            "",
            "**通过判据**：",
            f"- hero_case / long_tail_case：`key_contain` 全部命中；字符串未命中时 judge 兜底，"
            f"`faithfulness ≥ {JUDGE_FAITHFULNESS_THRESHOLD}` 视为通过。",
            "- adversarial_case：`key_contain` 任一命中即通过（诚实划界有\"暂无相关信息\"\"知识库\"等多种说法，用\"或\"逻辑）。",
            "- 客户隔离泄漏检查：query 未提及客户别名时，回答不得引用该客户专属条款（全局自动检查；query 提到客户自动豁免）。",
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
                suffix = (
                    f" + {len(judge_ids)} 条 judge 兜底（{', '.join(judge_ids)}）"
                    if judge_ids else ""
                )
                fail_count = len(ds) - passed
                mode_summary.append(
                    f"{ct} {passed}/{len(ds)}：{passed - len(judge_ids)} 条关键词命中"
                    + (f"，{fail_count} 条未过（见 fail 明细）" if fail_count else "")
                    + suffix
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
                f"{d['case_id']} {d['latency_sec']}s"
                + (
                    f"（首字 {d['ttft_sec']}s / 生成 {d['gen_sec']}s）"
                    if d.get("ttft_sec") is not None else ""
                )
                + f"（{d['query']}）"
                for d in slowest
            )
        )
        lines.append(
            "- **时延分解**: 首字延迟 `ttft_sec`（LLM 请求发起→首 token）与生成耗时 "
            "`gen_sec`（首 token→流结束）来自 usage 事件扩展字段（chat_router 进程内 "
            "perf_counter 打点，仅覆盖 LLM 流式段，不含检索/记忆/前置）；旧轮次无此字段"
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
            "## 阶段 3：LLM-Judge 抽样（趋势线——观察非门禁；按类型分组）", "",
            "> 数据来源：上一次 `--stage judge` 运行（配额按 case_id 钉死，两轮可比；"
            "judge 换模型分数不可比）",
            f"- 裁判模型: `{judge_name}`（temperature={settings.judge_temperature}，"
            + ("与生成分离" if settings.judge_model else "与生成同模型，存在 self-preference bias") + "）", "",
            f"- 总均值（参考值）: 幻觉 {s['hallucination']}/10 · "
            f"忠诚 {s['faithfulness']}/10 · 有用性 {s['usefulness']}/10",
        ]
        # 按类型分组（缺陷 2 修复：不同题型不混均值——mh 长任务不稀释 hero 短任务）
        for ct, b in stages["judge"].get("by_type", {}).items():
            bs = b["summary"]
            lines.append(
                f"  - **{ct}**: 幻觉 {bs['hallucination']}/10 · "
                f"忠诚 {bs['faithfulness']}/10 · 有用性 {bs['usefulness']}/10"
            )
        lines += [
            "- 本次 judge 传入**实际检索 context**（SSE citation 事件 text 拼接 top5——"
            "agent 实际看到的参考文档；RAGAS 主流口径：评生成层忠实度，检索质量归 recall 阶段）；"
            "生成分支用例（adv_004 类）无检索，context 为空（口径：拒答=正确行为，"
            "judge prompt 已加该规则，有用性不因拒答扣分）。",
            "- 注：judge context 口径变更史——修复前固定传空（旧分 幻觉 5.1 / 忠诚 6.4 / "
            "有用性 4.7 不可比）→ #11 传期望文档原文 → 本次切实际检索 context，"
            "新旧分不可比。",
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
        "- 阶段 1 纯检索零 LLM，同配置下数字可精确复现；rerank 依赖 SiliconFlow API，"
        "服务/权重抖动时 fail-safe 退回原序——两轮变化见 diff 段",
        "- 阶段 2 含 LLM 波动（temperature 0.1，同用例两次运行 ±5%）",
        "- 阶段 2 的 token 来自 SSE usage 的 total_tokens，仅含 /v1/chat 回答生成；"
        "judge 兜底、embedding、rerank 的 token 不计入",
        "- 阶段 2 的时延分解（ttft_sec/gen_sec）为 chat_router 进程内时钟打点，"
        "只拆 LLM 流式段（首字 vs 生成）；检索/记忆/前置耗时由 "
        "latency_sec − (ttft_sec+gen_sec) 反推",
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
    # recall 明细跨轮累积（run_id 区分轮次——diff 机制的前提）；
    # 其余阶段整体替换；summary 始终取最新一轮
    if "details" in stages.get("recall", {}):
        existing.setdefault("recall", {})["details"] = existing.get("recall", {}).get(
            "details", []
        ) + stages["recall"]["details"]
        existing["recall"]["summary"] = stages["recall"]["summary"]
        stages["recall"] = existing["recall"]
    _persist_traces(stages)  # 全文 trace 先落盘（增强非门禁，失败只告警）
    for _stage in ("regression", "judge"):
        stages.get(_stage, {}).pop("traces", None)  # detail JSON 保持轻量——trace 不进明细
    existing.update(stages)
    DETAIL_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"明细已落盘: {DETAIL_PATH}")
    write_report(env, stages)
