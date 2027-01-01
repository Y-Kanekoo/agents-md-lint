"""英語と日本語の表示が、全ルール・全形式でそろっていることの検査。"""

import tomllib
from pathlib import Path, PureWindowsPath
from typing import Any

import pytest

import agents_md_lint
from agents_md_lint import CONFIG_FILE, TOOL_NAME, __version__
from agents_md_lint.cli import main
from agents_md_lint.core import Instruction, _check_cross_file, _check_tree_directory

REPOSITORY = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("repository", ["bad-repo", "good-repo"])
@pytest.mark.parametrize("output_format", ["text", "json"])
def test_japanese_output_is_unchanged(
    repository: str, output_format: str, capsys: pytest.CaptureFixture[str]
) -> None:
    target = str(REPOSITORY / "examples" / repository)
    main([target, "--format", output_format])
    golden = REPOSITORY / f"tests/golden/{repository}.{output_format}"
    assert capsys.readouterr().out.encode() == golden.read_bytes()


def test_windows_paths_use_forward_slashes(tmp_path: Path) -> None:
    emitted: list[str] = []

    def emit(
        rule: str, path: Path, line: int, message: str, hint: str, severity: str | None
    ) -> None:
        emitted.append(message)

    root: Any = PureWindowsPath("C:/repo")
    _check_cross_file(
        [
            Instruction(root / "a/AGENTS.md", 1, "language", "x", "ja"),
            Instruction(root / "a/AGENTS.md", 2, "language", "x", "en"),
        ],
        root,
        emit,
    )
    relative: Any = PureWindowsPath("src/absent")
    _check_tree_directory(tmp_path / "AGENTS.md", 1, tmp_path, relative, emit)
    assert emitted[0].startswith("a/AGENTS.md:1 ")
    assert " src/absent " in emitted[1]


def test_names_are_consistent() -> None:
    """pyproject.toml と action.yml は Python の定数を参照できないため、一致を検査する。"""
    project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    package = agents_md_lint.__name__
    assert (project["name"], project["version"]) == (TOOL_NAME, __version__)
    assert project["scripts"] == {TOOL_NAME: f"{package}.cli:main"}
    action = (REPOSITORY / "action.yml").read_text(encoding="utf-8")
    assert f" -m {package} " in action
    assert f":-{TOOL_NAME}.sarif}}" in action and CONFIG_FILE in action
