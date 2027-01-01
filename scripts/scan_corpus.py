"""取得済みのリポジトリを読み、誤検出の件数と1リポジトリあたりの分布を測る。

通信もコマンドの実行もしない。使い方:
    python -I scripts/scan_corpus.py <src> <リポジトリを並べたディレクトリ> [変更前の結果.json]
結果の JSON を標準出力に、集計を標準エラーに書く。変更前の結果を渡すと、新しく増えた指摘を
表示し、あれば終了コード 1 を返す。
"""

import json
import statistics
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import TypedDict

REGULAR = 5  # 指示書がこの数以下なら、通常の規模とみなす。


class Result(TypedDict):
    files: int
    findings: list[list[str | int]]


def scan(root: Path) -> tuple[str, Result]:
    # 検査する版は引数で選ぶため、main() が検索先を設定した後に読み込む。
    from agents_md_lint.core import Config, discover, lint

    root_path = root.resolve()
    findings: list[list[str | int]] = [
        [f.rule_id, f.severity, f.file, f.line, f.message] for f in lint(root_path)
    ]
    return root.name, {"files": len(discover(root_path, Config())), "findings": findings}


def report(text: str) -> None:
    print(text, file=sys.stderr)


def main() -> int:
    if len(sys.argv) < 3:
        report(__doc__ or "")
        return 2
    sys.path.insert(0, sys.argv[1])
    roots = sorted(path for path in Path(sys.argv[2]).iterdir() if path.is_dir())
    with ProcessPoolExecutor(6) as pool:
        result = dict(pool.map(scan, roots))
    json.dump(result, sys.stdout, ensure_ascii=False)
    findings = [item for repo in result.values() for item in repo["findings"]]
    report(str(dict(sorted(Counter(item[0] for item in findings).items()))))
    failed = [n for n, repo in result.items() if any(i[1] == "error" for i in repo["findings"])]
    report(f"終了コード 1: {len(failed)}/{len(result)} {failed}")
    active = {name: repo for name, repo in result.items() if repo["files"]}
    for label, small in (("通常の規模", True), ("大規模", False)):
        counts = {
            name: sum(item[1] == "warning" for item in repo["findings"])
            for name, repo in active.items()
            if (repo["files"] <= REGULAR) == small
        }
        if not counts:
            continue
        values = sorted(counts.values())
        p90 = statistics.quantiles(values, n=10, method="inclusive")[8] if values[1:] else values[0]
        top = sorted(counts.items(), key=lambda item: -item[1])[:3]
        report(
            f"{label}: {len(values)}件 警告の中央値 {statistics.median(values)}"
            f" p90 {p90:.1f} 最大 {values[-1]} 上位 {top}"
        )
    if len(sys.argv) > 3:
        before = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
        added = [
            (name, *item)
            for name, repo in result.items()
            for item in (
                Counter(map(tuple, repo["findings"]))
                - Counter(map(tuple, before[name]["findings"]))
            ).elements()
        ]
        report(f"増えた指摘: {len(added)} {added[:5]}")
        return int(bool(added))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
