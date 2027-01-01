# 変更履歴

## 未リリース

- **BREAKING**: 表示の既定を日本語から英語に変更した。CLI・GitHub Action・Python の `lint()` と `to_sarif()` のすべてに適用する。日本語で表示するには、CLI で `--lang ja`、Action で `lang: ja`、関数で `lang="ja"` を指定する。ルールID・severity・JSON のキー・終了コードは変わらない。
- 表示言語を選ぶ `--lang en|ja` と、Action の入力 `lang` を追加。
- SARIF の説明と指摘を表示言語にそろえ、`run.language` と `tool.driver.language` を出力するようにした。
- 標準出力が UTF-8 以外の場合、JSON を ASCII（`\uXXXX`）で出力するようにした。JSON としての値は変わらない。
- cp1252 などの端末で、表示できない文字があると例外で終了コード 1 になる不具合を修正。
- 指摘に含まれるパスの区切りを、Windows でも `/` に統一。
- 同じ行・同じルールの指摘を、文面ではなく値の順に並べるようにした。一方の値がもう一方の前方一致になる場合などに、順序が変わることがある。
- `--format sarif` で SARIF 2.1.0 を出力できるようにした。
- 再利用可能な GitHub Action（`action.yml`）を追加。

## 0.1.0

- 指示の矛盾・陳腐化・リポジトリとの差異を静的検査する試作を追加。
- SKILL のメタデータ検査、TOML 設定、行単位抑制、日英の指示に対応。
- テキスト・JSON 出力とデモ、ローカル品質検査を追加。
