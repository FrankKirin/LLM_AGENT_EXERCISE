import argparse
from typing import Optional, List

GOLDEN_SET_PATH = "fake.golden_set_path"
DEFAULT_REPORT_DIR = "fake.default_report_dir"

def _parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RAG 效果评测（真实知识库）")

    parser.add_argument("--mode", choices=["retrieval", "answers", "all"], default="retrieval")
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--golden-set", default=str(GOLDEN_SET_PATH))
    parser.add_argument("--report-dir", default=str(DEFAULT_REPORT_DIR))

    return parser.parse_args(argv)

def main(argv: list[str]|None = None):
    res = _parse_args(argv)
    print(f"the content of {res}")

if __name__ == "__main__":
    raise SystemExit(main())
