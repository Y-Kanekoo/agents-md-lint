"""英語と日本語の表示が、全ルール・全形式でそろっていることの検査。"""

import inspect
import io
import json
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable, Iterator
from pathlib import Path, PureWindowsPath
from string import Formatter
from typing import Any

import pytest
import yaml

import agents_md_lint
from agents_md_lint import CONFIG_FILE, REPOSITORY_URI, TOOL_NAME, __version__
from agents_md_lint.catalog import (
    CATALOG,
    DEFAULT_LANG,
    LANGS,
    UI,
    Lang,
    LocalizedTypeError,
    LocalizedValueError,
)
from agents_md_lint.cli import main
from agents_md_lint.core import (
    RULES,
    Config,
    Instruction,
    _check_cross_file,
    _check_tree_directory,
    lint,
    read_mapping,
)
from agents_md_lint.sarif import to_sarif

REPOSITORY = Path(__file__).resolve().parents[1]

JAPANESE = re.compile(r"[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]")
SKILL = "skills/a/SKILL.md"
CASES: dict[str, dict[str, str]] = {
    "C001": {"AGENTS.md": "must deploy\nnever deploy\n"},
    "C002": {"AGENTS.md": "Use npm\nUse pnpm\n"},
    "C003": {"AGENTS.md": "Respond in Japanese\nRespond in English\n"},
    "C004": {"AGENTS.md": "Run tests with `first`\nRun tests with `second`\n"},
    "S001": {"AGENTS.md": "`absent.md`\n"},
    "S002": {"AGENTS.md": "`make absent`\n"},
    "S003": {"AGENTS.md": "2020-01-01\n"},
    "S004": {"AGENTS.md": "old-model\n", ".agents-md-lint.toml": 'deprecated_terms=["old-model"]'},
    "D001": {"AGENTS.md": "Use npm\n", "pnpm-lock.yaml": ""},
    "D002": {"AGENTS.md": "Use pytest\n"},
    "D003": {"AGENTS.md": "+-- absent/\n"},
    "K001": {SKILL: ""},
    "K002": {SKILL: "---\nname: b\ndescription: long enough text\n---\n"},
    "K003": {SKILL: "---\nname: a\ndescription: short\n---\n"},
}


def strings(value: object) -> Iterator[str]:
    """JSON の全文字列。SARIF は ASCII で出力されるため、読み直してから調べる。"""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def visible(output: str, output_format: str) -> str:
    return output if output_format == "text" else "\n".join(strings(json.loads(output)))


@pytest.fixture(autouse=True)
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def write_files(root: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(content, encoding="utf-8")


def test_cases_cover_every_rule() -> None:
    assert list(CASES) == list(RULES) == list(CATALOG)


@pytest.mark.parametrize("output_format", ["text", "json", "sarif"])
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("rule_id", CASES)
def test_every_rule_in_every_language(
    workspace: Path,
    capsys: pytest.CaptureFixture[str],
    rule_id: str,
    lang: Lang,
    output_format: str,
) -> None:
    write_files(workspace, CASES[rule_id])
    status = main(["--lang", lang, "--format", output_format])
    output = capsys.readouterr().out
    assert status == int(RULES[rule_id][0] == "error")
    text = visible(output, output_format)
    # 日本語では必ず検出されることも確かめ、判定が空振りしていないことを保証する。
    assert bool(JAPANESE.search(text)) == (lang == "ja")
    assert CATALOG[rule_id].hint.get(lang) in text
    if output_format == "json":
        assert {finding["rule_id"] for finding in json.loads(output)} == {rule_id}
    if output_format == "sarif":
        run = json.loads(output)["runs"][0]
        assert run["language"] == run["tool"]["driver"]["language"] == lang


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(
    ("args", "files"),
    [
        (["--help"], {}),
        (["missing"], {}),
        (["missing", "--format", "json"], {}),
        (["--max-age-days", "-1"], {}),
        (["--config", "missing.toml"], {}),  # OSError。理由は Python の英語の文言になる。
        ([], {CONFIG_FILE: "unknown=[]"}),
        ([], {CONFIG_FILE: 'exclude="oops"'}),
        ([], {CONFIG_FILE: '[severity]\nS001="info"'}),
        ([], {CONFIG_FILE: 'disabled_rules=["BAD"]'}),
        ([], {"AGENTS.md": "`npm run test`\n", "package.json": "[]"}),  # not_object
    ],
)
def test_help_and_errors_are_localized(
    workspace: Path,
    capsys: pytest.CaptureFixture[str],
    lang: Lang,
    args: list[str],
    files: dict[str, str],
) -> None:
    write_files(workspace, {"AGENTS.md": "", **files})
    if args == ["--help"]:
        with pytest.raises(SystemExit) as stopped:
            main([*args, "--lang", lang])
        assert stopped.value.code == 0
    else:
        assert main([*args, "--lang", lang]) == 2
    captured = capsys.readouterr()
    text = visible(captured.out, "json" if "json" in args else "text") + captured.err
    assert bool(JAPANESE.search(text)) == (lang == "ja")
    if "package.json" in files:  # 見出しだけでなく、理由の文言も切り替わる。
        assert UI["not_object"].get(lang).split("{path}")[0] in text


def test_catalog_is_consistent() -> None:
    def fields(template: str) -> set[str]:
        return {name for _, name, _, _ in Formatter().parse(template) if name is not None}

    texts = [*UI.values()]
    for rule in CATALOG.values():
        texts += [rule.summary, rule.message, rule.hint]
        assert rule.detail.isascii()
        assert len(rule.name) <= 255
        # GitHub は説明を 1024 文字までしか受け付けない。
        assert len(f"{rule.summary.en} {rule.detail}") <= 1024
        # 狭い画面では最初の1文だけが表示される。
        assert rule.message.en.endswith(".")
        # summary と detail は空白でつなぐため、それぞれを文として閉じる。
        assert rule.summary.en.endswith(".") and rule.detail.endswith(".")
    for text in texts:
        assert text.en and text.en.isascii() and text.ja
        assert fields(text.en) == fields(text.ja)


def test_user_values_are_not_translated(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_files(
        workspace,
        {"AGENTS.md": "旧手順 {x}\n", ".agents-md-lint.toml": 'deprecated_terms=["旧手順 {x}"]'},
    )
    assert main(["--lang", "en"]) == 0
    assert CATALOG["S004"].message.en.format(term="旧手順 {x}") in capsys.readouterr().out


def test_default_language_is_the_same_everywhere(workspace: Path) -> None:
    """既定が入口ごとに食い違うと、日英の混ざった SARIF ができる。"""
    action = yaml.safe_load((REPOSITORY / "action.yml").read_text(encoding="utf-8"))
    assert action["inputs"]["lang"]["default"] == DEFAULT_LANG
    for function in (lint, to_sarif):
        assert inspect.signature(function).parameters["lang"].default == DEFAULT_LANG
    write_files(workspace, CASES["C001"])
    text = "\n".join(strings(to_sarif(lint(workspace), workspace)))
    assert not JAPANESE.search(text)


@pytest.mark.parametrize("lang", ["", "fr", "EN", "en-US", "english", "en\nja", None, ["en"]])
def test_unsupported_language_is_rejected(workspace: Path, lang: Any) -> None:
    """型検査を通らない呼び出しでも、別の言語や不正な SARIF を黙って返さない。"""
    calls: list[Callable[[], object]] = [
        lambda: lint(workspace, lang=lang),  # 指摘が0件でも検査する。
        lambda: to_sarif([], workspace, lang=lang),
        lambda: UI["error"].get(lang),
        lambda: LocalizedValueError("max_age_days").localized(lang),
    ]
    for call in calls:
        with pytest.raises(ValueError, match="^unsupported language: ") as error:
            call()
        assert str(error.value).endswith(repr(lang))


def test_language_changes_only_wording(workspace: Path) -> None:
    """位置・severity・順序は言語で変わらない。同じ行に複数の指摘がある例で確かめる。"""
    write_files(
        workspace,
        {"AGENTS.md": "Use npm\nUse yarn\nmust x\nnever x\nUse pnpm\ngpt-4-turbo `a.md` `b.md`\n"},
    )
    config = Config(deprecated_terms=["gpt-4-turbo", "gpt-4"])
    places = []
    for lang in LANGS:
        findings = lint(workspace, config, lang=lang)
        places.append([(f.file, f.line, f.rule_id, f.severity) for f in findings])
        # 片方がもう片方の前方一致になる値でも、値の順に並ぶ。
        template = CATALOG["S004"].message.get(lang)
        assert [f.message for f in findings if f.rule_id == "S004"] == [
            template.format(term="gpt-4"),
            template.format(term="gpt-4-turbo"),
        ]
    assert places[0] == places[1] and len(places[0]) >= 6


def test_error_types_are_separate(workspace: Path) -> None:
    write_files(workspace, {"bad.toml": "unknown=[]", "package.json": "[]"})
    with pytest.raises(LocalizedValueError) as value_error:
        Config.read(workspace / "bad.toml")
    with pytest.raises(LocalizedTypeError) as type_error:
        read_mapping(workspace / "package.json")
    assert isinstance(value_error.value, ValueError)
    assert not isinstance(value_error.value, TypeError)
    assert isinstance(type_error.value, TypeError)
    assert not isinstance(type_error.value, ValueError)


def test_windows_paths_use_forward_slashes(tmp_path: Path) -> None:
    emitted: list[dict[str, object]] = []

    def emit(rule: str, path: Path, line: int, values: dict[str, object], severity: object) -> None:
        emitted.append(values)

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
    assert emitted[0]["location"] == "a/AGENTS.md:1"
    assert emitted[1]["directory"] == "src/absent"


def test_abbreviated_option_does_not_select_language(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--l", "ja", "--help"])
    assert not JAPANESE.search(capsys.readouterr().out)


def test_names_are_consistent() -> None:
    """pyproject.toml と action.yml は Python の定数を参照できないため、一致を検査する。"""
    project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    package = agents_md_lint.__name__
    assert (project["name"], project["version"]) == (TOOL_NAME, __version__)
    assert project["scripts"] == {TOOL_NAME: f"{package}.cli:main"}
    assert project["urls"] == {
        "Homepage": REPOSITORY_URI,
        "Repository": REPOSITORY_URI,
        "Issues": f"{REPOSITORY_URI}/issues",
        "Changelog": f"{REPOSITORY_URI}/blob/main/CHANGELOG.md",
    }
    action = (REPOSITORY / "action.yml").read_text(encoding="utf-8")
    assert f" -m {package} " in action
    assert f":-{TOOL_NAME}.sarif}}" in action and CONFIG_FILE in action


# 端末の文字コード


def run_cli(
    workspace: Path, *args: str, encoding: str = "cp1252", **env: str
) -> subprocess.CompletedProcess[bytes]:
    base = {"PYTHONPATH": str(REPOSITORY / "src"), "PYTHONIOENCODING": encoding}
    return subprocess.run(
        [sys.executable, "-m", "agents_md_lint", *args],
        cwd=workspace,
        env={**os.environ, **base, **env},
        capture_output=True,
        check=False,
    )


@pytest.mark.parametrize("encoding", ["cp1252", "cp932", "ascii", "utf-8"])
@pytest.mark.parametrize("lang", ["en", "ja"])
def test_json_is_valid_in_any_encoding(workspace: Path, lang: str, encoding: str) -> None:
    r"""表せない文字を \x81 や \U0001f600 に置き換えると、JSON として読めなくなる。"""
    term = "絵😀\x81é"
    write_files(workspace, {"AGENTS.md": "絵😀\x81é\n"})
    write_files(workspace, {CONFIG_FILE: 'deprecated_terms=["絵😀\\u0081é"]'})
    result = run_cli(workspace, "--format", "json", "--lang", lang, encoding=encoding)
    assert (result.returncode, result.stderr) == (0, b"")
    assert term in json.loads(result.stdout)[0]["message"]
    # UTF-8 の出力は、これまでどおり文字のまま出す。
    assert result.stdout.isascii() == (encoding != "utf-8")
    error = run_cli(workspace, "無い😀", "--format", "json", "--lang", lang, encoding=encoding)
    assert error.returncode == 2
    assert "無い😀" in json.loads(error.stdout)["error"]


@pytest.mark.parametrize(
    ("args", "code"), [(["--help"], 0), ([], 0), (["無い"], 2), (["--format", "sarif"], 0)]
)
def test_text_output_never_crashes(workspace: Path, args: list[str], code: int) -> None:
    write_files(workspace, {"AGENTS.md": "`無い.md`\n"})
    result = run_cli(workspace, *args, "--lang", "ja")
    assert result.returncode == code
    assert b"Traceback" not in result.stderr


def test_main_restores_stdout(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Python から呼ばれても、呼び出し元の標準出力の設定を変えたままにしない。"""
    stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", stream)
    assert main(["--lang", "ja"]) == 0
    with pytest.raises(SystemExit):
        main(["--help", "--lang", "ja"])
    assert stream.errors == "strict"


@pytest.mark.parametrize("closed_pipe", [True, False])
def test_output_failure_is_not_an_error_finding(workspace: Path, closed_pipe: bool) -> None:
    """バッファに残った出力を終了時に書き出せない失敗を、終了コード 1（error あり）にしない。

    対象は、バッファに収まる少量の出力だけ。収まらない出力や PYTHONUNBUFFERED の指定時は
    print の時点で書き込みに失敗し、例外による終了コード 1 になる（このテストの対象外）。
    """
    # 実行環境の指定を引き継ぐと、バッファを使わない動作に変わる。
    env = {key: value for key, value in os.environ.items() if key != "PYTHONUNBUFFERED"}
    env["PYTHONPATH"] = str(REPOSITORY / "src")
    if closed_pipe:
        reader, output = os.pipe()
        os.close(reader)
    else:
        output = os.open(os.devnull, os.O_RDONLY)  # 空き容量の不足と同じく OSError になる。
    result = subprocess.run(
        [sys.executable, "-m", "agents_md_lint"],
        cwd=workspace,
        env=env,
        stdout=output,
        stderr=subprocess.PIPE,
        check=False,
    )
    os.close(output)
    assert result.returncode == 120  # 出力の失敗を表す Python の終了コード。
    assert b"Traceback" not in result.stderr


def test_output_failure_to_a_regular_file(workspace: Path) -> None:
    """os.devnull は Windows では端末とみなされ、行ごとに書き出される。通常のファイルで確かめる。"""
    env = {key: value for key, value in os.environ.items() if key != "PYTHONUNBUFFERED"}
    env["PYTHONPATH"] = str(REPOSITORY / "src")
    path = workspace / "output.txt"
    path.touch()
    with path.open("rb") as stream:  # 読み取り専用なので、書き出すと OSError になる。
        result = subprocess.run(
            [sys.executable, "-m", "agents_md_lint"],
            cwd=workspace,
            env=env,
            stdout=stream,
            stderr=subprocess.PIPE,
            check=False,
        )
    assert result.returncode == 120
    assert b"Traceback" not in result.stderr


def test_main_accepts_replaced_stdout(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """StringIO には reconfigure も文字コードもない。"""
    write_files(workspace, {"AGENTS.md": "`絵/a.md`\n"})
    stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stream)
    assert main(["--format", "json"]) == 0
    assert "絵/a.md" in stream.getvalue()


@pytest.mark.parametrize(("encoding", "is_ascii"), [("", False), ("nonexistent-codec-xyz", True)])
def test_json_accepts_unusual_encoding_names(
    workspace: Path, monkeypatch: pytest.MonkeyPatch, encoding: str, is_ascii: bool
) -> None:
    """差し替えた標準出力の文字コード名が空なら None と同じ扱い、未知なら ASCII にする。"""
    write_files(workspace, {"AGENTS.md": "`絵/a.md`\n"})
    stream = type("Stream", (io.StringIO,), {"encoding": encoding})()
    monkeypatch.setattr(sys, "stdout", stream)
    assert main(["--format", "json"]) == 0
    output = stream.getvalue()
    assert "絵/a.md" in json.loads(output)[0]["message"]
    assert output.isascii() == is_ascii


@pytest.mark.parametrize("output_format", ["text", "json"])
def test_main_accepts_missing_stdout(
    workspace: Path, monkeypatch: pytest.MonkeyPatch, output_format: str
) -> None:
    """Windows の pythonw などでは標準出力が None になる。"""
    monkeypatch.setattr(sys, "stdout", None)
    assert main(["--format", output_format]) == 0


def test_output_is_deterministic(workspace: Path) -> None:
    write_files(workspace, {"AGENTS.md": "Use npm\nUse pnpm\nUse yarn `a.md` `b.md`\n"})
    outputs = [
        run_cli(workspace, "--format", "sarif", PYTHONHASHSEED=seed, LC_ALL=locale).stdout
        for seed, locale in [("0", "C"), ("1", "ja_JP.UTF-8")]
    ]
    assert outputs[0] and outputs[0] == outputs[1]


@pytest.mark.parametrize("repository", ["bad-repo", "good-repo"])
@pytest.mark.parametrize("output_format", ["text", "json"])
def test_japanese_output_is_unchanged(
    repository: str, output_format: str, capsys: pytest.CaptureFixture[str]
) -> None:
    target = str(REPOSITORY / "examples" / repository)
    main([target, "--format", output_format, "--lang", "ja"])
    golden = REPOSITORY / f"tests/golden/{repository}.{output_format}"
    assert capsys.readouterr().out.encode() == golden.read_bytes()


# SARIF 2.1.0 の契約


def check_sarif_contract(document: Any, lang: str) -> None:
    """仕様と GitHub の必須条件のうち、出力する項目に関わるものを確かめる。

    キーを完全一致で調べるので、綴りの誤りも検出できる。項目を増やすときは、仕様を確認して
    ここにも足す。
    """
    assert set(document) == {"$schema", "version", "runs"}
    assert document["version"] == "2.1.0"
    (run,) = document["runs"]
    assert set(run) == {"tool", "language", "columnKind", "results"}
    assert run["columnKind"] == "utf16CodeUnits"
    assert set(run["tool"]) == {"driver"}
    driver = run["tool"]["driver"]
    assert set(driver) == {"name", "version", "informationUri", "language", "rules"}
    for language in (run["language"], driver["language"]):
        assert re.fullmatch(r"[a-zA-Z]{2}(-[a-zA-Z]{2})?", language) and language == lang
    assert [rule["id"] for rule in driver["rules"]] == list(CATALOG)
    texts = ("shortDescription", "fullDescription", "help")
    for rule in driver["rules"]:
        assert set(rule) == {"id", "name", "helpUri", "defaultConfiguration", *texts}
        assert 0 < len(rule["name"]) <= 255
        assert all(set(rule[key]) == {"text"} and rule[key]["text"] for key in texts)
        assert all(len(rule[key]["text"]) <= 1024 for key in texts[:2])
        assert rule["helpUri"].startswith("https://")
        assert rule["defaultConfiguration"]["level"] in {"error", "warning"}
    assert run["results"]
    for result in run["results"]:
        assert set(result) == {"ruleId", "ruleIndex", "level", "message", "locations"}
        assert driver["rules"][result["ruleIndex"]]["id"] == result["ruleId"]
        assert result["level"] in {"error", "warning"}
        assert set(result["message"]) == {"text"} and result["message"]["text"]
        (location,) = result["locations"]
        assert set(location) == {"physicalLocation"}
        physical = location["physicalLocation"]
        assert set(physical) == {"artifactLocation", "region"}
        assert set(physical["artifactLocation"]) == {"uri", "uriBaseId"}
        assert re.fullmatch(r"[A-Za-z0-9._~/%-]+", physical["artifactLocation"]["uri"])
        assert set(physical["region"]) == {"startLine", "startColumn", "endLine", "endColumn"}
        assert all(type(value) is int and value >= 1 for value in physical["region"].values())


@pytest.mark.parametrize("lang", LANGS)
def test_sarif_contract(workspace: Path, capsys: pytest.CaptureFixture[str], lang: Lang) -> None:
    for index, files in enumerate(CASES.values()):
        write_files(workspace, {f"例{index}/{name}": text for name, text in files.items()})
    main(["--format", "sarif", "--lang", lang])
    document = json.loads(capsys.readouterr().out)
    check_sarif_contract(document, lang)
    # 検査が空振りしていないことを、1か所ずつ壊した文書で確かめる。
    run = document["runs"][0]
    for target, key, value in [
        (run["tool"]["driver"], "language", "english"),
        (run["tool"]["driver"]["rules"][0]["fullDescription"], "text", "x" * 1025),
        (run["results"][0], "ruleIndex", 1),
        (run["results"][0]["message"], "text", ""),
        (run, "columnKind", "bytes"),
    ]:
        original, target[key] = target[key], value
        with pytest.raises(AssertionError):
            check_sarif_contract(document, lang)
        target[key] = original
    run["lanuage"] = lang
    with pytest.raises(AssertionError):
        check_sarif_contract(document, lang)
