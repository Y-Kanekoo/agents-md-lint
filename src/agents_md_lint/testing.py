"""テストの実行を指示する文から、コマンドと、対象になるテストの種別を取り出す（C004）。"""

from __future__ import annotations

import re

CODE_SPAN = re.compile(r"`([^`]+)`")
# Do **not** use のような強調の記号。文面を調べる前に取り除く。
EMPHASIS = re.compile(r"\*+|\b_|_\b")
# テストを実行する道具と、その役割。役割が同じ道具は、互いに置き換えられる。
RUNNERS = {
    **dict.fromkeys(("npm", "pnpm", "yarn", "bun"), "script"),
    **dict.fromkeys(("ava", "jest", "mocha", "vitest"), "js"),
    **dict.fromkeys(("nose2", "pytest", "unittest"), "py"),
    **dict.fromkeys(("cypress", "playwright"), "e2e"),
    **dict.fromkeys(("ctest", "nox", "phpunit", "rspec", "tox"), ""),
}
UNKNOWN = "unknown"  # 一覧にない道具の役割。プラグインやラッパーの可能性がある。
# 2語目で動作が決まる道具。
TASK_TOOLS = re.compile(
    r"bazel|cargo|composer|deno|dotnet|go|gradle|(?:\./)?gradlew|hatch|just|make|mix|mvn|rake|swift|"
    r"task|turbo|zig"
)
# tests/conftest.py のようなテストのファイルと区別できる、実行用のスクリプト。中身を確認するため、
# 検査対象の外を指せる絶対パスと .. は含めない。
SCRIPT = re.compile(r"(?!/|.*\.\.)(?:\./[\w./-]*\w|(?:scripts?|bin)/[\w./-]*\w|[\w./-]+\.sh)")
# 道具の前に付くだけで、何を実行するかには関わらない部分。
PREFIX = re.compile(
    r"(?:\$\s+|\w+=\S*\s+|(?:(?:uv|poetry|pdm|pipenv|rye|hatch) run|(?:npm|pnpm|yarn) exec|"
    r"(?:pnpm|yarn) dlx|npx|bunx|bundle exec|python3? -m|python3?|node|bash|sh)\s+"
    r"(?:--?[\w-]+\s+)*)*"
)
# 一部のテストだけを実行するコマンドと、複数のコマンド。全体の実行方法とは比べられない。
PARTIAL = re.compile(
    r"[<>{}|;&]|::|\s(?:-[CFgkmpt]|-run|--(?:bin|cwd|dir|filter|grep|lib|package|prefix|project|"
    r"run|test|testNamePattern|workspace=))\b|\s\S+\.\w+(?:\s|$)"
)
# テストの種別と対象。違うテストのコマンドは、違っていても矛盾しない。
STAGES = {
    word: stage
    for stage, words in {
        "unit": "unit units 単体 ユニット",
        "integration": "integration 結合 統合 インテグレーション",
        "e2e": "e2e end-to-end playwright cypress",
        "smoke": "smoke スモーク",
        "snapshot": "snapshot snapshots スナップショット",
        "type": "type types typecheck typing mypy pyright tsc 型",
        "lint": "lint linter linting eslint ruff biome",
        "coverage": "coverage cov カバレッジ",
        "watch": "watch 監視",
        "performance": "bench benchmark benchmarks performance perf load 性能 負荷",
        "doc": "doc docs doctest doctests documentation ドキュメント",
        "frontend": "frontend front-end client web ui browser フロントエンド 画面",
        "backend": "backend back-end server api バックエンド サーバー",
        "mobile": "mobile ios android モバイル",
        "desktop": "desktop デスクトップ",
        "cli": "cli",
        "sdk": "sdk",
        "python": "python",
        "js": "javascript typescript js ts node.js",
        "rust": "rust",
        "go": "golang",
        "jvm": "java kotlin scala",
        "ruby": "ruby rails",
        "swift": "swift",
        "native": "c++ native",
    }.items()
    for word in words.split()
}
# 「all tests」のように、tests の前にあっても種別を表さない語。
PLAIN_WORDS = re.compile(
    r"a|after|all|always|an|and|any|automated|before|ensure|entire|every|existing|full|local|my|of|"
    r"our|own|project(?:'s)?|repo|repository|run|running|suite|sure|that|the|their|these|this|whole|"
    r"your|自動|全|全体"
)
# 「when …」「CIでは」のような、指示が当てはまる条件。条件が違う指示は矛盾しない。
CONDITION = re.compile(
    r"\b(?:if|when|whenever|while|unless|for|in|under|inside|within|from|on|"
    r"(?:before|after)\s+(?:changing|editing|modifying|touching|updating))\b[^,§]*?"
    r"(?=\s+(?:with|using|via|by|and|or|run|use|to)\b|[,§.]|$)|"
    r"[^\s、。,§]+(?:では|の場合は?|場合は|ときは?|時は?)(?=[、\s§])",
    re.IGNORECASE,
)
# 条件の形でも、テストの実行そのものやリポジトリ全体を指すもの。
PLAIN_CONDITION = re.compile(
    r"(?:for|when|whenever|in|from|(?:before|after)\s+\w+)\s+(?:(?:the|this|all|any|your|running|"
    r"executing|root|of|project|repo|repository|tests?|testing|suite|runs?|directory|source|code|"
    r"files?)\b['’s]*[\s.:]*)+|テスト(?:では|時は?)",
    re.IGNORECASE,
)
OPTIONAL = re.compile(
    r"\b(?:alternatively|optionally|also)\b|または|もしくは|あるいは", re.IGNORECASE
)
# これより長い文は、正規表現の処理時間が急に増えるため調べない。
MAX_SENTENCE = 400
_TESTS = (
    r"\btest(?:s|ing)?\b(?!\s+(?:apps?|cases?|code|data|files?|fixtures?|helpers?|scripts?|servers?)\b)"
    r"(?:\s+suites?)?"
)
# テストの実行方法を述べた文。§ はバッククォートで囲まれた部分。
TASK = re.compile(
    # Run tests with §. / Run the test suite: §
    rf"\b(?:run|runs|running|execute|executing)\b[^§,;:]*?{_TESTS}"
    r"(?:(?!\b(?:before|after|and|then)\b)[^§,;:])*?"
    r"(?:\b(?:with|using|via|by|through)|[:=–—-])\s*(?:running\s+)?§|"
    # Tests must be run with §. / Ensure tests pass by running §.
    rf"{_TESTS}[^§,;:]*\b(?:(?:run|runs|executed)\s+(?:with|using|via|by|through)|by\s+running)\s*§|"
    # Use § to run the tests. / Use § for testing.
    r"§\s*(?:to|for)\s+(?:(?:run|running|execute|executing)\s+)?"
    rf"(?:(?!and\b)[\w-]+\s+){{0,3}}?{_TESTS}|"
    r"\btest\s+(?:command|runner)\b[^§,;]{0,20}§|\btest\s+(?:with|using|via)\s+§|"
    # テストは § を実行 / § でテストを実行
    r"テスト(?:スイート|コマンド)?(?:の実行)?(?:は|には|を|:|：)(?:(?![前後])[^§、。]){0,10}§|"
    r"§\s*(?:で|を使って|を用いて)[^§、。]{0,10}テスト(?:スイート)?を?(?:実行|する|行)",
    re.IGNORECASE,
)
# 一覧にない道具でも、実行するコマンドだと言い切れる文。
RUN_TASK = re.compile(
    rf"\b(?:run|runs|running|execute|executing)\b[^§]*{_TESTS}[^§]*§|"
    r"テスト(?:スイート|コマンド)?は\s*§\s*(?:を|で)実行",
    re.IGNORECASE,
)
# 「, not `npm test`」のように、比較のために挙げられたコマンド。長さを制限する前の行全体に使うため、
# 空白やカンマの並びを、途中から何度も読み直さない書き方にする。
REJECTED = re.compile(
    r"(?<![\s,])[\s,]*+\b(?:not|instead of|rather than|over)\s+(?:\w+\s+)?§|"
    r"§\s*(?:ではなく|の代わりに)",
    re.IGNORECASE,
)


def parse_tool(command: str) -> tuple[str, str]:
    """コマンドが使う道具と、その役割。オプションの違いは無視し、比べられなければ空文字を返す。"""
    command = PREFIX.sub("", command, count=1)
    words = [word for word in command.split() if not word.startswith("-")]
    if not words or PARTIAL.search(command):
        return "", ""
    name = words[0]
    if RUNNERS.get(name) == "script" or TASK_TOOLS.fullmatch(name):
        target = next((word for word in words[1:] if word not in ("run", "run-script")), "")
        target = {"t": "test"}.get(target, target)
        if target not in RUNNERS:
            is_test = re.split(r"[:_-]", target)[0] in ("test", "tests")
            return f"{name} {target}".strip(), RUNNERS.get(name, "") if is_test else ""
        name = target
    if name in RUNNERS:
        return name, RUNNERS[name]
    if SCRIPT.fullmatch(name):
        return name, ""
    return (name, UNKNOWN) if re.fullmatch(r"(?!pytest-)[a-z][\w.-]*", name) else ("", "")


def _is_test(command: str) -> bool:
    tool = parse_tool(command)[0]
    return tool in RUNNERS or re.search(r" (?:tests?|nextest)\b", tool) is not None


def _stages(text: str) -> set[str]:
    words = re.findall(r"end-to-end|(?:front|back)-end|c\+\+|node\.js|[a-z0-9]+", text.lower())
    words += [word for word in STAGES if not word.isascii() and word in text]
    return {STAGES[word] for word in words if word in STAGES}


def _scope(sentence: str, command: str, section: str) -> str:
    """対象になるテストを表すキー。知らない修飾語や条件も含め、違いがあれば別のキーにする。"""
    command = PREFIX.sub("", command, count=1)
    stages = _stages(f"{sentence} {command}") | (_stages(section) - {"lint", "type"})
    stages |= set(CODE_SPAN.findall(section))
    script = re.search(r"\btests?[:_-]([\w:.-]+)", command)
    words = script[1].split(":") if script else []
    for match in re.finditer(
        r"([\w'+.-]+)\s+tests?\b|([一-龥ァ-ヶー]+|[a-z0-9]+)の?テスト", sentence, re.IGNORECASE
    ):
        word = (match[1] or match[2]).lower()
        words += [] if PLAIN_WORDS.fullmatch(word) else [word]
    stages |= {STAGES.get(word, word) for word in words}
    for match in CONDITION.finditer(sentence):
        if not PLAIN_CONDITION.fullmatch(match[0].strip()):
            stages.add(re.sub(r"[\W_]+", "", match[0]).casefold())
    return "+".join(sorted(stages))


def find_commands(line: str, section: str) -> list[tuple[str, str, bool]]:
    """対象のキー、コマンド、テストの実行方法だと文中に明記されているか、の組を返す。"""
    line = re.sub("[§¤]", " ", line)
    masked = REJECTED.sub("¤", EMPHASIS.sub("", CODE_SPAN.sub("§", line)))
    commands = iter(CODE_SPAN.findall(line))
    result = []
    for sentence in re.split(r"(?<=[.;!?])\s+|[。；]", masked):
        marked = [(mark, next(commands).strip()) for mark in re.findall("[§¤]", sentence)]
        if not marked or len(sentence) > MAX_SENTENCE:
            continue
        codes = [code for mark, code in marked if mark == "§"]
        sentence = sentence.replace("¤", "")
        explicit = TASK.search(sentence) is not None
        found = [code for code in codes if _is_test(code)]
        if not found and explicit and len(codes) == 1:
            # 「Use `tmp_path` for testing」の tmp_path は、実行するコマンドではない。
            tool, role = parse_tool(codes[0])
            found = codes if tool and (role != UNKNOWN or RUN_TASK.search(sentence)) else []
        # 道具が2つ以上あれば、選択肢か複数の工程なので比べない。
        if len({parse_tool(code)[0] for code in found}) == 1 and not OPTIONAL.search(sentence):
            result.append((_scope(sentence, found[0], section), found[0], explicit))
    return result


def calls(definition: str, tool: str) -> bool:
    """定義の中で、その道具を呼び出しているか。"""
    if not all(
        word in definition for word in tool.split()
    ):  # 長い定義を正規表現で調べずに済ませる。
        return False
    pattern = re.escape(tool).replace(r"\ ", r"\s+(?:run\s+)?")
    return re.search(rf"(?<![\w-]){pattern}(?![\w-])", definition) is not None
