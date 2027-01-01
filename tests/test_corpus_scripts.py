"""公開リポジトリでの測定に使う scripts/ の検査。通信せず、小さなリポジトリを作って実行する。"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[1]


def write_files(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")


def run_script(name: str, *args: str | Path) -> subprocess.CompletedProcess[str]:
    script = [sys.executable, "-X", "utf8", "-I", str(REPOSITORY / "scripts" / name)]
    return subprocess.run(
        [*script, str(REPOSITORY / "src"), *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    """<名前>/、<名前>/r/、<組>/<名前>/、.git のない <名前>/ の4通りの置き方。"""
    text = "`docs/a.md` と [b](docs/b.md)、もう一度 `docs/a.md`\n`docs/a.md`\n`absent.md`\n"
    files = {"AGENTS.md": text, "docs/a.md": "", "docs/b.md": ""}
    for root in ("direct", "nested/r", "group/member"):
        write_files(tmp_path / root, {**files, ".git/HEAD": ""})
    write_files(tmp_path / "plain", files)
    return tmp_path


def test_scan_finds_repository_roots(corpus: Path) -> None:
    result = run_script("scan_corpus.py", corpus)
    assert result.returncode == 0, result.stderr
    repositories = json.loads(result.stdout)
    assert sorted(repositories) == ["direct", "member", "nested", "plain"]
    # ルートを取り違えると、実在する docs/ への参照も指摘される。
    assert all(len(repo["findings"]) == 1 for repo in repositories.values())


def test_recall_counts_every_existing_reference(corpus: Path) -> None:
    """1リポジトリにつき3件（同じ行の重複は1件）。切れている参照は数えない。"""
    result = run_script("measure_recall.py", corpus, "--expect", "12")
    assert (result.returncode, json.loads(result.stdout)) == (0, []), result.stderr
    # 2行目の同じ参照は、1行目にまとめて指摘される。
    assert "合計: 検出 12/12 (100.00%)、うち同じ行での指摘 8" in result.stderr
    assert run_script("measure_recall.py", corpus, "--expect", "11").returncode == 1


def test_recall_reports_misses(tmp_path: Path) -> None:
    """ルートに同名のファイルがあれば、消えたことを検出できない。指示書自身は消さない。"""
    write_files(
        tmp_path / "repo",
        {
            ".git/HEAD": "",
            "README.md": "",
            "package/README.md": "",
            "package/AGENTS.md": "`README.md`\n`./AGENTS.md` `../package/`\n",
        },
    )
    result = run_script("measure_recall.py", tmp_path, "--expect", "1")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [["repo", "package/AGENTS.md", 1, "README.md"]]
