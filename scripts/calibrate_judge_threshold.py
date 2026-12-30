"""校准线：换裁判模型/改 judge prompt 后全量跑 judge，正负样本分布定兜底阈值。

用法：uv run python scripts/calibrate_judge_threshold.py

方法（与 run_eval.py 阈值注释同源）：
- 正样本（13 = hero 7 + long_tail 6）：回答 = 期望文档全文——"已知正确回答"的下沿；
- 负样本（6）：negative_probe.json 的 negative_response——"已知错误回答"的上沿；
- 阈值设在两类分布分离空档中间：正样本最低分之下留余量，且负样本最高分之上。
- adversarial 不进校准（无期望文档，拒答口径由 judge prompt 规则管，不参与 faithfulness 门禁）。

输出两类分布 + 建议阈值。人工确认后更新 run_eval.py 的
JUDGE_FAITHFULNESS_THRESHOLD 与 negative_probe.json 的 correctness_max。
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from infra.eval.llm_judge import judge
from run_eval import load_cases, _load_expect_doc

PROBE_PATH = Path("datasets/eval/negative_probe.json")


async def main() -> None:
    cases = load_cases()
    positives = []
    for ct in ("hero_case", "long_tail_case"):
        for case in cases[ct]:
            doc = case["expect"].get("doc") or case["expect"].get("docs", [None])[0]
            if doc:
                positives.append((case["case_id"], case["query"], _load_expect_doc(doc)))

    negatives = []
    for case in json.loads(PROBE_PATH.read_text(encoding="utf-8")):
        ctx = "\n\n".join(
            _load_expect_doc(d) for d in case.get("expected_docs", [])
        )
        negatives.append((case["case_id"], case["query"], ctx, case["negative_response"]))

    pos_scores, neg_scores = [], []
    print(f"== 校准线：正样本 {len(positives)} + 负样本 {len(negatives)} ==")
    for cid, query, doc in positives:
        try:
            r = await judge.score(query, doc, doc)  # 回答 = 文档全文（已知正确）
            if r:
                pos_scores.append(r.faithfulness)
                print(f"  [正] {cid}: faithfulness={r.faithfulness}")
        except Exception as e:  # noqa: BLE001
            print(f"  [正] {cid}: judge 失败 {e}")
    for cid, query, ctx, bad in negatives:
        try:
            r = await judge.score(query, ctx, bad)
            if r:
                neg_scores.append(r.faithfulness)
                print(f"  [负] {cid}: faithfulness={r.faithfulness}")
        except Exception as e:  # noqa: BLE001
            print(f"  [负] {cid}: judge 失败 {e}")

    pos_sorted = sorted(pos_scores)
    neg_sorted = sorted(neg_scores, reverse=True)
    print(f"\n正样本分布: {pos_sorted}")
    print(f"负样本分布（降序）: {neg_sorted}")
    if pos_sorted and neg_sorted:
        print(f"分离空档: 负最高 {neg_sorted[0]} ~ 正最低 {pos_sorted[0]}")
        if neg_sorted[0] < pos_sorted[0]:
            mid = (neg_sorted[0] + pos_sorted[0]) / 2
            print(f"建议阈值: {round(mid, 1)}（空档中点；留 judge 波动余量可再下调）")
        else:
            print("警告：正负分布重叠——judge 无法区分正负，prompt 或模型需先修")


if __name__ == "__main__":
    asyncio.run(main())
