# テスト（agents-md-lint）

development-hub のテスト標準（https://github.com/Y-Kanekoo/development-hub/blob/main/docs/testing-standard.md）に従います。段階は static → unit → api → e2e の順で、前の段階が失敗したら止めます。

## 段階とコマンド

| 段階 | コマンド |
| --- | --- |
| static | `uv run --locked ruff check .` / `uv run --locked ruff format --check .` / `uv run --locked mypy --strict src` / `uv run --locked python scripts/scan_secrets.py .` |
| unit | `uv run --locked pytest --ignore=tests/api`（カバレッジの指定は `pyproject.toml`） |
| api | `uv run --locked pytest tests/api --no-cov`（外部通信は `fake_server` で代替） |
| e2e | 対象なし（下のスキップの記録を参照） |

まとめて実行: `./scripts/check.sh`、またはコミット後に `local-ci run .`（段階の絞り込み: `--stage static,unit`）。`scripts/check.sh`・`.local-ci.yml`・この表のコマンドは同じものにします。

## GitHub Actions

`.github/workflows/ci.yml` は、PR と main への push で動きます。

| ジョブ | 内容 |
| --- | --- |
| `static` | 上の static に加え、このリポジトリの指示書の検査、`actionlint`、PR では `acv check`（比較元は merge-base） |
| `test` | `ubuntu-latest`・`windows-latest` × Python 3.11〜3.14。unit を通常と `PYTHONUNBUFFERED=1` の2回実行し、表示のテストと CLI を `PYTHONIOENCODING=cp1252` でも確かめる |
| `action-smoke` | 両方の OS で `uses: ./` を実行し、終了コードと SARIF を確かめる |
| `ci-pass` | 上の3つがすべて成功したことの確認。**ブランチ保護で必須にするのは、この1つだけ**でよい |

`test` と `action-smoke` は `shell: bash` を指定します。Windows の既定の `pwsh` は、複数行の step で途中のコマンドが失敗しても止まらないためです。

## カバレッジ

- unit 段階の下限: **85%**（`pyproject.toml` の `--cov-fail-under=85`）。2027-01-02 の実測は 100%
- 下限は引き下げない。計測から外したファイルと理由:（なし）

## スキップの記録

スキップは `.local-ci.yml` の `skip: true` と `skip_reason` に加えて、この表にも書きます。テストコードに `skip` を追加しません。Windows の除外は `ci.yml` の `TEST_FILTER`（pytest の `-k`）で指定します。

| 段階 | 理由 | 解除条件 | 記録日 |
| --- | --- | --- | --- |
| e2e | CLI / GitHub Action のためブラウザ UI・Playwright 対象がない | Web UI を追加したときに `@smoke` を導入する | 2027-01-02 |
| unit（`windows-latest`） | `tests/test_sarif_and_action.py` の `run_action()` を使う **43件**。`PATH=/usr/bin:/bin` と POSIX の権限を前提に、action の処理をローカルの bash で実行するため。`test_action_metadata` と `test_action_steps_are_pinned_and_injection_safe` は Windows でも実行し、action の動作は `action-smoke` の `windows-latest` で確かめる | `run_action()` を Windows の Git Bash に対応させる | 2027-01-02 |
| unit（`windows-latest`） | `test_output_failure_is_not_an_error_finding[False]` の **1件**。Windows の `NUL` は端末とみなされて行ごとに書き出されるため、終了時の書き出しの失敗を再現できない。同じ失敗は、両方の OS で動く `test_output_failure_to_a_regular_file` で確かめる | Windows の Python が `NUL` を端末とみなさなくなる | 2027-01-02 |

## 弱体化の確認（レビュー時）

- [ ] `acv check --base "$(git merge-base origin/main HEAD)"` が合格（テスト削除・件数減少・skip追加・閾値引き下げなし）
- [ ] 期待値を緩めていない（完全一致を部分一致や存在確認にしていない）
- [ ] カバレッジの除外・`.local-ci.yml` の skip・段階の削除を追加していない（追加したなら理由をこの文書に記録）
- [ ] 外部通信はモックかローカルのフェイクだけ
