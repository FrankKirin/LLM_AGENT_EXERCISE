#!/usr/bin/env python3
"""语料错误模式防线——grep 已知错误模式，命中即报警。

用法：
    python3 scripts/check_corpus_errors.py
    python3 scripts/check_corpus_errors.py --datasets datasets/freight

退出码：0 = 无命中，1 = 有命中（CI 可直接拦截）
"""
import argparse
import re
import sys
from pathlib import Path

# 已知错误模式：(正则, 说明, 涉及文件提示)
ERROR_PATTERNS: list[tuple[str, str, str]] = [
    (r"铅酸以外.*8507", "8507.60 误标为'铅酸以外蓄电池'", "lithium_battery.md"),
    (r"Cartage", "CIP 英文全称写错（应为 Carriage）", "CIP.md"),
    (r"越过船舷", "Incoterms 2000 旧措辞（2020 版改为'装上船'）", "FOB.md 等"),
    (r"8413.*冷藏", "8413 是液体泵不是冷藏/储能设备", "lithium_battery.md"),
    (r"8421.*洗涤", "8421 是过滤净化设备不是洗涤设备", "machinery.md"),
    (r"6204.*男式", "6204 是女式套装/裤子不是男式", "apparel.md"),
    (r"0712.*蔬菜（干制", "0712 是干制蔬菜不是新鲜蔬菜（旧错误格式）", "food.md"),
    (r"有效期.*1 年.*UN38", "UN38.3 标准不设有效期，'1年'是承运人要求", "4 个文件"),
    (r"核检毛重", "应为'验证毛重'", "bl_documents.md"),
    (r"9503\.00\.10 含", "残缺——应为'塑料制'", "toys.md"),
    (r"输华/输欧", "出口语料中'输华'用词不当", "food.md"),
    (r"customs/UN38\.3 与", "交叉引用文件名错误", "lithium_battery.md"),
    (r"空运（3", "运输方式代码 3 是铁路，空运是 5", "customs_declaration.md"),
    (r"8516\.20", "HS 无 8516.20，电取暖/土壤加热为 8516.21/8516.29", "electronics.md"),
    (r"8541\.40", "HS2022 已拆为 8541.41/42/43/49", "electronics.md"),
    (r"6104\.22\s*棉制连衣裙", "6104.22 是棉制套装，棉制连衣裙为 6104.42", "apparel.md"),
    (r"6103\.32\s*棉制长裤", "6103.32 是棉制夹克/上衣，棉制长裤为 6103.42", "apparel.md"),
    (r"6201\.11", "HS2022 羊毛男式大衣为 6201.20", "apparel.md"),
    (r"6101/6102.*婴幼儿", "婴幼儿服装为 6111（针织）/6209（机织）", "apparel.md"),
    (r"2005\.10\s*混合蔬菜", "2005.10 是均化蔬菜，混合蔬菜为 2005.99", "food.md"),
    (r"\*\*1904\*\*.*方便面", "方便面归 1902.30，非 1904.10 膨化谷物食品", "food.md"),
    (r"55±2\s*°C", "UN38.3 T5 外短路为 57±4°C", "un38_3_full_process.md"),
    (r"过充至\s*2\s*倍额定电压", "UN38.3 T7 为 2 倍最大持续充电电流，不是 2 倍额定电压", "un38_3_full_process.md"),
    (r"M/R\s*\|\s*Manifest", "M/R 是 Mate's Receipt 大副收据，不是 Manifest", "bl_documents.md"),
    (r"20'TF", "开顶箱简写为 20'OT", "container_seal.md"),
    (r"杰贝阿里\s*\|\s*AEDXB", "杰贝阿里 UN/LOCODE 为 AEJEA", "port_codes.md"),
    (r"旧机电：装运前检验", "旧机电装运前检验属进口要求，不是出口法检", "export_licenses.md"),
    (r"CO.*享 RCEP", "一般原产地证 CO 不产生 RCEP/FORM E/GSP 优惠", "export_licenses*.md"),
    (r"锂电池出口 = 法检（电池类）", "锂电池仅部分电池可能涉及法检，目录动态调整", "export_licenses_system.md"),
    (r"RCEP 原产地声明", "RCEP 不适用于欧盟进口", "hamburg_port.md"),
    (r"W/M plus 45%", "混合计费应为 W/M plus Ad Valorem", "surcharge_table.md"),
]


def check_file(filepath: Path) -> list[tuple[str, str, str]]:
    """检查单个文件，返回命中的 (pattern, description, hint) 列表。"""
    hits = []
    try:
        text = filepath.read_text(encoding="utf-8")
    except Exception:
        return hits
    for pattern, desc, hint in ERROR_PATTERNS:
        if re.search(pattern, text):
            hits.append((pattern, desc, hint))
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(description="语料错误模式防线")
    parser.add_argument(
        "--datasets",
        default="datasets/freight",
        help="语料根目录（默认 datasets/freight）",
    )
    args = parser.parse_args()

    root = Path(args.datasets)
    if not root.is_dir():
        print(f"❌ 目录不存在: {root}")
        return 2

    total_hits = 0
    files_checked = 0
    for md_file in sorted(root.rglob("*.md")):
        if md_file.name == "FACT_CHECK_CHECKLIST.md":
            continue  # 核查清单本身记录了错误模式作为文档，跳过
        files_checked += 1
        hits = check_file(md_file)
        if hits:
            rel = md_file.relative_to(root.parent)
            print(f"\n🔴 {rel}")
            for pattern, desc, hint in hits:
                print(f"   模式: {pattern}")
                print(f"   说明: {desc}")
                print(f"   提示: {hint}")
            total_hits += len(hits)

    print(f"\n检查 {files_checked} 个文件，命中 {total_hits} 个错误模式")
    if total_hits:
        print("❌ 存在已知错误模式，请修正后重跑")
        return 1
    print("✅ 未命中已知错误模式")
    return 0


if __name__ == "__main__":
    sys.exit(main())
