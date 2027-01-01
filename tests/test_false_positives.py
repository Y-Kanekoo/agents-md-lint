"""英語の一般的な指示書で誤検出せず、本当の問題は検出し続けることの検査（公開条件 G6）。"""

from pathlib import Path

import pytest

from agents_md_lint.core import lint

PACKAGE = '{"scripts":{"test":"x","e2e":"x","test:watch":"x"},"devDependencies":{"vitest":"1"}}'


def rules(root: Path, text: str) -> set[str]:
    (root / "AGENTS.md").write_text(text, encoding="utf-8")
    (root / "package.json").write_text(PACKAGE, encoding="utf-8")
    (root / "justfile").write_text("alias f := format\nformat:\n    echo\n", encoding="utf-8")
    return {finding.rule_id for finding in lint(root)}


@pytest.mark.parametrize(
    "text",
    [
        # S002: 英文中の単語、組み込みコマンド、オプション、別のディレクトリ
        "It is just a wrapper around the API.",
        "To make changes, edit the source.",
        "Please make sure the build passes.",
        "Run `pnpm install`.",
        "Run `yarn install`.",
        "Run `pnpm --filter app build` and `uv run --frozen pytest`.",
        "Run `uv run python tools/a.py`.",
        "Run `pnpm vitest`.",
        "Run `just f`.",
        "Run `cd web && pnpm build`.",
        "```sh\n# make sure it builds\nmake VERSION=1 \n```",
    ],
)
def test_common_english_is_accepted(tmp_path: Path, text: str) -> None:
    assert rules(tmp_path, text) == set()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("must deploy\nnever deploy", "C001"),
        ("Run `npm run missing`.", "S002"),
        ("Run `pnpm missing`.", "S002"),
        ("```sh\n$ CI=1 make missing\n```", "S002"),
        ("Run `npm ci && make missing`.", "S002"),
        ("Use pytest.", "D002"),
    ],
)
def test_real_problems_are_still_reported(tmp_path: Path, text: str, expected: str) -> None:
    assert expected in rules(tmp_path, text)
