"""GitHub Code Scanning などへ渡す SARIF 2.1.0 への変換。"""

from pathlib import Path
from urllib.parse import quote

from agents_md_lint import REPOSITORY_URI, TOOL_NAME, __version__
from agents_md_lint.catalog import CATALOG, DEFAULT_LANG, UI, Lang, render, validate_lang
from agents_md_lint.core import Finding

SCHEMA_URI = "https://json.schemastore.org/sarif-2.1.0.json"
# 互換のため残す。ルールの名前と英語の説明。
RULE_DETAILS = {rule_id: (rule.name, rule.summary.en) for rule_id, rule in CATALOG.items()}


def _rule(rule_id: str, lang: Lang) -> dict[str, object]:
    rule = CATALOG[rule_id]
    help_uri = f"{REPOSITORY_URI}#readme"
    if lang == "en":
        full = f"{rule.summary.en} {rule.detail}"
        help_text = (
            f"{full}\n\nHow to fix: {rule.hint.en}\n\nConfiguration and suppression: {help_uri}"
        )
    else:
        full = f"{rule.summary.ja} / {rule.summary.en}"
        help_text = (
            f"{rule.summary.ja}\n{rule.summary.en}\n"
            f"設定と抑制の方法 / Configuration and suppression: {help_uri}"
        )
    return {
        "id": rule_id,
        "name": rule.name,
        "shortDescription": {"text": rule.summary.get(lang)},
        "fullDescription": {"text": full},
        "help": {"text": help_text},
        "helpUri": help_uri,
        "defaultConfiguration": {"level": rule.severity},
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


def to_sarif(
    findings: list[Finding], root: Path, *, lang: Lang = DEFAULT_LANG
) -> dict[str, object]:
    """root と lang には、lint に渡した値と同じものを渡す。"""
    lang = validate_lang(lang)
    root = root.resolve()
    base_root = root.parent if root.is_file() else root
    current = Path.cwd().resolve()
    # Code Scanning はリポジトリのルート基準で解釈するため、サブディレクトリの検査では
    # 実行場所からの相対パスにする。実行場所の外は検査対象からの相対パスのままにする。
    prefix = base_root.relative_to(current) if base_root.is_relative_to(current) else Path()
    rule_ids = list(CATALOG)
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
                        "name": TOOL_NAME,
                        "version": __version__,
                        "informationUri": REPOSITORY_URI,
                        "language": lang,
                        "rules": [_rule(rule_id, lang) for rule_id in rule_ids],
                    }
                },
                "language": lang,
                "columnKind": "utf16CodeUnits",
                "results": [
                    {
                        "ruleId": finding.rule_id,
                        "ruleIndex": rule_ids.index(finding.rule_id),
                        "level": finding.severity,
                        "message": {
                            "text": f"{finding.message}\n"
                            + render(UI["hint"], lang, hint=finding.hint)
                        },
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
