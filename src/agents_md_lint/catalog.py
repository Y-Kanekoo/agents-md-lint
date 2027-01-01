"""利用者へ表示する文言の正本。英語と日本語を同じ場所に置き、片方の書き忘れを型で防ぐ。"""

from typing import Final, Literal, NamedTuple, get_args

Lang = Literal["en", "ja"]
Severity = Literal["error", "warning"]
LANGS: Final[tuple[Lang, ...]] = get_args(Lang)
DEFAULT_LANG: Final[Lang] = (
    "en"  # CLI と Python 関数の既定。action.yml の既定との一致はテストで守る。
)


def validate_lang(lang: str) -> Lang:
    """型検査を通らない呼び出しのために、実行時にも対応言語かを確かめる。"""
    if isinstance(lang, str):
        for supported in LANGS:
            if lang == supported:
                return supported
    raise ValueError(f"unsupported language: {lang!r}")


class Text(NamedTuple):
    en: str
    ja: str

    def get(self, lang: Lang) -> str:
        return self.en if validate_lang(lang) == "en" else self.ja


class Rule(NamedTuple):
    severity: Severity
    name: str  # SARIF の rule.name。翻訳しない。
    summary: Text
    message: Text  # str.format の置換項目は英語と日本語で一致させる。
    hint: Text
    detail: str  # 英語の fullDescription と help に使う補足。


CONFLICT_HINT = Text(
    "Clarify when each instruction applies, or align them.",
    "適用対象を明示するか指示を統一してください",
)
CONFLICT_JA = "{location} の「{previous}」と「{current}」が衝突します"
SCOPE = (
    "Instructions are compared within a file, between files in the same directory, and between "
    "parent and child directories, where a conflict is reported as a warning."
)

CATALOG: Final[dict[str, Rule]] = {
    "C001": Rule(
        "error",
        "ConflictingDirectives",
        Text("The same action is both required and forbidden.", "必須・禁止の矛盾"),
        Text("Conflicting directives: {current} here, {previous} at {location}.", CONFLICT_JA),
        CONFLICT_HINT,
        'Directives such as "always" or "must" are compared with "never", "do not" or "must not" '
        f"for the same action. {SCOPE}",
    ),
    "C002": Rule(
        "error",
        "ConflictingPackageManagers",
        Text("Different package managers are specified.", "パッケージマネージャ指定の矛盾"),
        Text('Package manager "{current}" conflicts with "{previous}" at {location}.', CONFLICT_JA),
        CONFLICT_HINT,
        f"npm, pnpm, yarn and bun form one group; pip, uv and poetry form another. {SCOPE}",
    ),
    "C003": Rule(
        "error",
        "ConflictingLanguages",
        Text("Different output languages are specified.", "出力言語指定の矛盾"),
        Text('Output language "{current}" conflicts with "{previous}" at {location}.', CONFLICT_JA),
        CONFLICT_HINT,
        "Japanese and English are compared for the same subject, such as responses, comments, "
        f"logs or documentation. {SCOPE}",
    ),
    "C004": Rule(
        "error",
        "ConflictingTestCommands",
        Text("Different test commands are specified.", "テストコマンド指定の矛盾"),
        Text('Test command "{current}" conflicts with "{previous}" at {location}.', CONFLICT_JA),
        Text(
            "Clarify when each instruction applies, align them, or suppress C004 for separate test "
            "stages.",
            CONFLICT_HINT.ja,
        ),
        "Commands that run the whole test suite are compared when they target the same kind of "
        "tests. Different stages (unit, e2e), components, languages and conditions are not "
        f"compared. {SCOPE}",
    ),
    "S001": Rule(
        "warning",
        "MissingReference",
        Text("A referenced file or directory does not exist.", "参照パスが存在しない"),
        Text('Referenced path "{reference}" does not exist.', "参照先 {reference} が存在しません"),
        Text(
            "Fix or remove the broken path, or create the missing file.",
            "指示書からの相対パスを修正するか参照先を用意してください",
        ),
        "Markdown links and paths in backticks are resolved from the instruction file, the nearest "
        "project directory and the repository root. Code blocks, URLs, absolute paths, globs and "
        "generated directories such as node_modules are skipped. Each missing path is reported once "
        "per file.",
    ),
    "S002": Rule(
        "warning",
        "UndefinedCommand",
        Text("A command target is not defined in the repository.", "コマンドの定義が見つからない"),
        Text(
            'Command "{command}" is not defined in project scripts or build files.',
            "{command} の定義が見つかりません",
        ),
        Text(
            "Define the target in package.json, pyproject.toml, Makefile, or justfile, or fix the "
            "command.",
            "スクリプト・依存宣言・ターゲットを確認してください",
        ),
        "Targets of npm run, pnpm, yarn, uv run, make and just are looked up in package.json, "
        "pyproject.toml, Makefile and justfile. Commands are never executed.",
    ),
    "S003": Rule(
        "warning",
        "StaleDate",
        Text("A date is older than the allowed age.", "記載日付が古い"),
        Text("Date {date} is more than {days} days old.", "日付 {date} が{days}日より古いです"),
        Text("Review the content and update the date.", "内容を再確認して日付を更新してください"),
        "Dates written as YYYY-MM-DD or YYYY/MM/DD are compared with the maximum age, which is "
        "365 days by default.",
    ),
    "S004": Rule(
        "warning",
        "DeprecatedTerm",
        Text("A configured deprecated term is used.", "非推奨語を使用している"),
        Text('Deprecated term "{term}" is used.', "非推奨語「{term}」があります"),
        Text("Replace it with the current term.", "現在有効な表現に更新してください"),
        "Terms listed in deprecated_terms are matched as case-insensitive substrings. The list is "
        "empty by default.",
    ),
    "D001": Rule(
        "warning",
        "LockfileMismatch",
        Text(
            "The package manager does not match the lockfile.", "ロックファイルと指定が一致しない"
        ),
        Text(
            'Package manager "{current}" does not match repository lockfile(s) (found: {actual}).',
            "指定 {current} とロックファイル {actual} が一致しません",
        ),
        Text(
            "Update the instruction or lockfile so they use the same package manager.",
            "指定とロックファイルを統一してください",
        ),
        "The package manager named in an instruction is compared with the lockfiles of the same "
        "ecosystem in the nearest project directory.",
    ),
    "D002": Rule(
        "warning",
        "MissingToolConfiguration",
        Text(
            "A framework or language has no configuration.",
            "フレームワーク・言語の設定が見つからない",
        ),
        Text(
            "No configuration or dependency found for {framework}.",
            "{framework} に対応する設定が見つかりません",
        ),
        Text(
            "Add the missing configuration or dependency, or update the instruction.",
            "設定ファイルまたは依存宣言を確認してください",
        ),
        "pytest, jest, vitest, TypeScript, Python and JavaScript are looked up in their usual "
        "configuration files and dependency declarations.",
    ),
    "D003": Rule(
        "warning",
        "MissingTreeDirectory",
        Text(
            "A directory in the documented tree does not exist.",
            "構成表のディレクトリが存在しない",
        ),
        Text(
            'Directory "{directory}" in the documented tree does not exist.',
            "構成表の {directory} が存在しません",
        ),
        Text(
            "Update the tree to match the current directories.",
            "構成表を現在のディレクトリに合わせてください",
        ),
        "Directories drawn in a text tree are checked from the nearest project directory.",
    ),
    "K001": Rule(
        "error",
        "MissingSkillFrontmatter",
        Text("SKILL.md lacks a name or description.", "必須フロントマターがない"),
        Text('Frontmatter must define "{key}".', "フロントマターに {key} が必要です"),
        Text(
            "Add a non-empty value to the frontmatter at the top of SKILL.md.",
            "先頭の --- 内に文字列を記載してください",
        ),
        "SKILL.md must start with frontmatter that contains a non-empty name and description.",
    ),
    "K002": Rule(
        "warning",
        "SkillNameMismatch",
        Text(
            "The skill name differs from its directory name.",
            "スキル名とディレクトリ名が一致しない",
        ),
        Text(
            'Skill name "{name}" differs from its directory name.',
            "name={name} とディレクトリ名が異なります",
        ),
        Text(
            "Rename the skill or its directory so that they match.",
            "name をディレクトリ名に合わせてください",
        ),
        "The name in SKILL.md is compared with the directory that contains the file.",
    ),
    "K003": Rule(
        "warning",
        "SkillDescriptionLength",
        Text("The skill description length is out of range.", "description の長さが範囲外"),
        Text(
            "The description should be 10 to 1024 characters long.",
            "description は10〜1024文字が目安です",
        ),
        Text(
            "Expand or shorten the description to 10-1024 characters.",
            "説明の長さを調整してください",
        ),
        "The length is counted in Unicode characters.",
    ),
}

REQUIRED = Text("required", "必須")
FORBIDDEN = Text("forbidden", "禁止")

UI: Final[dict[str, Text]] = {
    "error": Text("error", "エラー"),
    "warning": Text("warning", "警告"),
    "hint": Text("Hint: {hint}", "修正ヒント: {hint}"),
    "count": Text("Findings: {count}", "{count}件の指摘"),
    "no_findings": Text("No findings", "指摘はありません"),
    "failed": Text("Could not run the checks: {reason}", "検査を実行できません: {reason}"),
    "help": Text(
        "Lint instruction files for AI coding agents",
        "AIエージェント向け指示書を静的検査します",
    ),
    "help_path": Text("file or directory to lint", "検査対象のファイルまたはディレクトリ"),
    "help_format": Text("output format", "出力形式"),
    "help_max_age_days": Text("maximum age of dates in days", "日付の経過日数の上限"),
    "help_config": Text("path of the configuration file", "設定ファイルのパス"),
    "help_lang": Text(
        "language of messages (default: %(default)s)", "表示言語（既定: %(default)s）"
    ),
    "path_missing": Text("path does not exist: {path}", "検査対象が存在しません: {path}"),
    "max_age_days": Text(
        "--max-age-days must be 0 or greater", "--max-age-days は0以上で指定してください"
    ),
    "unknown_key": Text("unknown configuration key", "未知の設定項目があります"),
    "not_string_list": Text(
        "{key} must be an array of strings", "{key} は文字列の配列で指定してください"
    ),
    "bad_severity": Text(
        "severity values must be error or warning",
        "severity は error または warning を指定してください",
    ),
    "unknown_rule": Text("unknown rule ID", "未知のルールIDがあります"),
    "not_object": Text(
        "file must contain a JSON or TOML object: {path}",
        "設定ファイルはオブジェクトで指定してください: {path}",
    ),
}


def render(text: Text, lang: Lang, /, **values: object) -> str:
    """値が Text なら同じ言語で埋め込む。利用者由来の値は翻訳も加工もしない。"""
    return text.get(lang).format(
        **{
            key: value.get(lang) if isinstance(value, Text) else value
            for key, value in values.items()
        }
    )


class LocalizedError(Exception):
    """文言の ID と値を持つ例外。表示する側が言語を選ぶ。"""

    def __init__(self, key: str, /, **values: object) -> None:
        self.key = key
        self.values = values
        super().__init__(self.localized(DEFAULT_LANG))

    def localized(self, lang: Lang) -> str:
        return render(UI[self.key], validate_lang(lang), **self.values)


class LocalizedValueError(LocalizedError, ValueError):
    """値が不正。従来どおり ValueError として捕捉できる。"""


class LocalizedTypeError(LocalizedError, TypeError):
    """型が不正。従来どおり TypeError として捕捉できる。"""
