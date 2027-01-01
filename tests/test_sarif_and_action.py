"""SARIF 2.1.0 出力と、リポジトリ直下の composite action の検査。"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

from agents_md_lint import __version__
from agents_md_lint.cli import main
from agents_md_lint.core import RULES, Finding
from agents_md_lint.sarif import RULE_DETAILS, to_sarif

REPOSITORY = Path(__file__).resolve().parents[1]
CONFLICT = "must deploy\nnever deploy\n"
INPUT_DEFAULTS = {
    "path": ".",
    "format": "text",
    "max-age-days": "365",
    "config": "",
    "sarif-file": "",
    "fail-on-error": "true",
    "lang": "en",
}


@pytest.fixture(autouse=True)
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """GitHub Actions のワークスペースと同じく、検査対象のルートで実行する。"""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def write(root: Path, name: str, content: str = "") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def sarif(capsys: pytest.CaptureFixture[str], *args: str, code: int = 0) -> dict[str, Any]:
    assert main([*args, "--format", "sarif"]) == code
    data: dict[str, Any] = json.loads(capsys.readouterr().out)
    return data


def uris(data: dict[str, Any]) -> list[str]:
    return [
        result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
        for result in data["runs"][0]["results"]
    ]


# SARIF 出力


def test_document_structure_and_rules(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    data = sarif(capsys, code=1)
    assert set(data) == {"$schema", "version", "runs"}
    assert data["version"] == "2.1.0"
    assert data["$schema"].startswith("https://") and "sarif-2.1.0" in data["$schema"]
    assert len(data["runs"]) == 1
    driver = data["runs"][0]["tool"]["driver"]
    assert driver["name"] == "agents-md-lint"
    assert driver["version"] == __version__
    assert [rule["id"] for rule in driver["rules"]] == list(RULES)
    for rule in driver["rules"]:
        severity, description = RULES[rule["id"]]
        assert rule["defaultConfiguration"] == {"level": severity}
        assert rule["shortDescription"] == {"text": description}
        # GitHub は必須項目の空文字列を受け付けない。
        assert rule["fullDescription"]["text"] and rule["help"]["text"]


def test_rule_details_cover_every_rule() -> None:
    assert list(RULE_DETAILS) == list(RULES)
    names = [name for name, _ in RULE_DETAILS.values()]
    assert len(set(names)) == len(names)


def test_result_maps_rule_severity_and_location(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(workspace, "AGENTS.md", f"{CONFLICT}`絵😀` `absent.md`\n")
    data = sarif(capsys, "--lang", "ja", code=1)
    rules = data["runs"][0]["tool"]["driver"]["rules"]
    conflict, missing = data["runs"][0]["results"]
    assert (conflict["ruleId"], conflict["level"]) == ("C001", "error")
    assert (missing["ruleId"], missing["level"]) == ("S001", "warning")
    for result in (conflict, missing):
        assert rules[result["ruleIndex"]]["id"] == result["ruleId"]
    assert "absent.md" in missing["message"]["text"]
    assert "修正ヒント: " in missing["message"]["text"]
    assert conflict["locations"] == [
        {
            "physicalLocation": {
                "artifactLocation": {"uri": "AGENTS.md", "uriBaseId": "%SRCROOT%"},
                "region": {"startLine": 2, "startColumn": 1, "endLine": 2, "endColumn": 13},
            }
        }
    ]
    # 列は UTF-16 の単位で数えるため、絵文字は2と数える。
    assert data["runs"][0]["columnKind"] == "utf16CodeUnits"
    region = missing["locations"][0]["physicalLocation"]["region"]
    assert region == {"startLine": 3, "startColumn": 1, "endLine": 3, "endColumn": 18}


def test_severity_override_changes_result_level(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(workspace, "AGENTS.md", f"{CONFLICT}`absent.md`\n")
    write(workspace, ".agents-md-lint.toml", '[severity]\nC001 = "warning"\nS001 = "error"\n')
    levels = {r["ruleId"]: r["level"] for r in sarif(capsys, code=1)["runs"][0]["results"]}
    assert levels == {"C001": "warning", "S001": "error"}


@pytest.mark.parametrize("content", ["", None])
def test_empty_findings_are_valid(
    workspace: Path, capsys: pytest.CaptureFixture[str], content: str | None
) -> None:
    if content is not None:
        write(workspace, "AGENTS.md", content)
    data = sarif(capsys)
    assert data["version"] == "2.1.0"
    assert data["runs"][0]["results"] == []
    assert len(data["runs"][0]["tool"]["driver"]["rules"]) == len(RULES)


def test_empty_file_has_one_based_region(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(workspace, "skills/a/SKILL.md")
    results = sarif(capsys, code=1)["runs"][0]["results"]
    assert [result["ruleId"] for result in results] == ["K001", "K001"]
    region = results[0]["locations"][0]["physicalLocation"]["region"]
    assert region == {"startLine": 1, "startColumn": 1, "endLine": 1, "endColumn": 1}


@pytest.mark.parametrize(
    ("line", "start_line", "end_column"), [(-1, 1, 1), (0, 1, 1), (1, 1, 6), (2, 2, 4), (3, 3, 1)]
)
def test_region_handles_out_of_range_line(
    workspace: Path, line: int, start_line: int, end_column: int
) -> None:
    write(workspace, "AGENTS.md", "first\nend\n")
    data: dict[str, Any] = to_sarif(
        [Finding("S001", "warning", "AGENTS.md", line, "説明", "ヒント")], workspace
    )
    region = data["runs"][0]["results"][0]["locations"][0]["physicalLocation"]["region"]
    assert region == {
        "startLine": start_line,
        "startColumn": 1,
        "endLine": start_line,
        "endColumn": end_column,
    }


def test_each_file_is_read_once(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = write(workspace, "AGENTS.md", "a\nbb\n").resolve()
    second = write(workspace, "docs/AGENTS.md", "cccc\n").resolve()
    findings = [
        Finding("S001", "warning", file, line, "説明", "ヒント")
        for file, line in [("AGENTS.md", 1), ("docs/AGENTS.md", 1), ("AGENTS.md", 2)]
    ]
    read: list[Path] = []
    original = Path.read_text

    def read_text(path: Path, *args: Any, **kwargs: Any) -> str:
        read.append(path)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_text)
    data: dict[str, Any] = to_sarif(findings, workspace)
    assert sorted(read) == sorted([first, second])
    columns = [
        result["locations"][0]["physicalLocation"]["region"]["endColumn"]
        for result in data["runs"][0]["results"]
    ]
    assert columns == [2, 5, 3]


@pytest.mark.parametrize("target", ["packages/app", "packages/app/AGENTS.md"])
def test_uri_is_relative_to_repository_for_subdirectory(
    workspace: Path, capsys: pytest.CaptureFixture[str], target: str
) -> None:
    write(workspace, "packages/app/AGENTS.md", CONFLICT)
    expected = ["packages/app/AGENTS.md"]
    assert uris(sarif(capsys, target, code=1)) == expected
    assert uris(sarif(capsys, str(workspace / target), code=1)) == expected


def test_uri_outside_current_directory_stays_relative(
    workspace: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    write(workspace, "repo/docs/AGENTS.md", CONFLICT)
    (workspace / "other").mkdir()
    monkeypatch.chdir(workspace / "other")
    assert uris(sarif(capsys, "../repo", code=1)) == ["docs/AGENTS.md"]


def test_uri_is_percent_encoded_and_output_is_ascii(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(workspace, "a b/設計/AGENTS.md", CONFLICT)
    assert main(["--format", "sarif"]) == 1
    output = capsys.readouterr().out
    assert output.isascii()
    assert uris(json.loads(output)) == ["a%20b/%E8%A8%AD%E8%A8%88/AGENTS.md"]


def test_execution_error_writes_no_sarif(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["missing", "--format", "sarif", "--lang", "ja"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "実行できません" in captured.err


def test_no_runtime_dependencies() -> None:
    project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["dependencies"] == []
    assert "optional-dependencies" not in project


# action.yml


@pytest.fixture(scope="module")
def action() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((REPOSITORY / "action.yml").read_text(encoding="utf-8"))
    return data


def run_action(
    action: dict[str, Any], workspace: Path, **overrides: str
) -> tuple[int, dict[str, str], str]:
    """action.yml の式を GitHub の代わりに置換し、検査の step を bash で実行する。"""
    inputs = {name: str(spec["default"]) for name, spec in action["inputs"].items()}
    inputs |= {name.replace("_", "-"): value for name, value in overrides.items()}
    context = {
        "steps.python.outputs.python-path": sys.executable,
        "github.action_path": str(REPOSITORY),
        **{f"inputs.{name}": value for name, value in inputs.items()},
    }
    step = action["runs"]["steps"][1]
    env = {
        name: re.sub(r"\$\{\{ (.+?) \}\}", lambda match: context[match[1]], value)
        for name, value in step["env"].items()
    }
    output = workspace / "github_output"
    output.write_text("", encoding="utf-8")
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
        cwd=workspace,
        env={"PATH": "/usr/bin:/bin", "GITHUB_OUTPUT": str(output), **env},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    outputs = dict(line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines())
    return result.returncode, outputs, result.stdout + result.stderr


def test_action_metadata(action: dict[str, Any]) -> None:
    assert action["name"] and action["branding"]
    assert len(action["description"]) < 125
    assert {n: spec["default"] for n, spec in action["inputs"].items()} == INPUT_DEFAULTS
    assert all(spec["description"] for spec in action["inputs"].values())
    assert {n: spec["value"] for n, spec in action["outputs"].items()} == {
        "exit-code": "${{ steps.lint.outputs.exit-code }}",
        "sarif-path": "${{ steps.lint.outputs.sarif-path }}",
    }
    assert action["runs"]["using"] == "composite"


def test_action_steps_are_pinned_and_injection_safe(action: dict[str, Any]) -> None:
    setup, lint_step = action["runs"]["steps"]
    assert re.fullmatch(r"actions/setup-python@[0-9a-f]{40}", setup["uses"])
    assert setup["with"]["update-environment"] is False
    assert (setup["id"], lint_step["id"]) == ("python", "lint")
    assert lint_step["shell"] == "bash"
    # 入力をシェルへ直接展開しない。すべての入力は環境変数で渡す。
    assert "${{" not in lint_step["run"]
    passed = re.findall(r"inputs\.([\w-]+)", " ".join(lint_step["env"].values()))
    assert sorted(passed) == sorted(INPUT_DEFAULTS)


@pytest.mark.parametrize(
    ("content", "fail_on_error", "status", "code"),
    [
        (CONFLICT, "true", 1, "1"),
        (CONFLICT, "false", 0, "1"),
        ("`absent.md`\n", "true", 0, "0"),
        ("", "true", 0, "0"),
    ],
)
def test_action_exit_code(
    action: dict[str, Any],
    workspace: Path,
    content: str,
    fail_on_error: str,
    status: int,
    code: str,
) -> None:
    write(workspace, "AGENTS.md", content)
    result = run_action(action, workspace, fail_on_error=fail_on_error, lang="ja")
    assert result[:2] == (status, {"exit-code": code, "sarif-path": ""})
    assert ("エラー C001" in result[2]) == (content == CONFLICT)


def test_action_writes_sarif_even_when_failing(action: dict[str, Any], workspace: Path) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    target = "out dir/result.sarif"
    status, outputs, log = run_action(action, workspace, sarif_file=target, lang="ja")
    assert (status, outputs) == (1, {"exit-code": "1", "sarif-path": target})
    assert "エラー C001" in log
    data = json.loads((workspace / target).read_text(encoding="utf-8"))
    assert uris(data) == ["AGENTS.md"]


def test_action_sarif_format_uses_default_file(action: dict[str, Any], workspace: Path) -> None:
    write(workspace, "AGENTS.md")
    status, outputs, _ = run_action(action, workspace, format="sarif")
    assert (status, outputs) == (0, {"exit-code": "0", "sarif-path": "agents-md-lint.sarif"})
    data = json.loads((workspace / "agents-md-lint.sarif").read_text(encoding="utf-8"))
    assert data["runs"][0]["results"] == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"path": "missing"},
        {"config": "missing.toml"},
        {"max_age_days": "-1"},
        {"max_age_days": "abc"},
        {"format": "xml"},
        {"fail_on_error": "yes"},
    ],
)
def test_action_execution_error_always_fails(
    action: dict[str, Any], workspace: Path, overrides: dict[str, str]
) -> None:
    write(workspace, "AGENTS.md")
    options = {"sarif_file": "result.sarif", "fail_on_error": "false", **overrides}
    status, outputs, _ = run_action(action, workspace, **options)
    assert (status, outputs) == (2, {"exit-code": "2", "sarif-path": ""})
    assert not (workspace / "result.sarif").exists()


@pytest.mark.parametrize("log_format", ["text", "sarif"])
@pytest.mark.parametrize("target", [".", "existing", "existing/", "new/."])
def test_action_rejects_directory_as_sarif_file(
    action: dict[str, Any], workspace: Path, target: str, log_format: str
) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    (workspace / "existing").mkdir()
    status, outputs, log = run_action(
        action, workspace, sarif_file=target, format=log_format, fail_on_error="false", lang="ja"
    )
    assert (status, outputs) == (2, {"exit-code": "2", "sarif-path": ""})
    assert "::error::sarif-file にはディレクトリではなく" in log
    assert list((workspace / "existing").iterdir()) == []


@pytest.mark.parametrize("target", ["AGENTS.md/out.sarif", "AGENTS.md/nested/out.sarif"])
def test_action_reports_uncreatable_sarif_parent(
    action: dict[str, Any], workspace: Path, target: str
) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    status, outputs, log = run_action(
        action, workspace, sarif_file=target, fail_on_error="false", lang="ja"
    )
    assert (status, outputs) == (2, {"exit-code": "2", "sarif-path": ""})
    assert "::error::sarif-file の親ディレクトリを作成できません" in log
    assert (workspace / "AGENTS.md").read_text(encoding="utf-8") == CONFLICT


def test_action_reports_unwritable_sarif_file(action: dict[str, Any], workspace: Path) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    # 末尾が / の存在しないパスへは、root で実行しても移動できない。
    status, outputs, log = run_action(
        action, workspace, sarif_file="missing/", fail_on_error="false", lang="ja"
    )
    assert (status, outputs) == (2, {"exit-code": "2", "sarif-path": ""})
    assert "::error::sarif-file に書き込めません" in log
    assert not (workspace / "missing").exists()


@pytest.mark.parametrize("newline", ["\n", "\r", "\r\n"])
def test_action_rejects_newline_in_sarif_file(
    action: dict[str, Any], workspace: Path, newline: str
) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    target = f"out.sarif{newline}exit-code=0{newline}::warning::injected"
    status, outputs, log = run_action(
        action, workspace, sarif_file=target, fail_on_error="false", lang="ja"
    )
    assert (status, outputs) == (2, {"exit-code": "2", "sarif-path": ""})
    # 辞書では重複した行を検出できないため、ファイル全体も確認する。
    assert (workspace / "github_output").read_bytes() == b"exit-code=2\nsarif-path=\n"
    assert "::error::sarif-file に改行" in log
    assert "injected" not in log
    assert sorted(path.name for path in workspace.iterdir()) == ["AGENTS.md", "github_output"]


def test_action_keeps_existing_sarif_when_lint_fails(
    action: dict[str, Any], workspace: Path
) -> None:
    existing = write(workspace, "result.sarif", "previous")
    status, outputs, _ = run_action(action, workspace, path="missing", sarif_file="result.sarif")
    assert (status, outputs) == (2, {"exit-code": "2", "sarif-path": ""})
    assert existing.read_text(encoding="utf-8") == "previous"


def test_action_replaces_existing_sarif(action: dict[str, Any], workspace: Path) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    existing = write(workspace, "result.sarif", "previous")
    mode = existing.stat().st_mode
    status, outputs, _ = run_action(action, workspace, sarif_file="result.sarif")
    assert (status, outputs) == (1, {"exit-code": "1", "sarif-path": "result.sarif"})
    assert uris(json.loads(existing.read_text(encoding="utf-8"))) == ["AGENTS.md"]
    # 一時ファイルの 0600 を引き継がず、通常のファイルと同じ権限にする。
    assert existing.stat().st_mode == mode


def test_action_clears_sarif_path_when_log_run_fails(
    action: dict[str, Any], workspace: Path
) -> None:
    write(workspace, "AGENTS.md")
    # SARIF を設定ファイルの位置へ出力し、ログ用の2回目の検査だけを失敗させる。
    status, outputs, log = run_action(
        action, workspace, sarif_file=".agents-md-lint.toml", lang="ja"
    )
    assert "SARIF を出力しました" in log
    assert (status, outputs) == (2, {"exit-code": "2", "sarif-path": ""})


def test_action_passes_age_and_config(action: dict[str, Any], workspace: Path) -> None:
    write(workspace, "AGENTS.md", "更新日: 2020-01-01\n")
    write(workspace, "strict.toml", '[severity]\nS003 = "error"\n')
    assert run_action(action, workspace, config="strict.toml")[0] == 1
    assert run_action(action, workspace, config="strict.toml", max_age_days="99999")[0] == 0


def test_action_does_not_execute_untrusted_input(action: dict[str, Any], workspace: Path) -> None:
    write(workspace, "AGENTS.md")
    # 検査対象のリポジトリにある同名モジュールと、入力に含まれるシェルの構文を実行しない。
    write(workspace, "json.py", "open('module-executed', 'w').close()\n")
    assert run_action(action, workspace, path="$(touch input-executed)")[0] == 2
    assert run_action(action, workspace)[0] == 0
    assert not (workspace / "module-executed").exists()
    assert not (workspace / "input-executed").exists()


def test_action_defaults_to_english(action: dict[str, Any], workspace: Path) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    status, _, log = run_action(action, workspace, sarif_file="out.sarif")
    assert status == 1 and log.isascii()
    assert "Wrote SARIF: out.sarif" in log and "error C001" in log
    data = json.loads((workspace / "out.sarif").read_text(encoding="utf-8"))
    assert data["runs"][0]["language"] == "en"


@pytest.mark.parametrize("lang", ["", "fr", "EN", "en\n::warning::injected"])
def test_action_rejects_unknown_language(
    action: dict[str, Any], workspace: Path, lang: str
) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    status, _, log = run_action(action, workspace, lang=lang, sarif_file="out.sarif")
    assert status == 2
    assert (workspace / "github_output").read_bytes() == b"exit-code=2\nsarif-path=\n"
    assert log == "::error::lang must be en or ja\n"
    assert not (workspace / "out.sarif").exists()


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"format": "xml"}, "::error::format must be"),
        ({"fail_on_error": "yes"}, "::error::fail-on-error must be"),
        ({"sarif_file": "a\nb"}, "::error::sarif-file must not contain newlines"),
        ({"sarif_file": "AGENTS.md/a"}, "::error::Cannot create the parent directory"),
        ({"sarif_file": "."}, "::error::sarif-file must be a file"),
        ({"sarif_file": "missing/"}, "::error::Cannot write sarif-file"),
        ({"path": "missing"}, "Could not run the checks: path does not exist"),
    ],
)
def test_action_errors_are_english(
    action: dict[str, Any], workspace: Path, overrides: dict[str, str], expected: str
) -> None:
    write(workspace, "AGENTS.md", CONFLICT)
    status, _, log = run_action(action, workspace, **overrides)
    assert status == 2
    assert expected in log and log.isascii()
