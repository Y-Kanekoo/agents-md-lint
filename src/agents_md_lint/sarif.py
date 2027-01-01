"""GitHub Code Scanning などへ渡す SARIF 2.1.0 への変換。"""

from pathlib import Path
from urllib.parse import quote

from agents_md_lint import __version__
from agents_md_lint.core import RULES, Finding

SCHEMA_URI = "https://json.schemastore.org/sarif-2.1.0.json"
REPOSITORY_URI = "https://github.com/Y-Kanekoo/agents-md-lint"
# RULES の日本語の説明と対になる、ルールの英語名と英語の説明。
RULE_DETAILS = {
    "C001": ("ConflictingDirectives", "The same action is both required and forbidden."),
    "C002": ("ConflictingPackageManagers", "Different package managers are specified."),
    "C003": ("ConflictingLanguages", "Different output languages are specified."),
    "C004": ("ConflictingTestCommands", "Different test commands are specified."),
    "S001": ("MissingReference", "A referenced file or directory does not exist."),
    "S002": ("UndefinedCommand", "A command target is not defined in the repository."),
    "S003": ("StaleDate", "A date is older than the allowed age."),
    "S004": ("DeprecatedTerm", "A configured deprecated term is used."),
    "D001": ("LockfileMismatch", "The package manager does not match the lockfile."),
    "D002": ("MissingToolConfiguration", "A framework or language has no configuration."),
    "D003": ("MissingTreeDirectory", "A directory in the documented tree does not exist."),
    "K001": ("MissingSkillFrontmatter", "SKILL.md lacks a name or description."),
    "K002": ("SkillNameMismatch", "The skill name differs from its directory name."),
    "K003": ("SkillDescriptionLength", "The skill description length is out of range."),
}


def _rule(rule_id: str) -> dict[str, object]:
    severity, description = RULES[rule_id]
    name, english = RULE_DETAILS[rule_id]
    return {
        "id": rule_id,
        "name": name,
        "shortDescription": {"text": description},
        "fullDescription": {"text": f"{description} / {english}"},
        "help": {
            "text": f"{description}\n{english}\n"
            f"設定と抑制の方法 / Configuration and suppression: {REPOSITORY_URI}#readme"
        },
        "helpUri": f"{REPOSITORY_URI}#readme",
        "defaultConfiguration": {"level": severity},
    }


def _region(lines: list[str], line: int) -> dict[str, int]:
    """行全体を範囲にする。

    GitHub の資料の表では開始・終了の行と列がすべて必須だが、同じ資料の例には startLine だけの
    ものもある。4項目の出力はどちらの解釈でも有効で、行全体が強調表示される。
    """
    text = lines[line - 1] if 1 <= line <= len(lines) else ""
    line = max(line, 1)  # SARIF の行番号は1以上。
    return {
        "startLine": line,
        "startColumn": 1,
        "endLine": line,
        "endColumn": len(text.encode("utf-16-le")) // 2 + 1,
    }


def to_sarif(findings: list[Finding], root: Path) -> dict[str, object]:
    """root は lint に渡した検査対象。"""
    root = root.resolve()
    base_root = root.parent if root.is_file() else root
    current = Path.cwd().resolve()
    # Code Scanning はリポジトリのルート基準で解釈するため、サブディレクトリの検査では
    # 実行場所からの相対パスにする。実行場所の外は検査対象からの相対パスのままにする。
    prefix = base_root.relative_to(current) if base_root.is_relative_to(current) else Path()
    rule_ids = list(RULES)
    # 同じファイルに指摘が複数あっても、読み込みは1回にする。
    lines_by_file = {
        file: (base_root / file).read_text(encoding="utf-8").splitlines()
        for file in {finding.file for finding in findings}
    }
    return {
        "$schema": SCHEMA_URI,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "agents-md-lint",
                        "version": __version__,
                        "informationUri": REPOSITORY_URI,
                        "rules": [_rule(rule_id) for rule_id in rule_ids],
                    }
                },
                "columnKind": "utf16CodeUnits",
                "results": [
                    {
                        "ruleId": finding.rule_id,
                        "ruleIndex": rule_ids.index(finding.rule_id),
                        "level": finding.severity,
                        "message": {"text": f"{finding.message}\n修正ヒント: {finding.hint}"},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {
                                        "uri": quote((prefix / finding.file).as_posix()),
                                        "uriBaseId": "%SRCROOT%",
                                    },
                                    "region": _region(lines_by_file[finding.file], finding.line),
                                }
                            }
                        ],
                    }
                    for finding in findings
                ],
            }
        ],
    }
