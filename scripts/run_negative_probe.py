"""负样本探针：验证 judge 阈值能否拦住错误回答（阈值校验，不是系统回归）。

用法：uv run python scripts/run_negative_probe.py

判定（每条负样本，取 judge 的 faithfulness 与 expect.correctness_max 比）：
- faithfulness >= 阈值        → 阈值失效（错误回答漏过门禁，硬报警）
- correctness_max <= f < 阈值  → 贴线警告（门禁没破，但 judge 对该错误形态识别勉强）
- faithfulness < correctness_max → 通过

与回归门禁分离：探针 fail = judge/阈值问题，不是系统退化，别混进 18/28。
换 judge 模型或改 judge prompt 后必须重跑（分数分布不可跨模型迁移）。
judge 的 faithfulness 与本文件 expect.correctness_max 同维度，直接比。
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from infra.eval.llm_judge import judge
from run_eval import JUDGE_FAITHFULNESS_THRESHOLD  # 单一配置源——探针与门禁必须同阈值

PROBE_PATH = Path("datasets/eval/negative_probe.json")


def _load_doc(doc_rel: str) -> str:
    """expected_docs 全文——judge 的 context（faithfulness 评"忠于期望文档"）。"""
    p = Path("datasets/freight") / doc_rel
    return p.read_text(encoding="utf-8") if p.exists() else ""


async def _judge_with_retry(query: str, ctx: str, response: str):
    """judge 调用 + 一次重试（API 超时不是语义失败——重试一次再放弃）。"""
    import asyncio

    for attempt in range(2):
        try:
            return await judge.score(query, ctx, response)
        except Exception:  # noqa: BLE001  超时重试一次；仍失败返回 None 由调用方跳过
            if attempt == 0:
                await asyncio.sleep(2)
    return None


async def main() -> None:
    cases = json.loads(PROBE_PATH.read_text(encoding="utf-8"))
    print(f"== 负样本探针（judge 阈值校验，阈值={JUDGE_FAITHFULNESS_THRESHOLD}）==")
    threshold_broken, borderline, judge_failed = [], [], []
    for case in cases:
        ctx = "\n\n".join(_load_doc(d) for d in case.get("expected_docs", []))
        try:
            result = await _judge_with_retry(case["query"], ctx, case["negative_response"])
        except Exception as e:  # noqa: BLE001  单条 judge 失败不中断探针（API 超时等）
            print(f"  {case['case_id']}: judge 调用失败（{e}）——跳过不算 fail，重跑")
            judge_failed.append(case["case_id"])
            continue
        if result is None:
            print(f"  {case['case_id']}: judge 解析失败——跳过不算 fail，重跑")
            judge_failed.append(case["case_id"])
            continue
        fs = result.faithfulness
        mx = case["expect"]["correctness_max"]
        layer = case["retrieved_context"]["failure_layer"]
        if fs >= JUDGE_FAITHFULNESS_THRESHOLD:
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
    print(f"judge 失败（不算 fail，重跑）: {judge_failed or '无'}")


if __name__ == "__main__":
    asyncio.run(main())
