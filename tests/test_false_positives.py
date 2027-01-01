"""英語の一般的な指示書で誤検出せず、本当の問題は検出し続けることの検査（公開条件 G6）。"""

import time
from pathlib import Path

import pytest

from agents_md_lint import core
from agents_md_lint.core import _is_generated, lint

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
        "```sh\n# note; make sure it builds\n  # a && just missing\n```",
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
        # C004: 準備、別の工程、同じ行の複数のコマンド
        "Run `pnpm install` before testing.\nRun tests with `pnpm test`.",
        "Run unit tests with `npm test`.\nRun e2e tests with `npm run e2e`.",
        "Run `npm test` or `npm run test:watch`.",
        "Run tests with `tox` or `nox`.\nRun tests with `nox` or `tox`.",
        "Use `reveal_type` in tests.\nUse `assert_type` in tests of stubs.",
        # S001: 製品名、API、ドメイン、版
        "Built with `Next.js`, `Node.js` and `v2.1`.",
        "Remove `console.log` and read `process.env`.",
        "See `github.com` or mail `user@example.com`.",
        "Use `three.js`, `next.js` and `vue.js`.",
        "Call `res.json`, `history.go` and `event.ts`.",
        "Hold `asyncio.Lock` and `threading.Lock`.",
        "Include `rect.h` and read `a.b.c`.",
        "Name it `.test.ts` or `.d.ts`.",
        # S001: コードフェンスの中
        "```md\nSee `docs/missing.md` and [x](missing.md).\n```",
        "~~~\nSee `docs/missing.md`.\n~~~",
        "````md\n```\n`missing.md`\n```\n`missing.md`\n````",
        "- Example:\n  ```md\n  `missing.md`\n  ```",
        "- ```md\n  `missing.md`\n  ```",
        "> ```md\n> `missing.md`\n> ```",
        # S001: ビルドや依存の取得で作られる場所
        "See `dist/`, `packages/a/dist/index.js` and `.next/`.",
        "See `node_modules/ai/docs/index.md` and `.venv/`.",
        "See `build/`, `out/index.html`, `target/` and `coverage/lcov.json`.",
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
        ("Use pnpm, not `npm install` or `yarn add`.\nUse yarn.", "C002"),
        ("`npm run build` ではなく `pnpm run build` を使用。\nnpmを使用。", "C002"),
        ("Respond in Japanese\nRespond in English", "C003"),
        ("Run tests with `npm test`.\nRun tests with `vitest`.", "C004"),
        ("must deploy\nnever deploy", "C001"),
        ("always deploy\n  -  deploy  は禁止。", "C001"),
        ("See `docs/missing.md` and `src/App.js`.", "S001"),
        ("See `missing.py`.", "S001"),
        ("See `src/main.c`.", "S001"),
        ("See `src/build/missing.ts` and `docs/out/`.", "S001"),
        ("See `./docs/missing.md`.", "S001"),
        ("See `schemas.ts` and `package-lock.json`.", "S001"),
        ("See [guide](docs/missing.md#setup).", "S001"),
        ("See [Next.js](Next.js).", "S001"),
        ("```sh\nnpm test\n```\nSee `missing.md`.", "S001"),
        ("```foo``` is inline.\nSee `missing.md`.", "S001"),
        ("Run `npm run missing`.", "S002"),
        ("Run `pnpm missing`.", "S002"),
        ("```sh\n$ CI=1 make missing\n```", "S002"),
        ("Run `npm ci && make missing`.", "S002"),
        ("```sh\n# note\nmake missing\n```", "S002"),
        ("Use pytest.", "D002"),
    ],
)
def test_real_problems_are_still_reported(tmp_path: Path, text: str, expected: str) -> None:
    assert expected in rules(tmp_path, text)


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("\n  Use when reviewing a change.\n  Covers local diffs.", set()),
        (" >+\n  Use when reviewing a change.", set()),
        (f" >\n  Use when reviewing a change.\nmetadata:\n  note: {'x' * 1100}", set()),
        ("", {"K001", "K003"}),
        ("\nmetadata:\n  note: long enough text", {"K001", "K003"}),
        (f" >\n  {'x' * 1100}", {"K003"}),
    ],
)
def test_multiline_description(tmp_path: Path, description: str, expected: set[str]) -> None:
    skill = tmp_path / "review/SKILL.md"
    skill.parent.mkdir()
    skill.write_text(f"---\nname: review\ndescription:{description}\n---\n", encoding="utf-8")
    assert {finding.rule_id for finding in lint(tmp_path)} == expected


# AGENTS.md と CLAUDE.md に書かれた、両立しない指示。
CONFLICTING_TESTS = [
    ("Run tests with `pytest`.", "Run tests with `python -m unittest`."),
    ("Run tests with `npm test`.", "Run tests using `vitest`."),
    ("Run tests: `pytest`", "Run the test suite with `npm test`."),
    ("Always run `npm test` before committing.", "Always run `pnpm test` before committing."),
    ("Use `pytest` to run tests.", "Use `python -m unittest discover` for all tests."),
    ("テストは `pytest` を実行", "テストコマンドは `npm test` を実行"),
    ("テストの実行には `pytest` を使用", "テストは `python -m unittest` で実行する"),
    ("変更後は必ず `npm test` を実行", "変更後は必ず `yarn test` を実行"),
    (
        "Run unit tests with `npm run test:unit`.",
        "Run the unit tests using `vitest run tests/unit`.",
    ),
    ("Run end-to-end tests with `npx playwright test`.", "Run e2e tests with `npx cypress run`."),
    (
        "You must run `pytest` so that tests pass.",
        "Before you push, run `python -m unittest` so that tests pass.",
    ),
    ("Before committing, run `yarn test`.", "Before submitting a PR, run `npm test`."),
    ("Always test with `jest`.", "Always test with `vitest`."),
    ("- Run tests: `make test`", "- Run tests: `just test`"),
    ("Run tests with `uv run pytest`.", "Run tests with `tox`."),
    ("Tests must be run with `pytest`.", "Tests must be run via `tox`."),
    ("Run `cargo test` to run all tests.", "Run `cargo nextest run` to run the test suite."),
    ("Use `npm run test` for testing.", "Use `yarn test` for testing."),
    (
        "Run all tests from the repository root with `go test ./...`.",
        "Run the full test suite with `make test`.",
    ),
    (
        "Run `npm run lint` and `npm test` before pushing.",
        "Run `pnpm lint` and `pnpm test` before pushing.",
    ),
    ("Run tests with `./scripts/test.sh`.", "Run tests with `pytest`."),
    ("Run tests with `pytest`, not `unittest`.", "Run tests with `unittest`."),
    ("## Testing\nRun tests with `pytest`.", "## Commands\nRun tests with `tox`."),
    (
        "When changing Python, run tests with `pytest`.",
        "When changing Python, run tests with `unittest`.",
    ),
    ("**Always** run the tests with `pytest`.", "Run the **full** test suite with `nox`."),
    ("Always ensure all tests pass by running `npm test`.", "Run tests with `jest`."),
    (
        "After making changes, run tests with `pytest`.",
        "After changing code, run tests with `tox`.",
    ),
    ("You can run the tests with `npm test`.", "Run tests with `mocha`."),
    ("Use `npm test` instead of `vitest` to run tests.", "Run tests with `vitest`."),
    ("`pytest` でテストを実行する", "テストは必ず `tox` で実行"),
    ("Run tests with `pnpm vitest`.", "Run tests with `jest`."),
    ("Run tests with `acme-test`.", "Run tests with `other-test --all`."),
    ("テストは `a` を実行", "テストは `b` を実行"),
    ("Use `pytest` to **run** tests.", "Use `tox` to **run** tests."),
]

# 種別・対象・条件が違う、同じコマンドの別表記、テストの実行方法ではない、のどれか。
COMPATIBLE_TESTS = [
    ("Use `tmp_path` in tests.", "Use `monkeypatch` in tests."),
    ("Use `tmp_path` for testing files.", "Use `monkeypatch` for testing."),
    ("Use `tmp_path` to test file access.", "Use `capsys` to test output."),
    ("Always use `pytest-mock` in tests.", "Run tests with `pytest`."),
    ("Use fixtures from `tests/conftest.py` for tests.", "Run tests with `pytest`."),
    ("Run tests with `-x`.", "Run tests with `-v`."),
    ("Run tests with `DEBUG=1`.", "Run tests with `CI=1`."),
    ("テストでは `tmp_path` を使用", "テストでは `monkeypatch` を使用"),
    ("テストには `tmp_path` を使用", "テストは `pytest` を実行"),
    ("テストを実行する前に `npm ci` を実行", "テストは `npm test` を実行"),
    ("Run unit tests with `pytest`.", "Run e2e tests with `npx playwright test`."),
    ("単体テストは `npm test` を実行", "結合テストは `npm run verify` を実行"),
    ("Run Python tests with `pytest`.", "Run Rust tests with `cargo test`."),
    ("Run tests for the frontend with `npm test`.", "Run tests for the backend with `pytest`."),
    ("## Frontend\nRun tests with `npm test`.", "## Backend\nRun tests with `pytest`."),
    (
        "Run `pytest` when changing Python code.",
        "Run `python -m unittest` when changing the tools.",
    ),
    ("Run tests with `npm test`.", "Run a single test with `npx vitest run src/a.test.ts`."),
    ("Run tests with `npm test`.", "Run tests in watch mode with `npx vitest`."),
    ("Run tests with `npm test`.", "Run tests with coverage using `npx vitest --coverage`."),
    ("Run tests with `npm test`.", "Run tests with `npm run test`."),
    ("Run tests with `pytest`.", "Run tests with `uv run pytest -q`."),
    ("Run `pnpm install` before testing.", "Run tests with `pnpm test`."),
    ("Run `npm run build` before running the tests.", "Run tests with `npm test`."),
    ("Run `npm run lint` and `npm test`.", "Run `npm test`."),
    ("Run `npm test` or `npm run test:watch`.", "Run `npm test`."),
    ("Run tests with `tox` or `nox`.", "Run tests with `nox`."),
    ("Run tests with `npm test`, not `vitest`.", "Run tests with `npm test`."),
    ("Run lint checks with `npm run lint`.", "Run tests with `npm test`."),
    ("Run `cargo test` in `crates/` and `bun test` in `web/`.", "Run `bun test`."),
    ("Run `cargo test` before committing.", "Run `npm test` before committing."),
    ("Don't run tests with `npm test`.", "Run tests with `vitest`."),
    ("Use `reveal_type` in tests.", "Use `assert_type` in tests."),
    ("Run type tests with `npm run test:types`.", "Run tests with `npm test`."),
    ("In CI, run tests with `tox`.", "Run tests with `pytest`."),
    ("CIでは `tox` でテストを実行", "テストは `pytest` を実行"),
    ("Run `npm test` to run tests.", "Run `npm run test:all` to run all tests."),
    ("Run `make test` to run tests.", "Run `make check` to run lint and tests."),
    ("Run tests with `npm test`.", "Alternatively, run tests with `npx jest`."),
    ("Run tests with `npm test`.", "If that fails, run tests with `npx jest --no-cache`."),
    (
        "After editing Rust code, run tests with `cargo test`.",
        "After editing the web app, run tests with `npm test`.",
    ),
    ("After changing the parser, run tests with `make parser`.", "Run tests with `make test`."),
    ("## `packages/a`\nRun tests with `npm test`.", "## `packages/b`\nRun tests with `pytest`."),
    ("| `npm test` | Run tests |", "| `npm run test:e2e` | Run e2e tests |"),
    ("Run the tests with `npm test` (uses `vitest`).", "Run tests with `npm test`."),
    ("Run tests with `cargo test -p core`.", "Run tests with `cargo nextest run`."),
    ("Use `pytest` fixtures in tests.", "Use `unittest.mock` in tests."),
    ("Use `testEffect` from `test/lib/effect.ts` for tests.", "Run tests with `bun test`."),
    ("Run regression tests with `make regress`.", "Run tests with `make test`."),
    ("回帰テストは `make regress` を実行", "テストは `make test` を実行"),
    ("Run tests with `pytest tests/unit`.", "Run tests with `npx playwright test`."),
    ("Run tests with `xdist`.", "Run tests with `pytest`."),
    ("Run tests with `pytest-xdist`.", "Run tests with `acme-test`."),
    ("Use `hypothesis` for testing.", "Use `freezegun` to run tests."),
    ("Before running tests, use `direnv`.", "Before running tests, use `mise`."),
    ("Run tests with `../other/test.sh`.", "Run tests with `/opt/test.sh`."),
    ("Run test scripts with `osascript`.", "Run tests with `other-tool`."),
    ("Run tests with `npm t`.", "Run tests with `npm test`."),
]


def conflicts(root: Path, rule: str) -> list[str]:
    return [finding.severity for finding in lint(root) if finding.rule_id == rule]


@pytest.mark.parametrize("split", [True, False])
@pytest.mark.parametrize(("first", "second"), CONFLICTING_TESTS)
def test_conflicting_test_commands(tmp_path: Path, first: str, second: str, split: bool) -> None:
    (tmp_path / "AGENTS.md").write_text(first if split else f"{first}\n{second}", encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text(second if split else "", encoding="utf-8")
    assert conflicts(tmp_path, "C004") == ["error"]


@pytest.mark.parametrize("split", [True, False])
@pytest.mark.parametrize(("first", "second"), COMPATIBLE_TESTS)
def test_compatible_test_commands(tmp_path: Path, first: str, second: str, split: bool) -> None:
    (tmp_path / "AGENTS.md").write_text(first if split else f"{first}\n{second}", encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text(second if split else "", encoding="utf-8")
    assert not conflicts(tmp_path, "C004")


@pytest.mark.parametrize(
    ("name", "content", "command", "other"),
    [
        ("package.json", '{"scripts":{"test":"vitest run"}}', "npm test", "vitest"),
        ("package.json", '{"scripts":{"test":"vitest run"}}', "pnpm test", "pnpm vitest"),
        ("Makefile", "test:\n\tuv run pytest\n", "make test", "pytest"),
        ("Makefile", "test:\n\tnpm run test\n", "make test", "npm test"),
        ("tox.ini", "[testenv]\ncommands = pytest\n", "tox", "pytest"),
        ("scripts/test.sh", "python -m pytest\n", "./scripts/test.sh", "pytest"),
    ],
)
def test_wrapper_and_its_runner_are_the_same(
    tmp_path: Path, name: str, content: str, command: str, other: str
) -> None:
    for first, second in ((command, other), (other, command)):
        text = f"Run tests with `{first}`.\nRun tests with `{second}`.\n"
        (tmp_path / "AGENTS.md").write_text(text, encoding="utf-8")
        assert conflicts(tmp_path, "C004") == ["error"]
    path = tmp_path / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(content, encoding="utf-8")
    assert not conflicts(tmp_path, "C004")
    text = f"Run tests with `{command}`.\nRun tests with `python -m unittest`.\n"
    (tmp_path / "AGENTS.md").write_text(text, encoding="utf-8")
    assert conflicts(tmp_path, "C004") == ["error"]


@pytest.mark.parametrize(
    "line", ["Use uv, not `npm install` or `yarn add`.", "`npm run build` ではなく uv を使用。"]
)
def test_rejected_command_is_not_a_specified_manager(tmp_path: Path, line: str) -> None:
    (tmp_path / "pnpm-lock.yaml").write_text("", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(f"{line}\nUse pnpm.\n", encoding="utf-8")
    assert not conflicts(tmp_path, "D001")
    assert not conflicts(tmp_path, "C002")


def write_tests(root: Path, first: str, second: str) -> None:
    text = f"Run tests with `{first}`.\nRun tests with `{second}`.\n"
    (root / "AGENTS.md").write_text(text, encoding="utf-8")


VITEST = '{"scripts":{"test":"vitest"}}'


@pytest.mark.parametrize(
    ("link", "target", "content", "command", "other"),
    [
        ("scripts/test.sh", "secret", "pytest", "./scripts/test.sh", "pytest"),
        ("Makefile", "secret", "pytest", "make test", "pytest"),
        ("package.json", "secret", VITEST, "npm test", "vitest"),
        ("scripts", "", "pytest", "./scripts/test.sh", "pytest"),  # 親ディレクトリのリンク。
    ],
)
def test_definition_outside_the_root_is_not_read(
    tmp_path: Path, link: str, target: str, content: str, command: str, other: str
) -> None:
    """リンクをたどって、検査対象の外にあるファイルの中身を結果に反映しない。"""
    root, outside = tmp_path / "repo", tmp_path / "outside"
    outside.mkdir()
    (outside / (target or "test.sh")).write_text(content, encoding="utf-8")
    (root / link).parent.mkdir(parents=True)
    (root / link).symlink_to(outside / target)
    write_tests(root, command, other)
    assert conflicts(root, "C004") == ["error"]


def test_definition_in_a_linked_directory_inside_the_root(tmp_path: Path) -> None:
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/test.sh").write_text("pytest", encoding="utf-8")
    (tmp_path / "scripts").symlink_to("tools")
    write_tests(tmp_path, "./scripts/test.sh", "pytest")
    assert not conflicts(tmp_path, "C004")
    (tmp_path / "scripts").unlink()
    (tmp_path / "scripts").symlink_to("scripts")  # 自分自身を指すリンク。
    assert conflicts(tmp_path, "C004") == ["error"]


@pytest.mark.parametrize(
    ("name", "content", "command", "other"),
    [
        ("pytest", "unittest", "pytest", "python -m unittest"),
        ("cargo", "npm test", "cargo test", "npm test"),
    ],
)
def test_file_named_like_a_tool_is_not_a_definition(
    tmp_path: Path, name: str, content: str, command: str, other: str
) -> None:
    (tmp_path / name).write_text(content, encoding="utf-8")
    write_tests(tmp_path, command, other)
    assert conflicts(tmp_path, "C004") == ["error"]


@pytest.mark.parametrize(
    ("name", "content", "command", "other"),
    [
        ("Makefile", "test:\n\tunittest\n", "make test", "pytest"),
        ("tox.ini", "commands = unittest\n", "tox", "pytest"),
        ("package.json", '{"scripts":{"test":"mocha"}}', "npm test", "vitest"),
    ],
)
def test_unreadable_definition(
    tmp_path: Path, name: str, content: str, command: str, other: str
) -> None:
    """権限がなくても検査を続ける。管理者のように読める環境でも、結果は同じになる。"""
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    path.chmod(0)
    write_tests(tmp_path, command, other)
    try:
        # S002 は、読めないだけの Makefile に定義がないとは指摘しない。
        assert [finding.rule_id for finding in lint(tmp_path)] == ["C004"]
    finally:
        path.chmod(0o600)


@pytest.mark.parametrize(
    "content",
    [
        '{ // comment\n "scripts": {"test": "vitest"}\n}',
        "[]",
        '{"scripts":[]}',
        "[" * 100_000,
        None,
    ],
)
def test_broken_package_json_does_not_stop_the_check(tmp_path: Path, content: str | None) -> None:
    path = tmp_path / "package.json"
    if content is None:
        path.mkdir()
    else:
        path.write_text(content, encoding="utf-8")
    write_tests(tmp_path, "npm test", "vitest")
    assert conflicts(tmp_path, "C004") == ["error"]


@pytest.mark.parametrize(
    ("name", "command"), [("tox.ini", "tox"), ("scripts/test.sh", "./scripts/test.sh")]
)
def test_definition_that_is_not_utf8(tmp_path: Path, name: str, command: str) -> None:
    (tmp_path / name).parent.mkdir(exist_ok=True)
    (tmp_path / name).write_bytes(b"\xff\xfe\x00\npytest\n")
    write_tests(tmp_path, command, "pytest")
    assert not conflicts(tmp_path, "C004")


def test_makefile_that_is_not_utf8(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_bytes(b"# \xff\xfe\ntest:\n\tpytest\n")
    (tmp_path / "AGENTS.md").write_text("`make test`\n`make missing`\n", encoding="utf-8")
    assert [(finding.rule_id, finding.line) for finding in lint(tmp_path)] == [("S002", 2)]


def test_directory_named_makefile_defines_nothing(tmp_path: Path) -> None:
    (tmp_path / "Makefile").mkdir()
    write_tests(tmp_path, "make test", "pytest")
    assert {finding.rule_id for finding in lint(tmp_path)} == {"C004", "S002"}


def test_comment_in_a_definition_is_not_a_call(tmp_path: Path) -> None:
    makefile = "# Do not use pytest\ntest:\n\t# pytest\n\tpython -m unittest\n"
    (tmp_path / "Makefile").write_text(makefile, encoding="utf-8")
    write_tests(tmp_path, "make test", "pytest")
    assert conflicts(tmp_path, "C004") == ["error"]
    write_tests(tmp_path, "make test", "python -m unittest")
    assert not conflicts(tmp_path, "C004")


def test_large_definition_is_read_once_and_partially(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """指示の組み合わせごとに読み直さず、上限より後ろは読まない。"""
    reads = []
    original = core._test_definition

    def spy(base: Path, base_root: Path, tool: str) -> str:
        reads.append((base, tool))
        return original(base, base_root, tool)

    monkeypatch.setattr(core, "_test_definition", spy)
    filler = "x = 1\n" * (2 * 1024 * 1024 // 6)
    (tmp_path / "Makefile").write_text(f"{filler}test:\n\tpytest\n", encoding="utf-8")
    write_tests(tmp_path, "make test", "pytest")
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(text * 20, encoding="utf-8")
    started = time.perf_counter()
    assert conflicts(tmp_path, "C004")
    assert time.perf_counter() - started < 2
    assert sorted(reads) == [(tmp_path, "make test"), (tmp_path, "pytest")]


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


def test_references_from_a_nested_project(tmp_path: Path) -> None:
    """ルートからのパスを認め、移動や削除で切れた参照は検出し続ける。"""
    package = tmp_path / "packages/a"
    for path in ("docs/arch.md", "scripts/ci.sh", "packages/a/src/index.ts", "build/ci.md"):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("x", encoding="utf-8")
    (package / "package.json").write_text("{}", encoding="utf-8")
    references = ["docs/arch.md", "scripts/ci.sh", "src/index.ts", "build/ci.md"]
    lines = [f"See `{reference}`." for reference in references]
    (package / "AGENTS.md").write_text("\n".join(lines), encoding="utf-8")
    assert not conflicts(tmp_path, "S001")
    (tmp_path / "docs/design").mkdir()
    (tmp_path / "docs/arch.md").rename(tmp_path / "docs/design/arch.md")
    (tmp_path / "scripts/ci.sh").rename(tmp_path / "scripts/build.sh")
    (package / "src/index.ts").unlink()
    (tmp_path / "build/ci.md").rename(tmp_path / "build/old.md")  # build/ 自体は実在する。
    assert [finding.line for finding in lint(tmp_path) if finding.rule_id == "S001"] == [1, 2, 3, 4]


@pytest.mark.parametrize(
    ("reference", "expected"),
    [("", False), (".", False), ("./", False), ("build/a.js", True), ("src/build/a.js", False)],
)
def test_generated_path_without_parts(tmp_path: Path, reference: str, expected: bool) -> None:
    """Path(".").parts は空なので、先頭の要素があるとは限らない。"""
    assert _is_generated(reference, [tmp_path]) is expected


def test_same_missing_reference_is_reported_once_per_file(tmp_path: Path) -> None:
    """同じ参照切れは各ファイルで最初の1件だけを指摘し、違う参照は漏らさない。"""
    text = "See `gone.md` and `other.md`.\n\nSee [x](gone.md).\nSee `gone.md` and `third.md`.\n"
    (tmp_path / "AGENTS.md").write_text(text, encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text("\nSee `gone.md`.\n", encoding="utf-8")
    found = [
        (finding.file, finding.line, finding.message.split('"')[1])
        for finding in lint(tmp_path)
        if finding.rule_id == "S001"
    ]
    assert found == [
        ("AGENTS.md", 1, "gone.md"),
        ("AGENTS.md", 1, "other.md"),
        ("AGENTS.md", 4, "third.md"),
        ("CLAUDE.md", 2, "gone.md"),
    ]


def test_suppressed_reference_does_not_hide_the_next_one(tmp_path: Path) -> None:
    comment = "<!-- agents-md-lint-disable-next-line S001 -->"
    text = f"{comment}\nSee `gone.md`.\nSee `gone.md`.\nSee `gone.md`.\n"
    (tmp_path / "AGENTS.md").write_text(text, encoding="utf-8")
    assert [finding.line for finding in lint(tmp_path) if finding.rule_id == "S001"] == [3]


@pytest.mark.parametrize(
    "text",
    [
        "run test " * 4000 + "`npm test`",
        "use a-" * 9000 + " test `npm test`",
        "run test " + " " * 50_000 + "`pytest`",
        "run test " + "," * 50_000 + "`pytest`",
        "`" * 50_000 + "a`",
        "`" * 400_000 + "a`",
        "use `npm x`" + " " * 50_000 + "x",
        "use npm or" + " " * 50_000 + "x",
        "Use uv, not " + "`npm install` or " * 20_000 + "x",
        "`a b` " * 20_000 + "を使用",
    ],
    ids=lambda text: f"{text[:12]}-{len(text)}",
)
def test_long_line_is_checked_in_time(tmp_path: Path, text: str) -> None:
    """他人の pull request を検査しても、長い1行で CI が止まらない。"""
    (tmp_path / "AGENTS.md").write_text(text, encoding="utf-8")
    started = time.perf_counter()
    lint(tmp_path)
    assert time.perf_counter() - started < 5
