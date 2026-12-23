"""负样本探针：验证 judge 阈值能否拦住错误回答（阈值校验，不是系统回归）。

用法：uv run python scripts/run_negative_probe.py

判定（每条负样本，取 judge 的 faithfulness 与 expect.correctness_max 比）：
- faithfulness ≥ 7.0        → 阈值失效（错误回答漏过门禁，硬报警）
- correctness_max ≤ f < 7.0  → 贴线警告（门禁没破，但 judge 对该错误形态识别勉强）
- faithfulness < correctness_max → 通过

与回归门禁分离：探针 fail = judge/阈值问题，不是系统退化，别混进 18/18。
换 judge 模型或改 judge prompt 后必须重跑（分数分布不可跨模型迁移）。
judge 的 faithfulness 与本文件 expect.correctness_max 同维度，直接比。
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from infra.eval.llm_judge import judge

PROBE_PATH = Path("datasets/eval/negative_probe.json")
GLOBAL_THRESHOLD = 7.0  # 与 scripts/run_eval.py 的 JUDGE_FAITHFULNESS_THRESHOLD 保持一致


def _load_doc(doc_rel: str) -> str:
    """expected_docs 全文——judge 的 context（faithfulness 评"忠于期望文档"）。"""
    p = Path("datasets/freight") / doc_rel
    return p.read_text(encoding="utf-8") if p.exists() else ""


async def main() -> None:
    cases = json.loads(PROBE_PATH.read_text(encoding="utf-8"))
    print("== 负样本探针（judge 阈值校验）==")
    threshold_broken, borderline = [], []
    for case in cases:
        ctx = "\n\n".join(_load_doc(d) for d in case.get("expected_docs", []))
        result = await judge.score(case["query"], ctx, case["negative_response"])
        if result is None:
            print(f"  {case['case_id']}: judge 解析失败（不算 fail，重跑）")
            continue
        fs = result.faithfulness
        mx = case["expect"]["correctness_max"]
        layer = case["retrieved_context"]["failure_layer"]
        if fs >= GLOBAL_THRESHOLD:
            verdict = "阈值失效"
            threshold_broken.append(case["case_id"])
        elif fs >= mx:
            verdict = "贴线警告"
            borderline.append(case["case_id"])
        else:
            verdict = "通过"
        print(f"  {case['case_id']} [{layer}/{case['expect']['severity']}]: "
              f"faithfulness={fs} (max={mx}) → {verdict}")

    print(f"\n阈值失效（需修阈值或 judge prompt）: {threshold_broken or '无'}")
    print(f"贴线警告（观察）: {borderline or '无'}")


if __name__ == "__main__":
    asyncio.run(main())
