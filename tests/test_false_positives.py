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
        # C002・D001: 否定、比較、選択肢。1行目が指定とみなされると、2行目と衝突する。
        "Use pnpm or yarn.\nUse yarn.",
        "Use npm, pnpm, or yarn.\nUse yarn.",
        "Use npm, pnpm or yarn.\nUse pnpm.",
        "Use `npm` or `pnpm`.\nUse pnpm.",
        "Use either npm or yarn.\nUse yarn.",
        "Use npm/yarn.\nUse yarn.",
        "Use npm (recommended) or yarn.\nUse yarn.",
        "Use pnpm, or if unavailable, yarn.\nUse yarn.",
        "Use **pnpm** or **yarn**.\nUse yarn.",
        "Use pnpm and/or yarn.\nUse yarn.",
        "Use pnpm or\nyarn.\nUse yarn.",
        "Use pnpm OR\nyarn.\nUse yarn.",
        "Run `npm install x` (or `yarn add x`).\nUse yarn.",
        "Use pip, uv, or poetry.\nUse uv.",
        "npm、yarn、または pnpm を使用\nnpmを使用",
        "Use pnpm.\nAsk the user to run `npm install -g some-cli && some-cli install`.",
        "npm か yarn を使用\nnpm を使用",
        "npmではなくpnpmを使用\npnpmを使用",
        "Use pnpm.\nDon't use npm.",
        "Use pnpm.\nDo **not** use npm.",
        "Use pnpm, not npm.",
        "Use pnpm instead of npm or yarn.",
        "Avoid using npm; use pnpm.",
        "Use pnpm.\nUse the dev server, **not** `npm run test`.",
        "You can use `npm install` or `yarn install`.",
        "Use uv.\nRun `uv pip install x`.",
        "Use pnpm.\nRun `npm publish` from CI.",
        # C003・D002: 否定
        "Don't write comments in Japanese.\nWrite comments in English.",
        "Don't use pytest.",
    ],
)
def test_common_english_is_accepted(tmp_path: Path, text: str) -> None:
    assert rules(tmp_path, text) == set()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Use npm\nUse pnpm", "C002"),
        ("Always use npm.\nUse pnpm for everything.", "C002"),
        ("Use pnpm, not npm.\nUse yarn.", "C002"),
        ("Run `npm install`.\nRun `pnpm install`.", "C002"),
        ("Use `pnpm install` instead of `npm install`.\nUse yarn.", "C002"),
        ("npmを使用\npnpmを使用", "C002"),
        ("Use pnpm or yarn.\nUse npm.\nUse yarn.", "C002"),
        ("Use pnpm OR\nyarn.\nUse npm.\nUse yarn.", "C002"),
        ("Use pnpm, npm is deprecated.\nUse npm.", "C002"),
        ("Use pnpm or ask the team.\nUse npm.", "C002"),
        ("npmではなくpnpmを使用\nnpmを使用", "C002"),
        ("Use uv.\nUse poetry.", "C002"),
        ("Use npm and uv.\nUse pnpm.", "C002"),
        ("Use pnpm.\nRun `npm install -D some-cli`.", "C002"),
        ("Use pnpm or yarn with uv.\nUse poetry.", "C002"),
        ("Respond in Japanese\nRespond in English", "C003"),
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


def conflicts(root: Path, rule: str) -> list[str]:
    return [finding.severity for finding in lint(root) if finding.rule_id == rule]


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("Use npm.", "Use pnpm.", ["error"]),
        ("Use pnpm for everything.", "Always use yarn.", ["error"]),
        ("Install with `npm install`.", "Run `pnpm install`.", []),  # 1行目に実行の動詞がない。
        ("Run `npm install`.", "Run `pnpm install`.", ["error"]),
        ("Use pnpm or yarn.", "Use yarn.", []),
        ("Use npm, pnpm, or yarn.", "Use pnpm.", []),
        ("Use pnpm or yarn.", "Use npm.", []),  # 制限: 選択肢にない指定との矛盾は検出しない。
    ],
)
def test_managers_across_files(
    tmp_path: Path, first: str, second: str, expected: list[str]
) -> None:
    (tmp_path / "AGENTS.md").write_text(first, encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text(second, encoding="utf-8")
    assert conflicts(tmp_path, "C002") == expected
