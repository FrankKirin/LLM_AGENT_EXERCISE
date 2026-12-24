"""评测报告 diff 方向回归：改好/改坏标签不许再贴反。

实证 bug：run_eval.py 旧实现 broke/fixed 两个布尔条件互换——数据算对、标签贴反，
pool_k=5→20 那轮"改好"的 lt_002/lt_006 在报告里被写成"改坏"，方向颠倒一整轮无人发现。
方向由本测试钉死：diff_hits(cur=新, old=旧) 返回 (改好, 改坏)。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from run_eval import diff_hits


def test_fixed_direction():
    """旧 miss → 新 hit = 改好（fixed），不是改坏。"""
    cur = {"lt_002": True, "lt_006": True}    # 新：命中
    old = {"lt_002": False, "lt_006": False}  # 旧：miss
    fixed, broke = diff_hits(cur, old)
    assert fixed == ["lt_002", "lt_006"]
    assert broke == []


def test_broke_direction():
    """旧 hit → 新 miss = 改坏（broke），不是改好。"""
    cur = {"hero_001": False}  # 新：miss
    old = {"hero_001": True}   # 旧：hit
    fixed, broke = diff_hits(cur, old)
    assert broke == ["hero_001"]
    assert fixed == []


def test_no_change_and_new_case():
    """无翻转 = 空；新增用例（old 无记录）不算改好也不算改坏。"""
    cur = {"mh_001": True, "mh_002": True}  # mh_002 是新增用例
    old = {"mh_001": True}
    fixed, broke = diff_hits(cur, old)
    assert fixed == []
    assert broke == []
