"""ネットワークを使わない、行単位のヒューリスティック検査。"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import tomllib
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from itertools import takewhile
from pathlib import Path

from agents_md_lint import TOOL_NAME
from agents_md_lint.catalog import (
    CATALOG,
    DEFAULT_LANG,
    FORBIDDEN,
    REQUIRED,
    Lang,
    LocalizedTypeError,
    LocalizedValueError,
    Severity,
    Text,
    render,
    validate_lang,
)
from agents_md_lint.testing import (
    CODE_SPAN,
    EMPHASIS,
    RUNNERS,
    SCRIPT,
    UNKNOWN,
    calls,
    find_commands,
    parse_tool,
)

Emit = Callable[[str, Path, int, dict[str, object], Severity | None], None]
# 互換のため残す。説明は既定の言語。
RULES = {
    rule_id: (rule.severity, rule.summary.get(DEFAULT_LANG)) for rule_id, rule in CATALOG.items()
}
DEFAULT_EXCLUDES = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".cache",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
}
MANAGERS = {
    "npm": "js",
    "pnpm": "js",
    "yarn": "js",
    "bun": "js",
    "pip": "py",
    "uv": "py",
    "poetry": "py",
}
LOCKS = {
    "package-lock.json": "npm",
    "pnpm-lock.yaml": "pnpm",
    "yarn.lock": "yarn",
    "bun.lock": "bun",
    "bun.lockb": "bun",
    "uv.lock": "uv",
    "poetry.lock": "poetry",
    "Pipfile.lock": "pip",
}
DISABLE_COMMENT = f"{TOOL_NAME}-disable-next-line"
# 英文中の make sure や just a と区別するため、コマンドの先頭に書かれたものだけを対象にする。
# 続きが / や = の場合は、ターゲット名ではなくパスや変数なので対象にしない。
COMMAND = re.compile(
    r"(?:^|&&|\|\||[;|(])\s*(?:\$\s+)?(?:\w+=\S*\s+)*"
    r"(npm run|pnpm(?: run)?|yarn(?: run)?|uv run|make|just)\s+(\w[\w:.-]*+)(?![/=*@<{$])"
)
# pnpm と yarn の組み込みコマンド。package.json の scripts にないのが正常。
BUILTIN_COMMANDS = re.compile(
    r"add|audit|bin|cache|config|create|dedupe|deploy|dlx|doctor|env|exec|fetch|global|help|import|"
    r"info|init|install|i|link|list|login|ls|node|outdated|pack|patch|prune|publish|rebuild|"
    r"remove|rm|root|run|self-update|set|setup|store|unlink|up|update|upgrade|version|view|why|"
    r"workspaces?"
)
# 否定された語は指定とみなさない。C001 の判定には使わない。
NEGATIVE = re.compile(
    r"禁止|never|do not|must not|\b(?:don|doesn|mustn|shouldn|can)['’]t\b|\bshould not\b|"
    r"\bcannot\b|\bavoid\b|\bno longer\b",
    re.IGNORECASE,
)
# 「Use pnpm, not npm」の not 以降のように、比較のために挙げられた語を取り除く。
# `npm install` のように空白を含むコマンドは、バッククォートの範囲全体を1つと数える。
_CONTRAST_ITEM = r"(?:`[^`]+`|[\w-]+)"
CONTRAST = re.compile(
    r"\b(?:not|instead of|rather than|over)\s+(?:using\s+|use\s+)?"
    rf"{_CONTRAST_ITEM}(?:(?:\s*,\s*(?:or\s+|and\s+)?|\s+or\s+|\s+and\s+){_CONTRAST_ITEM})*|"
    r"(?:`[^`]+`|(?<![\w-])[\w-]+)\s*(?:ではなく|でなく|じゃなく|の代わりに)",
    re.IGNORECASE | re.ASCII,
)
# 「pnpm or yarn」「npm、yarn、または pnpm」のように、選択肢として並べられたマネージャ。
_MANAGER = rf"(?:{'|'.join(MANAGERS)})"
_CHOICE_ITEM = (
    rf"(?:`{_MANAGER}(?:\s[^`]*)?`|(?<![\w-]){_MANAGER}(?![\w-]))(?:\s*\((?!or\b)[^()`]*\))?"
)
MANAGER_NAME = re.compile(rf"(?<![\w-]){_MANAGER}(?![\w-])", re.IGNORECASE | re.ASCII)
# 空白の並びを2か所で分け合うと処理時間が急に増えるため、先に読む側を possessive にする。
CHOICE = re.compile(
    rf"{_CHOICE_ITEM}(?:\s*+\(?(?:,?\s*(?:\bor\b\s*+(?:[\w']+,?\s++){{0,3}}?|\b(?:and/or|and)\b)|"
    rf"[,、・/|&]|、?(?:または|もしくは|あるいは|[かやと]))\s*{_CHOICE_ITEM}(?!\s+(?:is|are)\b))+|"
    rf"{_CHOICE_ITEM}\s*+,?\s*(?:\bor|または|もしくは)\s*$",
    re.IGNORECASE | re.ASCII,
)
FILE_NAME = re.compile(
    r".+\.(?:c|cc|cfg|cjs|conf|cpp|cs|css|csv|cts|go|h|hpp|html|ini|ipynb|java|js|json|jsonc|jsonl|"
    r"jsx|kt|less|lock|lua|md|mdc|mdx|mjs|mts|php|pl|proto|ps1|py|pyi|rb|rs|rst|sass|scala|scss|sh|"
    r"sql|svelte|svg|swift|toml|ts|tsx|txt|vue|xml|yaml|yml|zig)"
)
# ファイル名と同じ形の、製品名・API・型名・拡張子。/ を含まない場合だけ除く。
NOT_FILE = re.compile(
    r"[A-Z]\w*\.js|"
    r"(?:alpine|angular|backbone|chart|d3|discord|ember|express|moment|next|node|nuxt|p5|react|"
    r"solid|three|vue)\.js|"
    r"(?:c|ctx|req|request|res|resp|response)\.json|(?:history|router)\.go|(?:e|event)\.ts|"
    r"\.(?:d|e2e|module|spec|stories|test)\.\w+|.+\.[a-z]"
)
# テストの道具のうち、定義の中で別の道具を呼び出せるもの。
TEST_DEFINITIONS = {
    "just": "justfile",
    "make": "Makefile",
    "nox": "noxfile.py",
    "tox": "tox.ini",
}
# 定義のファイルを読む上限。巨大なファイルで検査が止まるのを防ぐ。
MAX_DEFINITION_BYTES = 256 * 1024
COMMENT_LINE = re.compile(r"^[ \t]*#.*$", re.MULTILINE)
# 取得した直後のリポジトリにないのが正常なディレクトリ。名前だけで生成物だとわかる。
GENERATED_DIRS = (DEFAULT_EXCLUDES - {"build"}) | {".next"}
# ソースの置き場所にも使われる名前。先頭にあり、実在しない場合だけ生成物とみなす。
OUTPUT_DIRS = {"build", "coverage", "out", "target"}
# CommonMark のフェンス。引用と箇条書きの中にも書ける。
FENCE = re.compile(r"\s*(?:>\s*)*(?:(?:[-*+]|\d+[.)])\s+)*(`{3,}+(?!.*`)|~{3,})(.*)")


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    file: str
    line: int
    message: str
    hint: str

    def to_dict(self) -> dict[str, str | int]:
        return asdict(self)


@dataclass
class Config:
    disabled_rules: list[str] = field(default_factory=list)
    severity: dict[str, str] = field(default_factory=dict)
    deprecated_terms: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)

    @classmethod
    def read(cls, path: Path) -> Config:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
        allowed = {"disabled_rules", "severity", "deprecated_terms", "exclude"}
        if set(data) - allowed:
            raise LocalizedValueError("unknown_key")
        for key in ("disabled_rules", "deprecated_terms", "exclude"):
            value = data.get(key, [])
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                raise LocalizedValueError("not_string_list", key=key)
        severity = data.get("severity", {})
        if not isinstance(severity, dict) or any(
            v not in ("error", "warning") for v in severity.values()
        ):
            raise LocalizedValueError("bad_severity")
        if (set(data.get("disabled_rules", [])) | set(severity)) - RULES.keys():
            raise LocalizedValueError("unknown_rule")
        return cls(**data)


@dataclass(frozen=True)
class Instruction:
    path: Path
    line: int
    kind: str
    subject: str
    value: str
    # テストの実行方法だと文中に書かれているか。コマンドの形だけから判断した場合は False。
    explicit: bool = True


def read_mapping(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    if path.suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    if not isinstance(data, dict):
        raise LocalizedTypeError("not_object", path=path)
    return data


def discover(root: Path, config: Config) -> list[Path]:
    def excluded(path: Path) -> bool:
        relative = path.relative_to(root).as_posix()
        return any(
            fnmatch.fnmatch(relative, p) or fnmatch.fnmatch(relative + "/", p)
            for p in config.exclude
        )

    if root.is_file():
        return [root]
    files: list[Path] = []
    for directory, dirs, names in os.walk(root, followlinks=False):
        base = Path(directory)
        dirs[:] = sorted(d for d in dirs if d not in DEFAULT_EXCLUDES and not excluded(base / d))
        files.extend(
            base / n
            for n in sorted(names)
            if n in {"AGENTS.md", "CLAUDE.md", "SKILL.md"}
            and not excluded(base / n)
            and not (base / n).is_symlink()
        )
    return sorted(files)


def context_dir(path: Path, root: Path) -> Path:
    for directory in (path.parent, *path.parent.parents):
        if any(
            (directory / n).exists()
            for n in ("package.json", "pyproject.toml", "Makefile", "justfile")
        ):
            return directory
        if directory == root:
            break
    return root


def command_exists(base: Path, manager: str, target: str) -> bool:
    if manager.startswith(("npm", "pnpm", "yarn")):
        package = read_mapping(base / "package.json")
        scripts = package.get("scripts", {})
        if isinstance(scripts, dict) and target in scripts:
            return True
        # pnpm と yarn は、run を省くと依存パッケージのコマンドも実行できる。
        declared = (package.get(key) for key in ("dependencies", "devDependencies"))
        return manager in ("pnpm", "yarn") and any(
            isinstance(names, dict) and target in names for names in declared
        )
    if manager == "uv run":
        if target in ("python", "python3"):
            return True
        data = read_mapping(base / "pyproject.toml")
        project = data.get("project", {})
        scripts = project.get("scripts", {}) if isinstance(project, dict) else {}
        if isinstance(scripts, dict) and target in scripts:
            return True
        # 外部ツールは依存宣言のパッケージ名との一致まで確認する。
        dependencies = project.get("dependencies", []) if isinstance(project, dict) else []
        groups = data.get("dependency-groups", {})
        if isinstance(groups, dict):
            dependencies = list(dependencies) + [
                v for group in groups.values() if isinstance(group, list) for v in group
            ]
        return (
            any(
                isinstance(dep, str) and re.split(r"[<>=!~\[ ;]", dep)[0] == target
                for dep in dependencies
            )
            or (base / target).is_file()
        )
    filename = "Makefile" if manager == "make" else "justfile"
    path = base / filename
    try:
        if not path.is_file():
            return False
        definition = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return True  # 読めないだけでは、定義がないとは言い切れない。
    return bool(
        re.search(
            rf"^(?:{re.escape(target)}(?:\s[^\n:]*)?\s*:(?!=)|alias\s+{re.escape(target)}\s*:=)",
            definition,
            re.MULTILINE,
        )
    )


def _is_negative(line: str) -> bool:
    return bool(NEGATIVE.search(EMPHASIS.sub("", line)))


def _alternatives(line: str) -> set[str]:
    """同じ系統のほかのマネージャと並べて書かれたマネージャ。どれを使ってもよい。"""
    result: set[str] = set()
    for choice in CHOICE.finditer(line):
        names = {name.lower() for name in MANAGER_NAME.findall(choice[0])}
        open_ended = len(names) == 1 and re.search(
            r"(?:or|または|もしくは)\s*$", choice[0], re.IGNORECASE
        )
        result |= {
            name
            for name in names
            if open_ended or sum(MANAGERS[other] == MANAGERS[name] for other in names) > 1
        }
    return result


def _specified_managers(line: str) -> list[str]:
    """使うように指定されたパッケージマネージャ。単なる言及は含めない。"""
    line = CONTRAST.sub("", EMPHASIS.sub("", line))
    alternatives = _alternatives(line)
    return [
        manager
        for manager in MANAGERS
        if manager not in alternatives
        and re.search(
            rf"(?i:\b(?:use|with|via|prefer))\s+`?{manager}`?(?=\s*(?:$|[.,;:()。、]|(?i:for|to|in|as|"
            rf"only|when|workspaces?|and|or)\b))|(?<![\w-]){manager}`?\s*(?:を|で|に)|"
            rf"`{manager}\s+(?:run|test|install|i|ci|add|remove|sync|exec)\b"
            # 個人の環境に入れるだけの「npm install -g …」は、リポジトリの指定ではない。
            r"(?![^`]*\s(?:-g|--global)\b)",
            line,
        )
    ]


def extract(path: Path, number: int, line: str, section: str = "") -> list[Instruction]:
    result = []

    def add(kind: str, subject: str, value: str) -> None:
        result.append(Instruction(path, number, kind, subject, value))

    # コマンド例の言及と、明示的な指示を区別する。
    directive = bool(
        re.search(r"必ず|使用|使[うえ]|指定|実行|統一|always|must|use\b|run\b", line, re.IGNORECASE)
    )
    negative = _is_negative(line)
    if directive and not negative:
        managers = _specified_managers(line)
        for manager in managers:
            # 同じ系統を1行に複数挙げた「npm または yarn」は、選択肢であり指定ではない。
            if sum(MANAGERS[other] == MANAGERS[manager] for other in managers) == 1:
                add("manager", MANAGERS[manager], manager)
    language = re.search(r"日本語で|英語で|\bin (Japanese|English)\b", line, re.IGNORECASE)
    if language and not negative:
        subject_match = re.search(
            r"回答|コメント|ログ|ドキュメント|response|comments?|logs?|documentation",
            line,
            re.IGNORECASE,
        )
        subject = subject_match[0].lower() if subject_match else "出力"
        subject = {
            "response": "回答",
            "comment": "コメント",
            "comments": "コメント",
            "logs": "ログ",
            "log": "ログ",
            "documentation": "ドキュメント",
        }.get(subject, subject)
        add(
            "language",
            subject,
            "ja" if re.search(r"日本語|Japanese", language[0], re.IGNORECASE) else "en",
        )
    if re.search(r"テスト|\btest", line, re.IGNORECASE) and directive and not negative:
        for scope, command, explicit in find_commands(line, section):
            result.append(Instruction(path, number, "test", scope, command, explicit))
    required = re.search(r"(?:必ず\s*|(?:always|must)\s+)(.+?)[。.!]?$", line, re.IGNORECASE)
    forbidden = re.search(r"(?:never|do not|must not)\s+(.+?)[。.!]?$", line, re.IGNORECASE)
    # 前後の空白は下で取り除く。ここで読み飛ばすと、空白の長い行で処理時間が急に増える。
    japanese = re.search(r"^(?:\s*+[-*])?(.+?)(?:は禁止|を禁止|禁止)[。.]?$", line)
    match = forbidden or japanese or required
    if match:
        subject = re.sub(r"[\s`。.!]+", "", match[1]).lower()
        subject = re.sub(r"(?:する|を実行)$", "", subject)
        add("polarity", subject, "forbidden" if forbidden or japanese else "required")
    return result


def lint(
    root: Path,
    config: Config | None = None,
    max_age_days: int = 365,
    today: date | None = None,
    *,
    lang: Lang = DEFAULT_LANG,
) -> list[Finding]:
    lang = validate_lang(lang)
    config = config or Config()
    root = root.resolve()
    base_root = root.parent if root.is_file() else root
    today = today or datetime.now(tz=UTC).astimezone().date()
    findings: list[tuple[tuple[str, ...], Finding]] = []
    instructions: list[Instruction] = []
    contents: dict[Path, list[str]] = {}
    reported: set[tuple[Path, object]] = set()

    def emit(
        rule: str,
        path: Path,
        number: int,
        values: dict[str, object],
        severity: Severity | None = None,
    ) -> None:
        lines = contents[path]
        if rule in config.disabled_rules:
            return
        if number > 1:
            suppression = re.search(
                rf"<!--\s*{DISABLE_COMMENT}\s+([A-Z0-9 ,]+)\s*-->", lines[number - 2]
            )
            if suppression and rule in re.split(r"[ ,]+", suppression[1].strip()):
                return
        if rule == "S001":
            # 同じファイルの同じ参照は、最初の1件だけを指摘する。抑制した行は数えない。
            occurrence = (path, values["reference"])
            if occurrence in reported:
                return
            reported.add(occurrence)
        text = CATALOG[rule]
        finding = Finding(
            rule,
            config.severity.get(rule, severity or text.severity),
            path.relative_to(base_root).as_posix(),
            number,
            render(text.message, lang, **values),
            text.hint.get(lang),
        )
        # 文言で並べると、表示言語や文面の修正で順序が変わる。翻訳しない値だけをキーにする。
        key = tuple(str(value) for value in values.values() if not isinstance(value, Text))
        findings.append((key, finding))

    for path in discover(root, config):
        lines = path.read_text(encoding="utf-8").splitlines()
        contents[path] = lines
        base = context_dir(path, base_root)
        roots = list(dict.fromkeys((path.parent, base, base_root)))
        _check_skill_frontmatter(path, lines, emit)
        headings: list[str] = []
        marker = ""  # 開いているフェンスの記号。閉じるには同じ記号が同じ数以上必要。
        tree_stack: list[tuple[int, str]] = []
        for number, line in enumerate(lines, 1):
            fence = FENCE.fullmatch(line)
            if fence and (not marker or (fence[1].startswith(marker) and not fence[2].strip())):
                marker = "" if marker else fence[1]
                tree_stack = []
                continue
            fenced = bool(marker)
            if DISABLE_COMMENT in line:
                continue
            heading = re.match(r"(#{1,6})\s+(.*)", line)
            if heading and not fenced:
                headings = [*headings[: len(heading[1]) - 1], heading[2]]
            if not fenced:
                instructions.extend(extract(path, number, line, " ".join(headings)))
            _check_deprecated_terms(path, number, line, config.deprecated_terms, emit)
            _check_stale_dates(path, number, line, today, max_age_days, emit)
            _check_commands(path, number, line, fenced, base, emit)
            tree = re.match(r"^([ │]*)(?:├──|└──|\+--|\|--)\s+([\w.-]+)/", line)
            if tree:
                depth = len(tree[1])
                while tree_stack and tree_stack[-1][0] >= depth:
                    tree_stack.pop()
                relative = Path(*(name for _, name in tree_stack), tree[2])
                tree_stack.append((depth, tree[2]))
                _check_tree_directory(path, number, base, relative, emit)
            if not fenced:
                _check_references(path, number, line, roots, emit)
                _check_frameworks(path, number, line, base, emit)
    _check_cross_file(instructions, base_root, emit)
    findings.sort(key=lambda item: (item[1].file, item[1].line, item[1].rule_id, item[0]))
    return [finding for _, finding in findings]


def _check_deprecated_terms(
    path: Path,
    number: int,
    line: str,
    deprecated_terms: list[str],
    emit: Emit,
) -> None:
    """非推奨語（S004）を検査する。"""
    for token in deprecated_terms:
        if token.casefold() in line.casefold():
            emit("S004", path, number, {"term": token}, None)


def _check_stale_dates(
    path: Path,
    number: int,
    line: str,
    today: date,
    max_age_days: int,
    emit: Emit,
) -> None:
    """日付の鮮度（S003）を検査する。"""
    for match in re.finditer(r"\b(\d{4})[-/](\d{2})[-/](\d{2})\b", line):
        try:
            recorded = date(*map(int, match.groups()))
        except ValueError:
            continue
        if (today - recorded).days > max_age_days:
            emit("S003", path, number, {"date": match[0], "days": max_age_days}, None)


def _check_commands(
    path: Path,
    number: int,
    line: str,
    fenced: bool,
    base: Path,
    emit: Emit,
) -> None:
    """コマンドの定義（S002）を検査する。"""
    if fenced and line.lstrip().startswith("#"):  # シェルなどのコメント。実行されない。
        return
    for code in [line] if fenced else CODE_SPAN.findall(line):
        if re.search(r"\bcd\s", code):  # 別のディレクトリの定義は確認できない。
            continue
        for match in COMMAND.finditer(code.strip()):
            if match[1] in ("pnpm", "yarn") and BUILTIN_COMMANDS.fullmatch(match[2]):
                continue
            if not command_exists(base, match[1], match[2]):
                emit("S002", path, number, {"command": f"{match[1]} {match[2]}"}, None)


def _looks_like_path(text: str) -> bool:
    """console.log・github.com・v2.1 などの、ファイル名ではない点つきの表記を除く。"""
    if "/" not in text and NOT_FILE.fullmatch(text):
        return False
    return text.endswith("/") or FILE_NAME.fullmatch(text) is not None


def _is_generated(reference: str, roots: list[Path]) -> bool:
    """ビルドや依存の取得で作られる場所か。"""
    parts = Path(reference).parts
    return not GENERATED_DIRS.isdisjoint(parts) or (
        bool(parts)
        and parts[0] in OUTPUT_DIRS
        and not any((root / parts[0]).is_dir() for root in roots)
    )


def _check_references(
    path: Path,
    number: int,
    line: str,
    roots: list[Path],
    emit: Emit,
) -> None:
    """参照パスの存在（S001）を検査する。roots のどれかにあればよい。"""
    paths = re.findall(r"\[[^\]]*\]\(([^)#]+)(?:#[^)]*)?\)", line)
    paths += [
        s
        for s in re.findall(r"`([^`]+)`", line)
        if re.fullmatch(r"(?:\.{0,2}/)?[\w.@/-]+(?:\.[\w-]+|/)", s) and _looks_like_path(s)
    ]
    for reference in dict.fromkeys(paths):
        if (
            "://" in reference
            or reference.startswith(("#", "/", "~"))
            or any(c in reference for c in "*{}<>")
        ):
            continue
        if not any((root / reference).exists() for root in roots) and not _is_generated(
            reference, roots
        ):
            emit("S001", path, number, {"reference": reference}, None)


def _check_tree_directory(
    path: Path,
    number: int,
    base: Path,
    relative: Path,
    emit: Emit,
) -> None:
    """構成表のディレクトリの存在（D003）を検査する。"""
    if not (base / relative).is_dir():
        emit("D003", path, number, {"directory": relative.as_posix()}, None)


def _check_frameworks(
    path: Path,
    number: int,
    line: str,
    base: Path,
    emit: Emit,
) -> None:
    """フレームワーク・言語の設定（D002）を検査する。"""
    for framework, markers in {
        "pytest": ("pyproject.toml", "pytest.ini", "setup.cfg"),
        "jest": ("package.json", "jest.config.js", "jest.config.ts"),
        "vitest": ("package.json", "vitest.config.ts", "vite.config.ts"),
        "TypeScript": ("tsconfig.json",),
        "Python": ("pyproject.toml", "setup.py", "requirements.txt"),
        "JavaScript": ("package.json",),
    }.items():
        if (
            re.search(rf"(?<![A-Za-z0-9_-]){framework}(?![A-Za-z0-9_-])", line, re.IGNORECASE)
            and re.search(r"使用|使う|use\b|must", line, re.IGNORECASE)
            and not _is_negative(line)
        ):
            present = any(
                (base / marker).exists()
                and (
                    marker not in {"package.json", "pyproject.toml", "setup.cfg"}
                    or framework.lower() in (base / marker).read_text(encoding="utf-8").lower()
                )
                for marker in markers
            )
            if not present:
                emit("D002", path, number, {"framework": framework}, None)


def _display(instruction: Instruction) -> str | Text:
    """必須・禁止だけを翻訳する。ほかの種類の値は利用者の記述なので、そのまま返す。"""
    if instruction.kind != "polarity":
        return instruction.value
    return REQUIRED if instruction.value == "required" else FORBIDDEN


def _test_definition(base: Path, base_root: Path, tool: str) -> str:
    """別の道具を呼び出す入口（npm test や make test など）の定義。確認できなければ空文字を返す。"""
    name, _, target = tool.partition(" ")
    is_package = RUNNERS.get(name) == "script"
    if is_package:
        path = base / "package.json"
    elif name in TEST_DEFINITIONS or SCRIPT.fullmatch(name):
        path = base / TEST_DEFINITIONS.get(name, name)
    else:  # pytest や cargo のような道具の名前は、ファイルの場所を表さない。
        return ""
    try:
        # 他人の pull request に含まれるリンクで、検査対象の外を読まない。親ディレクトリも確認する。
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(base_root):
            return ""
        with path.open("rb") as stream:
            text = stream.read(MAX_DEFINITION_BYTES).decode("utf-8", errors="replace")
        if not is_package:
            return COMMENT_LINE.sub("", text)
        package = json.loads(text)
        scripts = package.get("scripts") if isinstance(package, dict) else None
        return str(scripts.get(target, "")) if isinstance(scripts, dict) else ""
    except (OSError, ValueError, TypeError, RecursionError):
        return ""


def _is_same_test(
    previous: Instruction,
    current: Instruction,
    base_root: Path,
    definitions: dict[tuple[Path, str], str],
) -> bool:
    """2つのテストコマンドが両立するか。矛盾だと言い切れない場合も True を返す。"""
    (first, first_role), (second, second_role) = map(parse_tool, (previous.value, current.value))
    if first == second:
        return True
    if (first_role == UNKNOWN) != (second_role == UNKNOWN):
        return True
    replaceable = first_role != "" and first_role == second_role
    if not (previous.explicit and current.explicit) and not replaceable:
        return True
    # npm test が内部で vitest を実行するなら、どちらの書き方でも同じ。
    for path, tool, other in ((previous.path, first, second), (current.path, second, first)):
        key = (context_dir(path, base_root), tool)
        if key not in definitions:
            definitions[key] = _test_definition(key[0], base_root, tool)
        if calls(definitions[key], other):
            return True
    return False


def _check_cross_file(
    instructions: list[Instruction],
    base_root: Path,
    emit: Emit,
) -> None:
    """ファイル横断の検査（D001、指示の衝突 C001〜C004）を行う。"""
    definitions: dict[tuple[Path, str], str] = {}  # 組み合わせのたびに読み直さない。
    for index, current in enumerate(instructions):
        if current.kind == "manager":
            base = context_dir(current.path, base_root)
            actual = {
                manager
                for lock, manager in LOCKS.items()
                if (base / lock).exists() and MANAGERS[manager] == current.subject
            }
            if actual and actual != {current.value}:
                emit(
                    "D001",
                    current.path,
                    current.line,
                    {"current": current.value, "actual": ", ".join(sorted(actual))},
                    None,
                )
        for previous in instructions[:index]:
            if (current.kind, current.subject) != (
                previous.kind,
                previous.subject,
            ) or current.value == previous.value:
                continue
            if current.kind == "test" and _is_same_test(previous, current, base_root, definitions):
                continue
            # 別々の SKILL は独立した作業指示として扱う。
            if current.path != previous.path and "SKILL.md" in {
                current.path.name,
                previous.path.name,
            }:
                continue
            parent_child = current.path.parent != previous.path.parent and (
                current.path.parent in previous.path.parents
                or previous.path.parent in current.path.parents
            )
            if current.path.parent != previous.path.parent and not parent_child:
                continue
            rule = {"polarity": "C001", "manager": "C002", "language": "C003", "test": "C004"}[
                current.kind
            ]
            emit(
                rule,
                current.path,
                current.line,
                {
                    "location": f"{previous.path.relative_to(base_root).as_posix()}:{previous.line}",
                    "previous": _display(previous),
                    "current": _display(current),
                },
                "warning" if parent_child else None,
            )


def _check_skill_frontmatter(
    path: Path,
    lines: list[str],
    emit: Emit,
) -> None:
    """SKILL.md のフロントマター（K001〜K003）を検査する。"""
    if path.name == "SKILL.md":
        metadata: dict[str, str] = {}
        end = (
            next((i for i in range(1, len(lines)) if lines[i] == "---"), None)
            if lines and lines[0] == "---"
            else None
        )
        if end is not None:
            for index, line in enumerate(lines[1:end], 2):
                match = re.match(r"^(name|description):\s*(.*?)\s*$", line)
                if match:
                    value = match[2].strip("\"'")
                    # 値が空でも、次の行から字下げして書く形は YAML として正しい。
                    if value in ("", "|", ">", "|-", ">-", "|+", ">+"):
                        # 後ろにある別のキーの字下げ行を、長さに含めない。
                        following = takewhile(
                            lambda text: not text.strip() or text[0] in " \t", lines[index:end]
                        )
                        value = " ".join(text.strip() for text in following if text.strip())
                    metadata[match[1]] = value
                    if match[1] == "name" and value != path.parent.name:
                        emit("K002", path, index, {"name": value}, None)
                    if match[1] == "description" and not 10 <= len(value) <= 1024:
                        emit("K003", path, index, {}, None)
        for key in ("name", "description"):
            if not metadata.get(key):
                emit("K001", path, 1, {"key": key}, None)
