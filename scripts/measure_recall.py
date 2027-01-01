"""取得済みのリポジトリで、参照先を1つずつ消したと仮定し、S001 が検出する割合を測る。

通信・コマンドの実行・ファイルの変更をしない（消えたように見せるだけ）。使い方:
    python -I scripts/measure_recall.py <src> <リポジトリを並べたディレクトリ>... [--expect 件数]
見逃した参照の JSON を標準出力に、集計を標準エラーに書く。--expect と参照の件数（分母）が違えば
終了コード 1 を返す。リポジトリの置き方は scan_corpus.py の repositories() と同じ。

分母の数え方は設計 v2.1 の測定と同じで、検査の変更に合わせて変えない。検査側の正規表現を使うと、
検査の範囲を狭めたときに分母も減り、見逃しが割合に表れないため、あえてここに書き写している。
"""

import json
import re
import sys
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I では自動で追加されない。

from scan_corpus import report, repositories

PROJECT_FILES = ("package.json", "pyproject.toml", "Makefile", "justfile")
LINK = re.compile(r"\[[^\]]*\]\(([^)#]+)(?:#[^)]*)?\)")
CODE = re.compile(r"`([^`]+)`")
CODE_PATH = re.compile(r"(?:\.{0,2}/)?[\w.@/-]+(?:\.[\w-]+|/)")
FILE_NAME = re.compile(
    r".+\.(?:c|cc|cfg|cjs|conf|cpp|cs|css|csv|cts|go|h|hpp|html|ini|ipynb|java|js|json|jsonc|jsonl|"
    r"jsx|kt|less|lock|lua|md|mdc|mdx|mjs|mts|php|pl|proto|ps1|py|pyi|rb|rs|rst|sass|scala|scss|sh|"
    r"sql|svelte|svg|swift|toml|ts|tsx|txt|vue|xml|yaml|yml|zig)"
)
# ファイル名と同じ形の、製品名・API・型名・拡張子。/ を含まない場合だけ除く。
NOT_FILE = re.compile(
    r"[A-Z]\w*\.js|"
    r"(?:alpine|angular|backbone|chart|d3|discord|ember|express|moment|next|node|nuxt|p5|react|"
    r"solid|three|vue)\.js|"
    r"(?:c|ctx|req|request|res|resp|response)\.json|(?:history|router)\.go|(?:e|event)\.ts|"
    r"\.(?:d|e2e|module|spec|stories|test)\.\w+|.+\.[a-z]"
)


class Reference(NamedTuple):
    path: Path
    line: int
    text: str
    target: Path


class Result(NamedTuple):
    total: int
    same_line: int
    missed: list[tuple[str, str, int, str]]


def _is_file_notation(text: str) -> bool:
    if "/" not in text and NOT_FILE.fullmatch(text):
        return False
    return text.endswith("/") or FILE_NAME.fullmatch(text) is not None


def _nearest_project(path: Path, root: Path) -> Path:
    for directory in path.parents:
        if directory == root or any((directory / name).exists() for name in PROJECT_FILES):
            return directory
    return root


def existing_references(path: Path, root: Path) -> Iterator[Reference]:
    """指示書のディレクトリか、最寄りのプロジェクトを基準に、参照先が実在する参照。"""
    bases = (path.parent, _nearest_project(path, root))
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        texts = LINK.findall(line)
        texts += [
            text
            for text in CODE.findall(line)
            if CODE_PATH.fullmatch(text) and _is_file_notation(text)
        ]
        for text in dict.fromkeys(texts):
            if "://" in text or text.startswith(("#", "/", "~")) or any(c in text for c in "*{}<>"):
                continue
            target = next((base / text for base in bases if (base / text).exists()), None)
            # 指示書自身や、それを含むディレクトリを消すと、検査するものがなくなる。
            if target and not path.is_relative_to(target.resolve()):
                yield Reference(path, number, text, target.resolve())


_resolve = lru_cache(maxsize=None)(Path.resolve)


@contextmanager
def removed(target: Path) -> Iterator[None]:
    """target とその中身を、ファイルに触れずに、存在しないように見せる。"""
    originals = {name: getattr(Path, name) for name in ("exists", "is_file", "is_dir")}

    def hide(original: Callable[..., bool]) -> Callable[..., bool]:
        def check(self: Path, *args: Any, **options: Any) -> bool:
            return not _resolve(self).is_relative_to(target) and original(self, *args, **options)

        return check

    try:
        for name, original in originals.items():
            setattr(Path, name, hide(original))
        yield
    finally:
        for name, original in originals.items():
            setattr(Path, name, original)


def measure(repository: tuple[str, Path]) -> Result:
    # 検査する版は引数で選ぶため、main() が検索先を設定した後に読み込む。
    from agents_md_lint import catalog, core

    name, root = repository[0], repository[1].resolve()
    discover = core.discover
    total = same_line = 0
    missed: list[tuple[str, str, int, str]] = []
    try:
        for path in discover(root, core.Config()):
            # 参照元のファイルだけを検査する。ほかの指示書は S001 の結果に影響しない。
            core.discover = lambda *_, path=path: [path]
            by_target: dict[Path, list[Reference]] = {}
            for reference in existing_references(path, root):
                by_target.setdefault(reference.target, []).append(reference)
            for target, references in by_target.items():
                with removed(target):
                    findings = {(f.line, f.message) for f in core.lint(root) if f.rule_id == "S001"}
                messages = {message for _, message in findings}
                for reference in references:
                    message = catalog.render(
                        catalog.CATALOG["S001"].message,
                        catalog.DEFAULT_LANG,
                        reference=reference.text,
                    )
                    total += 1
                    same_line += (reference.line, message) in findings
                    if message not in messages:
                        file = path.relative_to(root).as_posix()
                        missed.append((name, file, reference.line, reference.text))
    finally:
        core.discover = discover
    return Result(total, same_line, missed)


def main() -> int:
    arguments = sys.argv[1:]
    expected = None
    if "--expect" in arguments[:-1]:
        index = arguments.index("--expect")
        expected = int(arguments[index + 1])
        del arguments[index : index + 2]
    if len(arguments) < 2:
        report(__doc__ or "")
        return 2
    sys.path.insert(0, arguments[0])
    missed: list[tuple[str, str, int, str]] = []
    all_total = all_same_line = 0

    def summarize(label: str, total: int, same_line: int, missing: int) -> None:
        found = total - missing
        rate = f"{found / total:.2%}" if total else "-"
        report(f"{label}: 検出 {found}/{total} ({rate})、うち同じ行での指摘 {same_line}")

    with ProcessPoolExecutor(6) as pool:
        for directory in arguments[1:]:
            results = list(pool.map(measure, repositories(Path(directory))))
            total = sum(result.total for result in results)
            same_line = sum(result.same_line for result in results)
            missing = [item for result in results for item in result.missed]
            summarize(f"{directory}（{len(results)}件）", total, same_line, len(missing))
            missed += missing
            all_total += total
            all_same_line += same_line
    summarize("合計", all_total, all_same_line, len(missed))
    json.dump(missed, sys.stdout, ensure_ascii=False)
    if expected is not None and all_total != expected:
        report(f"参照の件数が想定（{expected}件）と違います")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
