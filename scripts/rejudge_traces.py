"""trace 复评器：judge 分数争议时，拿旧 trace 免费换裁判/换口径重打分。

不重跑 agent——judge trace 里存了当时的 query/context/response_full，
直接喂给 judge.score 重打分即可（换裁判模型或换 context 口径都行）。
context = 实际检索 context（SSE citation 事件 text 拼接，#17 起口径）。
典型场景：旧 trace（#17 前为期望文档/空口径）用 --context 补传实际检索
文档复评一次，验证分数差异是不是口径问题而非回答问题。

用法：
    uv run python scripts/rejudge_traces.py docs/eval_traces/judge_run_xxx.jsonl
    uv run python scripts/rejudge_traces.py docs/eval_traces/judge_run_xxx.jsonl \
        --context datasets/freight/hs_codes/lithium_battery.md   # 换口径复评
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from infra.eval.llm_judge import judge


async def _rescore(query: str, context: str, response: str):
    return await judge.score(query, context, response)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("trace", type=Path, help="judge trace jsonl（docs/eval_traces/）")
    parser.add_argument("--context", type=Path, default=None,
                        help="覆盖 trace 里存的 context（换口径复评，如补传检索文档）")
    parser.add_argument("--out", type=Path, default=None,
                        help="输出路径（默认 rejudge_<原文件名>.jsonl）")
    args = parser.parse_args()

    if not args.trace.exists():
        sys.exit(f"trace 不存在: {args.trace}")

    records = [
        json.loads(ln)
        for ln in args.trace.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    override_ctx = args.context.read_text(encoding="utf-8") if args.context else None
    out = args.out or args.trace.with_name(f"rejudge_{args.trace.stem}.jsonl")

    rows = []
    for rec in records:
        cid = rec.get("case_id", "?")
        if not rec.get("response_full"):
            print(f"  {cid}: 无回答全文，跳过")
            continue
        ctx = override_ctx if override_ctx is not None else rec.get("context", "")
        res = asyncio.run(_rescore(rec["query"], ctx, rec["response_full"]))
        row = {
            "case_id": cid,
            "query": rec["query"],
            "old": {k: rec.get(k) for k in ("hallucination", "faithfulness", "usefulness")},
            "context": "override" if override_ctx is not None else "stored",
        }
        if res is None:
            row["new"] = None
            print(f"  {cid}: judge 返回 None（解析失败），记 null")
        else:
            row["new"] = {
                "hallucination": res.hallucination_score,
                "faithfulness": res.faithfulness,
                "usefulness": res.usefulness,
                "reason": res.reason,
            }
            print(
                f"  {cid}: 旧 {row['old']['hallucination']}/{row['old']['faithfulness']}"
                f"/{row['old']['usefulness']} → 新 {res.hallucination_score}"
                f"/{res.faithfulness}/{res.usefulness}"
            )
        rows.append(row)

    with open(out, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"复评结果: {out}（{len(rows)} 条）")


if __name__ == "__main__":
    main()
