"""英語と日本語の表示が、全ルール・全形式でそろっていることの検査。"""

from pathlib import Path

import pytest

from agents_md_lint.cli import main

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
