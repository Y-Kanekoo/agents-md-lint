# agents-md-lint

AIエージェント向け指示書の矛盾・陳腐化・リポジトリ実態とのずれを、ネットワークやLLMなしで検査する小さな試作です。

A small, offline, heuristic linter for AGENTS.md, CLAUDE.md and SKILL.md. It checks conflicting instructions, stale references and repository drift. Python 3.11+; no runtime dependencies.

**[English quick start](#english-quick-start)** ・ **[日本語](#インストール)**

## English quick start

Coding agents follow AGENTS.md, CLAUDE.md and SKILL.md literally. When those files say "use npm" in one place and "use pnpm" in another, or point at a file that was deleted, the agent acts on wrong instructions. agents-md-lint finds such problems without an LLM, an API key or network access while linting.

```sh
uv tool install git+https://github.com/Y-Kanekoo/agents-md-lint
agents-md-lint .                                  # human-readable text
agents-md-lint . --format json                    # array of findings
agents-md-lint . --format sarif > results.sarif   # SARIF 2.1.0
agents-md-lint . --lang ja                        # messages in Japanese
```

> Install from this repository. The `agents-md-lint` package on PyPI and the action of the same name on GitHub Marketplace are unrelated projects by other authors.

Exit codes are **0** (no errors; warnings allowed), **1** (at least one error) and **2** (invalid arguments, configuration or unreadable input). Messages are in English by default; `--lang ja` switches them to Japanese. See [GitHub Action and SARIF](#github-action--sarif) for CI, and the [rule table](#ルール) for rule IDs.

## インストール

Python 3.11以上と uv が必要です。

```sh
uv tool install git+https://github.com/Y-Kanekoo/agents-md-lint
```

PyPI の `agents-md-lint` と GitHub Marketplace の同名 action は、別の作者による無関係のプロジェクトです。このリポジトリから直接インストールしてください。

ソースから実行する場合:

```sh
uv sync --locked
uv run agents-md-lint .
```

## 使い方

```sh
agents-md-lint [PATH] [--format text|json|sarif] [--max-age-days N] [--config .agents-md-lint.toml] [--lang en|ja]
agents-md-lint ./my-repo --format json --max-age-days 180
agents-md-lint ./my-repo/AGENTS.md
```

PATH の既定値はカレントディレクトリです。ディレクトリ内の AGENTS.md、CLAUDE.md、SKILL.md を再帰的に探索します。`.git`、`node_modules`、`.venv`、`venv`、`__pycache__`、`.cache`、ビルド出力・検査キャッシュを除外し、探索中のシンボリックリンクは辿りません。ファイルを直接指定すると、そのファイルだけを検査します。

終了コードは **0: errorなし（warningのみを含む）／1: errorあり／2: 引数・設定・読み取りエラー**。指示書に記載されたコマンドを実行することはありません。

ヘルプ・指摘・エラーの表示は既定で英語です。**日本語で表示するには `--lang ja` を指定してください。** ルールID・severity・JSON のキー・終了コードは、表示言語で変わりません。

JSON は指摘の配列で、各要素に `rule_id`、`severity`、`file`（検査対象からの相対パス）、`line`（1始まり）、`message`、`hint` を持ちます。実行エラー時のJSONは `{"error": "説明"}` です。標準出力が UTF-8 以外の場合（Windows でのファイルへの書き出しなど）は、ASCII 以外の文字を `\uXXXX` で出力します。SARIF は次の節を参照してください。

## GitHub Action / SARIF

このリポジトリは composite action としても使えます。次の例は、指摘をジョブのログに表示し、GitHub Code Scanning にも登録します。

This repository is also a composite action. The workflow below prints findings in the job log and uploads them to GitHub Code Scanning.

```yaml
name: agents-md-lint
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
  security-events: write # SARIF のアップロード / SARIF upload
  actions: read # 非公開リポジトリのみ必要 / private repositories only
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - id: lint
        # リリースタグはまだありません。コミット SHA への固定を推奨します。
        # No release tag exists yet. Pinning to a commit SHA is recommended.
        uses: Y-Kanekoo/agents-md-lint@main
        with:
          sarif-file: agents-md-lint.sarif
      - if: ${{ !cancelled() && steps.lint.outputs.sarif-path != '' }}
        uses: github/codeql-action/upload-sarif@v4
        with:
          sarif_file: ${{ steps.lint.outputs.sarif-path }}
          category: agents-md-lint
```

非公開リポジトリの Code Scanning には GitHub Code Security が必要です。使えない場合は `sarif-file` とアップロードの step を省くと、ログと終了コードだけで運用できます。

Code Scanning on private repositories requires GitHub Code Security. Without it, drop `sarif-file` and the upload step; the log and exit code still work.

| Input | 既定値 / Default | 説明 / Description |
| --- | --- | --- |
| `path` | `.` | 検査対象 / File or directory to lint |
| `format` | `text` | ログの形式 `text`・`json`・`sarif`。`sarif` はファイルだけに出力 / Log format; `sarif` writes only the file |
| `max-age-days` | `365` | 日付の経過日数の上限 / Maximum age of dates |
| `config` | （空 / empty） | 設定ファイル。空なら検査対象の `.agents-md-lint.toml` / Config file |
| `sarif-file` | （空 / empty） | SARIF の出力先。空なら `format: sarif` のときだけ `agents-md-lint.sarif` に出力 / SARIF destination |
| `fail-on-error` | `true` | error の指摘で step を失敗させる。実行エラー（2）は常に失敗 / Fail on error findings; execution errors always fail |
| `lang` | `en` | 表示言語 `en`・`ja`。SARIF の文言にも適用 / Language of messages, including SARIF |

| Output | 説明 / Description |
| --- | --- |
| `exit-code` | 検査の終了コード `0`・`1`・`2` / Linter exit code |
| `sarif-path` | 出力した SARIF のパス。なければ空 / SARIF path, or empty |

CLI の `--format sarif` は SARIF 2.1.0 を標準出力へ書きます。severity の `error`・`warning` はそのまま `level` になります。ファイルのパスは実行したディレクトリからの相対パスなので、**リポジトリのルートで実行**してください（検査対象が実行場所の外にある場合だけ、検査対象からの相対パスになります）。指摘がなければ `results` は空の配列です。実行エラーでは SARIF を出力せず、標準エラーに理由を表示して終了コード2を返します。

`--format sarif` writes SARIF 2.1.0 to stdout and maps `error` and `warning` directly to `level`. Paths are relative to the current directory, so **run it from the repository root**. With no findings, `results` is an empty array. On execution errors nothing is written to stdout and the exit code is 2.

## ルール

| ID | 既定のseverity | 検査 |
| --- | --- | --- |
| C001 | error | 同じ操作への「必ず／always／must」と「禁止／never／do not」の衝突 |
| C002 | error | npm/pnpm/yarn/bun または pip/uv/poetry の指定の衝突 |
| C003 | error | 同じ対象の「日本語で／英語で／in Japanese／in English」の衝突 |
| C004 | error | 同じ種別・対象のテスト全体を実行するコマンドの衝突 |
| S001 | warning | Markdownリンクとバッククォート内のファイル・ディレクトリ参照の欠落 |
| S002 | warning | バッククォート内またはコードフェンス内の npm run、pnpm、yarn、uv run、make、just の実行対象の定義欠落 |
| S003 | warning | YYYY-MM-DD／YYYY/MM/DD が経過日数の上限を超過（既定365日） |
| S004 | warning | 設定した非推奨語への一致（大文字・小文字を区別しない部分一致） |
| D001 | warning | パッケージマネージャと同じ言語系のロックファイルの不一致 |
| D002 | warning | pytest/jest/vitest、Python/JavaScript/TypeScript の設定・依存宣言欠落 |
| D003 | warning | ツリー表記のディレクトリの欠落 |
| K001 | error | SKILL.md の先頭フロントマターに name/description がない、または空 |
| K002 | warning | name と SKILL.md を置くディレクトリ名が異なる |
| K003 | warning | description が10〜1024文字の範囲外 |

同一ファイルと同一ディレクトリの指示書を比較します。祖先・子孫ディレクトリの指示は上書きを想定して、衝突を **warning** にします。兄弟ディレクトリは比較せず、別ファイルの SKILL.md は独立した指示として扱います。設定によるseverity変更を最後に適用します。

参照パスは指示書のディレクトリ、最寄りのプロジェクト設定のディレクトリ、検査対象のルートを基準に確認し、どれかにあれば指摘しません。コマンド・ロックファイルは、検査対象内で最も近い package.json／pyproject.toml／Makefile／justfile のあるディレクトリを使います。単一ファイル指定の場合は親ディレクトリが検査の境界です。

## 設定

検査対象のルート（単一ファイルの場合はその親）にある `.agents-md-lint.toml` を自動読込します。`--config` の相対パスは実行時のカレントディレクトリ基準です。未知のキー・ルールIDや不正な型は実行エラーになります。

```toml
disabled_rules = ["S003"]
deprecated_terms = ["old-example-model", "旧手順"]
exclude = ["vendor/**", "fixtures/**"]

[severity]
S001 = "error"
C004 = "warning"
```

除外はルートからの相対POSIXパスへのglobです。リポジトリ自身の設定では、意図的に問題を含むデモを一括検査から除外しています。デモを直接指定するとデモ側の設定が使われます。

直後の1行について、ルールを抑制できます（複数IDは空白またはカンマ区切り）。

```markdown
<!-- agents-md-lint-disable-next-line S001 -->
参照: `planned.md`
```

## デモ

```sh
./scripts/demo.sh
```

問題のある例の終了コード1を確認してから、問題のない例を、どちらも `--lang ja` で実行します。以下は実際の出力です。

```text
=== 問題を含む例 ===
AGENTS.md:2: 警告 D001 指定 npm とロックファイル pnpm が一致しません
  修正ヒント: 指定とロックファイルを統一してください
AGENTS.md:3: エラー C002 AGENTS.md:2 の「npm」と「pnpm」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
AGENTS.md:5: エラー C001 AGENTS.md:4 の「必須」と「禁止」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
AGENTS.md:7: エラー C003 AGENTS.md:6 の「ja」と「en」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
AGENTS.md:8: エラー C002 AGENTS.md:3 の「pnpm」と「npm」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
AGENTS.md:8: 警告 D001 指定 npm とロックファイル pnpm が一致しません
  修正ヒント: 指定とロックファイルを統一してください
AGENTS.md:9: エラー C002 AGENTS.md:3 の「pnpm」と「npm」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
AGENTS.md:9: エラー C004 AGENTS.md:8 の「npm run test」と「npm run verify」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
AGENTS.md:9: 警告 D001 指定 npm とロックファイル pnpm が一致しません
  修正ヒント: 指定とロックファイルを統一してください
AGENTS.md:9: 警告 S002 npm run verify の定義が見つかりません
  修正ヒント: スクリプト・依存宣言・ターゲットを確認してください
AGENTS.md:10: 警告 S001 参照先 docs/missing.md が存在しません
  修正ヒント: 指示書からの相対パスを修正するか参照先を用意してください
AGENTS.md:11: 警告 S003 日付 2020-01-01 が365日より古いです
  修正ヒント: 内容を再確認して日付を更新してください
AGENTS.md:12: 警告 S004 非推奨語「old-example-model」があります
  修正ヒント: 現在有効な表現に更新してください
AGENTS.md:13: 警告 D002 pytest に対応する設定が見つかりません
  修正ヒント: 設定ファイルまたは依存宣言を確認してください
AGENTS.md:15: 警告 D003 構成表の src が存在しません
  修正ヒント: 構成表を現在のディレクトリに合わせてください
AGENTS.md:16: 警告 D003 構成表の obsolete が存在しません
  修正ヒント: 構成表を現在のディレクトリに合わせてください
child/AGENTS.md:2: 警告 C002 AGENTS.md:2 の「npm」と「yarn」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
child/AGENTS.md:2: 警告 C002 AGENTS.md:3 の「pnpm」と「yarn」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
child/AGENTS.md:2: 警告 C002 AGENTS.md:8 の「npm」と「yarn」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
child/AGENTS.md:2: 警告 C002 AGENTS.md:9 の「npm」と「yarn」が衝突します
  修正ヒント: 適用対象を明示するか指示を統一してください
child/AGENTS.md:2: 警告 D001 指定 yarn とロックファイル pnpm が一致しません
  修正ヒント: 指定とロックファイルを統一してください
skills/broken/SKILL.md:2: 警告 K002 name=mismatch とディレクトリ名が異なります
  修正ヒント: name をディレクトリ名に合わせてください
skills/broken/SKILL.md:3: 警告 K003 description は10〜1024文字が目安です
  修正ヒント: 説明の長さを調整してください
skills/broken/SKILL.md:5: 警告 S001 参照先 helper.py が存在しません
  修正ヒント: 指示書からの相対パスを修正するか参照先を用意してください
24件の指摘
=== 問題のない例 ===
指摘はありません
```

## 開発・検証

```sh
uv sync --locked
./scripts/check.sh
uv run agents-md-lint .
```

check.sh は ruff check、ruff format --check、mypy --strict（src）、pytest を順に実行します。pytest は tmp_path で検査用リポジトリを作成し、ネットワークや外部サービスを使いません。カバレッジ85%未満では失敗します。スクリプトは uv のキャッシュをリポジトリ内の `.cache/uv` に置きます。初回の開発依存インストールにはネットワークが必要です。

## 制限

- 自然言語の意味解析ではなくヒューリスティックです。誤検出・見逃しがあり、指摘は人間が確認してください。日本語・英語の代表的な表現を対象とし、条件分岐、引用、言い換え、複雑な否定は解釈しません。
- 必須／禁止は操作文字列を簡易正規化して比較します。言語指定は回答・コメント・ログ・ドキュメント等の最初に現れる対象を比較し、対象省略時は「出力」として扱います。コードフェンス内は矛盾・言語設定の検査から除外します。
- C004 は「Run tests with `pytest`」のような実行の指示だけを比べます。unit・e2e などの種別、言語や frontend・backend などの対象、「when …」などの条件が違えば比べません。一部のテストだけの実行、選択肢、「Test: `npm test`」のような実行の動詞がない一覧、未知の道具も対象外です。`npm test` の定義が `vitest` を呼ぶ場合は、同じ指示とみなします。定義は、検査対象の中にある通常のファイルだけを、先頭の256KBまで読みます。読めない定義は、ないものとして扱います。
- パッケージマネージャは「use npm」「npm を使用」のような指定だけを比べます。「pnpm or yarn」のような選択肢は指定とみなさないため、選択肢にないマネージャの指定との矛盾も検出しません。
- コマンド検査は package.json のscripts、pyproject.toml の project.scripts・依存宣言・dependency-groups、ローカルスクリプト、Makefile/justfile の単純なターゲットを対象にします。実行可能ファイル名とパッケージ名の違い、グループ参照、グローバルコマンド、組み込みサブコマンドは解決しません。
- 設定ファイルの存在・依存名を手掛かりに検査します。ロックファイルが全くない場合や、未対応の言語・フレームワークは不一致と断定しません。バージョンの整合性は検査しません。
- パスはMarkdownリンクと、拡張子または末尾スラッシュがある単純なバッククォート表記を対象とします。URL・アンカー・絶対パス・ホーム相対パス・テンプレート表記、コードフェンス内、`node_modules/`・`dist/` などの生成物は検査しません。`build/`・`out/`・`target/`・`coverage/` は、先頭にあり、そのディレクトリがない場合だけ生成物とみなします。「src/index.ts」のように別のパッケージを基準に省略した表記は、ファイルが実在しても指摘します。同じファイルの同じ参照切れは、最初の1件だけを指摘します。その行を抑制すると、次の箇所を指摘します。
- 構成表は `├── name/`、`└── name/`、`+-- name/`、`|-- name/` の表記とインデントを対象にします。プロジェクト設定のディレクトリ基準で、記載されたディレクトリの存在だけを確認します。
- YAMLは依存を増やさず、先頭の `---` で囲まれた name/description の単純な文字列・引用文字列・インデント付きブロック文字列を読みます。完全なYAML構文検証、アンカーや複雑な値は未対応です。descriptionの長さはUnicode文字数です。
- 日付の意味や実際の更新日は推定しません。既定の非推奨語リストは空です。提供終了モデル等の名称は利用者が設定してください。
