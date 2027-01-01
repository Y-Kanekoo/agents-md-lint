# Monetization & Launch Kit / 収益化・公開キット

OSS の中核（OSS Core）を無料で配り、追加ルールとチーム向け CI 機能を有料で販売するための計画です。作業の一覧は [HUMAN_TODO.md](../HUMAN_TODO.md) にあります。

This is the plan for a free OSS core with paid rule packs and team CI features. Launch copy is in English.

- **状態**: 計画。有料版は未実装・未販売です。価格は検証前の仮説です。
- **外部サービスの情報**: 2027-01-01 に確認しました。手数料や規約は、契約の直前に[出典](#出典--sources)で再確認してください。
- **数値の扱い**: 利用者数・売上・効果の数値は、実測値がないため記載していません。文面にも書き足さないでください。検査の精度は [G6](#g6-の実測値) の値だけを使います。

## 1. 公開前に解決すること / Launch gates

| # | 条件 | 理由 | 担当 | 状態 |
| --- | --- | --- | --- | --- |
| G1 | 配布名と action 名を決める | `agents-md-lint` は、PyPI でも GitHub Marketplace でも別作者が使用済み。用途も近く、混同される | 人間 | 名前の選択待ち。改名は PR-3B |
| G2 | 指摘メッセージを英語でも出力する | 英語圏の利用者に内容が伝わるようにする | 開発 | **合格**（既定は英語、`--lang ja` で日本語） |
| G6 | 実在する英語の OSS で、誤検出によって CI を失敗させない | 初めて使ったときに誤った error が出ると、導入されない | 開発 | **合格**（`ef664a92` で計測。下の表） |
| G3 | 実際の GitHub ランナーで action を確認する | ローカルの bash だけでは、GitHub 上の動作を保証できない | 開発・人間 | Ubuntu と Windows での実行は `ci.yml` の `action-smoke` で自動化。**Code Scanning の画面は未確認** |
| G4 | PyPI とタグを公開する | 固定できるバージョンがないと、CI に安心して導入できない | 人間 | 未着手 |
| G5 | 有料版の成果物を完成させる | 存在しない機能を販売しない | 開発 | 未着手。無料版の公開後 |

無料版の告知には G1〜G4 と G6、有料版の販売開始には G1〜G6 のすべてが必要です。

### G6 の実測値

2027-01-02 に、コミット `ef664a92` の検査で計測しました。対象は公開リポジトリ71件で、**指示書があるのは63件**です。規模は指示書の数で分け、1〜5個を「通常」、6個以上を「大規模」としています。

| 組 | 対象 / 指示書あり | 終了コード 1 | 通常の警告: 中央値 / 最大 | 大規模の警告: 中央値 / 最大 |
| --- | --- | --- | --- | --- |
| 最初の41件 | 41 / 33 | 30 → **1** | 12件: 5.5 / 16（S001 だけの中央値 2.5） | 21件: 16 / 253 |
| 追加の30件 | 30 / 30 | 22 → **0** | 16件: 1.0 / 37（同 0.5） | 14件: 47.5 / 202 |
| うち、ルールの固定時に除けておいた10件 | 10 / 10 | 6 → **0** | 4件: 0 / 1（同 0） | 6件: 77 / 202 |
| **合計** | **71 / 63** | **52 → 1** | 28件: 2.5 / 37（同 1.5） | 35件: 31 / 253 |

- **終了コード 1**: 左は英語対応の版（`99ff51d`）、右は `ef664a92`。残る1件は正しい K001 で、テスト用の `SKILL.md` に `name` がない。**誤検出による終了コード 1 は0件**。
- **警告**は全ルールの合計で、終了コードには影響しない。大規模なリポジトリでは、省略したパスへの S001 が多く残る。

参照先を1つずつ消したと仮定し、S001 が同じファイルに出るかを調べた結果:

| 組 | 実在する参照 | 検出 |
| --- | --- | --- |
| 最初の41件 | 2,947 | 2,900（98.4%） |
| 追加の30件 | 2,263 | 2,232（98.6%） |
| **合計** | **5,210** | **5,132（98.5%）** |

- これは**模擬試験**で、実際に起きた参照切れの検出率ではない。合格の基準は95%以上。
- 同じファイルの同じ参照は最初の1件だけを指摘するため、参照と同じ行に指摘が出るのは 3,746件。
- 見逃した78件のうち64件は、ルートにある同名のファイルを参照先とみなしたもの。
- 計測には `scripts/scan_corpus.py` と `scripts/measure_recall.py` を使う。手順は [RELEASE.md](quality/RELEASE.md) を参照。検査を変えたら、公開前に測り直す。

## 2. 製品構成 / Packaging

| | OSS Core | Pro Rule Pack | Team CI Bundle |
| --- | --- | --- | --- |
| 対象 | すべての開発者 | 個人・フリーランス | 複数のリポジトリを持つチーム |
| 価格（仮説） | 無料（MIT） | **$29 買い切り**。12か月分のルールと、ツールの設定を読む処理の更新を含む | $9/月（BYOK） |
| 内容 | 現在の全14ルール、text/JSON/SARIF、GitHub Action | 追加ルールと、スタック別の設定テンプレート | Pro の内容に加え、複数リポジトリの共通設定と、LLM による意味的な矛盾の検査 |
| LLM | 使わない | 使わない | 利用者自身の API キーを使う |
| 状態 | 実装済み | **未実装**。G5 を満たすまで販売しない | **延期**。Pro の需要を確かめてから判断 |

### 守る境界

1. **無料の機能を有料へ移さない。** 既存のルール・出力形式・action は OSS に残します。
2. **OSS Core は実行時依存ゼロ・通信なしを保つ。** ライセンス確認や LLM の呼び出しを Core に入れません。
3. **誤検出の修正は OSS で行う。** 有料にするのは新しい検査と運用機能だけです。
4. **買い切りで無期限の保守を約束しない。** 購入した版は期限なく使え、更新の提供は購入から12か月です。その後の更新は任意の再購入とし、自動更新の課金はしません。

### 技術構成（案）

```text
agents-md-lint（公開・MIT）
  ├─ ルールの拡張点: importlib.metadata の entry point「agents_md_lint.rules」※未実装
  └─ CLI / SARIF / action.yml
        ▲ 拡張点に登録
agents-md-lint-pro（非公開リポジトリ・商用ライセンス）※未実装
  ├─ 追加ルール、設定テンプレート        … Pro Rule Pack
  └─ 共通設定の配布、BYOK の意味検査     … Team CI Bundle
```

- **拡張点**: 標準ライブラリだけで実装でき、Core の依存ゼロを保てます。
- **配布**: Polar のファイル配布で wheel を渡します。Polar の GitHub リポジトリ招待は、個人アカウントのリポジトリに対応していないため、現状では使えません。
- **ライセンス確認**: 有料パッケージの `activate` コマンドでだけ行います。検査のたびに通信せず、Polar の障害で利用者の CI を止めません。キーの共有は完全には防げませんが、強い複製防止は設けません。
- **BYOK（Bring Your Own Key）**: API キーは利用者の環境変数か GitHub Secrets に置き、利用者の環境から LLM 事業者へ直接送信します。キーも指示書の本文も、こちらでは受け取りません。指示書が LLM 事業者へ送られることは、購入前に明示します。

### 追加ルールの候補

需要を確かめてから選びます。いずれも未実装です。

- 複数の指示書にまたがる重複・肥大化の検出
- CI の設定と、指示書に書かれた検証コマンドの不一致
- 指示書に書かれたツールのバージョンと、設定ファイルの不一致
- 組織で必須とする指示（セキュリティ規約など）の欠落

## 3. 決済 / Checkout

### 事業者の選択

販売者として税の徴収・納付を代行する Merchant of Record（MoR）を使います。

| | Polar.sh | Lemon Squeezy | Stripe Managed Payments |
| --- | --- | --- | --- |
| 判断 | **採用** | **不採用** | 代替 |
| 新規登録 | 可能 | **2026-11-16 に受付終了。2027-03-31 に決済停止** | 審査あり |
| 日本の販売者 | 対応 | — | 対応国に記載あり |
| 手数料 | Starter: 5% + $0.50。米国外のカードは +1.5% | — | 日本向けの料金: 3.5% + 通常のカード決済手数料 3.6% |
| ライセンスキー・ファイル配布 | あり | — | 別のツールが必要になる見込み |

当初の候補だった Lemon Squeezy は新規に使えません。Polar の審査に通らない場合は、Stripe Managed Payments を検討します。

### 1件あたりの受取額（計算例）

Polar の Starter プランで、税を含まない価格に手数料率を掛けた概算です。売上の予測ではありません。

| 商品 | 米国発行のカード | 米国外のカード |
| --- | --- | --- |
| $29 買い切り | $29 − $1.95 = **$27.05** | $29 − $2.39 = **$26.61** |
| $9 月額 | $9 − $0.95 = **$8.05** | $9 − $1.09 = **$7.91** |

- 実際の手数料は**税込みの支払額**に掛かるため、受取額は上の表より少なくなります。
- 支払い（payout）ごとに 0.25% + $0.25 と、国により 0〜1.25% の国際送金手数料が掛かります。前の30日間にほかの支払いがなければ、さらに $2 掛かります。
- 返金しても元の手数料は戻りません。異議申し立て（dispute）は1件 $15 です。
- 固定の $0.50 があるため、$9 の月額は手数料の割合が約11〜12%になります。年額プランを用意すると下がります。

### 購入の流れ

1. README または製品ページから Polar の決済画面へ進む。
2. 購入後、Polar がライセンスキーと wheel のダウンロードを提供する。
3. 利用者が wheel をインストールし、`activate` でキーを登録する。
4. `activate` は `POST /v1/customer-portal/license-keys/validate` に、`key`・`organization_id`・`benefit_id` を送る。このエンドポイントは認証なしで呼べるため、配布物に秘密情報を含めない。
5. 解約・請求書・再ダウンロードは、Polar の購入者用ページで行う。

開発と試験には Polar のサンドボックスを使います。

## 4. 公開手順 / Release plan

1. **名前**: G1 を決め、`pyproject.toml`・`action.yml`・README をそろえる。
2. **PyPI**: Trusted Publisher を登録し、改名の PR（PR-3B）で `.github/workflows/publish.yml` を追加する。API トークンは作らない。満たす条件は次のとおり。
   - `v1.0.0` の形のタグだけで動く。動かすタグ `v1` では公開しない。
   - タグが main にあるコミットを指し、`pyproject.toml` の `version` と一致する。
   - `id-token: write` は公開のジョブだけに与え、`pypi` 環境の Required reviewers で人間の承認を必須にする。
   - sdist と wheel の中身、実行時の依存がないこと、インストール後の動作を、公開の前に確かめる。
   - action はコミット SHA に、ビルドの道具はバージョンに固定する。
3. **Marketplace**: リリースの作成画面で「Publish this Action to the GitHub Marketplace」を選ぶ。公開リポジトリであること、直下に `action.yml` があること、名前が一意であること、2要素認証が条件。GitHub の事前審査はない。
4. **告知**: Show HN と Product Hunt は別の日にし、それぞれの質問に回答できる時間を確保する。
5. **有料版**: 無料版への反応から追加ルールを選び、G5 を満たしてから Polar の商品を公開する。無料版の公開日には、決済ページも価格も載せない。

問題があれば、PyPI は該当バージョンを yank し、修正版を出します。action は修正版のタグ（`v1.0.1` など）を追加し、`v1.0.0` は動かしません。最新版を指す `v1` だけを移します。

## 5. 公開文面 / Launch copy

`<DIST>` は決定した名前に、`<ACTION_DISPLAY>` は action の表示名に置き換えます。文面は G1〜G4 と G6 を満たした状態を前提にしています。数値は [G6 の実測値](#g6-の実測値)で、公開する版で測り直して違えば直します。

### GitHub Marketplace

- **Name**: `<ACTION_DISPLAY>`（例: `Agent Instructions Lint`）
- **Primary category**: Code quality（公開画面の選択肢で確認）
- **Secondary category**: Continuous integration

> **Catch conflicting and stale AI agent instructions in CI.**
>
> AGENTS.md, CLAUDE.md and SKILL.md drift as a repository changes. This action finds conflicting directives, references to missing files, undefined commands and package manager / lockfile mismatches.
>
> - Linting is offline and deterministic: no LLM, no API key, no runtime dependencies
> - Writes a SARIF 2.1.0 file, which you can upload to GitHub Code Scanning with `github/codeql-action/upload-sarif`
> - 14 rules with configurable severity and inline suppression; messages in English or Japanese
> - Tested on 71 public repositories, 63 of which have instruction files: repositories failing with errors went from 52 to 1, and that one is a real missing `name` in a `SKILL.md`
> - In a simulation that removed 5,210 existing file references one at a time, 98.5% were reported
>
> Checks are heuristic, so review findings before acting on them. Large monorepos can get dozens of warnings for shorthand paths. Warnings never fail the job by default.

```yaml
permissions:
  contents: read
  security-events: write
steps:
  - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
  # Step 1: lint and write a SARIF file
  - id: lint
    uses: Y-Kanekoo/<DIST>@v1
    with:
      sarif-file: results.sarif
  # Step 2: upload it to Code Scanning
  - if: ${{ !cancelled() && steps.lint.outputs.sarif-path != '' }}
    uses: github/codeql-action/upload-sarif@536ab0cf61cdc964bbc218ac93b5274e7c297b2c # v4
    with:
      sarif_file: ${{ steps.lint.outputs.sarif-path }}
      category: <DIST>
```

### PyPI

- **Summary**: `Offline linter for AGENTS.md, CLAUDE.md and SKILL.md: conflicts, stale references and repository drift`
- **Keywords**: `agents-md, claude-md, linter, sarif, static-analysis, github-actions`

### Show HN

タイトルは80字以内です。

| 候補 | 文字数（23字の名前 / 16字の名前） |
| --- | --- |
| `Show HN: <DIST> – Offline linter for AGENTS.md and CLAUDE.md`（推奨） | 77 / 70 |
| `Show HN: <DIST> – Linter for AGENTS.md, CLAUDE.md, SKILL.md` | 76 / 69 |
| `Show HN: <DIST> – Static linter for AI agent instructions` | 74 / 67 |

> Coding agents follow instruction files like AGENTS.md, CLAUDE.md and SKILL.md literally. As a repository changes, those files drift: one section says npm, another says pnpm, a referenced path has moved, or a test command no longer exists.
>
> <DIST> is a small Python CLI (3.11+, standard library only) and a GitHub Action that checks for this. It makes no network calls, uses no LLM, and never runs the commands in your files. It has 14 rules: conflicting directives, package managers, output languages and test commands are errors. Missing paths, undefined npm/uv/make/just targets, lockfile mismatches and old dates are warnings. It also checks SKILL.md frontmatter.
>
> Output is text, JSON or SARIF 2.1.0. You can upload the SARIF file to GitHub Code Scanning with github/codeql-action/upload-sarif.
>
> I tested it on 71 public repositories. 63 have instruction files, and 10 of those were held out when the rules were frozen.
>
> - Repositories failing with errors went from 52 to 1 while I removed false positives. The remaining one is a real missing name in a SKILL.md.
> - Warnings are still noisy in large monorepos. On the 10 held-out repositories, the median was 0 (max 1) for the 4 with up to five instruction files, and 77 (max 202) for the 6 larger ones. Most come from shorthand paths such as schemas.ts. Warnings do not change the exit code.
> - I also simulated removing each of 5,210 existing file references. The linter reported 98.5% of them. That is a simulation, not a measure of real-world broken links.
>
> It is line-based and heuristic, not semantic. It does not understand conditions, quotes or paraphrases. You can suppress a rule per line or change its severity in a TOML file.
>
> The linter is MIT licensed: https://github.com/Y-Kanekoo/<DIST>
>
> I would like to hear which kinds of drift you see in your own repositories, and which findings are wrong.

- 登録なしで試せる無料版を紹介します。販売ページは投稿しません。
- 投票やコメントを知人に頼みません。有料版を予定している場合、質問されたら隠さず答えます。

### X（4件の連続投稿）

1件の上限は、重みつきで280字です。URL を23字と数えます。`.md` もドメインの末尾なので、`AGENTS.md` などが URL とみなされる場合（各23字）も数えました。

| 投稿 | 23字の名前: 通常 / `.md` を URL と数えた場合 | 16字の名前: 同 |
| --- | --- | --- |
| 1 | 235 / 278 | 221 / 264 |
| 2 | 233 / 248 | 233 / 248 |
| 3 | 245 / 260 | 245 / 260 |
| 4 | 246 / 246 | 232 / 232 |

投稿1:

```text
Shipped <DIST> v1.0.0 (MIT): offline linter + GitHub Action for AGENTS.md, CLAUDE.md, SKILL.md.

0 runtime deps (Python 3.11+ stdlib), no LLM, SARIF 2.1.0 + EN/JA.

uvx <DIST> .
https://github.com/Y-Kanekoo/<DIST>
```

投稿2:

```text
14 static rules catch:
- Conflicting directives, pkg managers, test commands (errors)
- Stale paths, missing npm/uv/make/just targets (warnings)
- Lockfile/config drift & invalid SKILL.md frontmatter

Warnings never fail CI (exit 0).
```

投稿3:

```text
Tested on 71 public OSS repos (63 with instruction files; 10 held out when rules froze):
- Exit-1 repos: 52 -> 1 (1 real missing SKILL.md name; 0 false exit-1)
- Holdout warnings: 4 regular repos median 0 (max 1); 6 monorepos median 77 (max 202)
```

投稿4:

```text
GitHub Actions: run Y-Kanekoo/<DIST>@v1 to write SARIF 2.1.0, then upload to Code Scanning with github/codeql-action/upload-sarif.

Tune rules in .<DIST>.toml. Hit a false positive or missed drift? Open an issue.
```

### Product Hunt

- **Tagline**: `Catch conflicting and stale instructions in AGENTS.md`
- **Description**:

  > An offline linter for AGENTS.md, CLAUDE.md and SKILL.md. It finds conflicting directives, missing files, undefined commands and lockfile mismatches. No LLM or API key. Free and MIT licensed, with a GitHub Action and SARIF output.

- **First comment**:

  > Hi, I'm the maker. Coding agents rely on instruction files, but nothing tells you when those files fall out of sync with the repository. This tool does that with plain static checks. It is heuristic, so false positives happen, and reports of them are the most useful feedback you can give me.

### Pro（G5 を満たした後だけ使う）

> **Pro Rule Pack — $29, one-time.** Additional drift rules and configuration templates for common stacks. Includes 12 months of rule and toolchain parser updates. Every version you download keeps working offline after that. No subscription.
>
> The MIT-licensed core stays free, including every rule it ships today.

## 6. 判断に使う指標 / What to measure

目標値は実測を始めてから決めます。CLI に利用状況の送信機能は追加しません。

| 知りたいこと | 情報源 |
| --- | --- |
| 導入されているか | GitHub の公開ワークフローの検索、PyPI の公開統計 |
| 検査が役に立つか | Issue に届いた誤検出・見逃しの報告 |
| 有料版に需要があるか | 追加ルールの要望と、具体的な利用場面の有無 |
| 価格が妥当か | Polar の購入・返金・解約の記録 |

具体的な要望がなければ、有料版を作らず OSS の改善を続けます。

## 出典 / Sources

2027-01-01 に確認。

- Polar: [fees](https://polar.sh/docs/merchant-of-record/fees) / [payouts](https://polar.sh/docs/features/finance/payouts) / [supported countries](https://polar.sh/docs/merchant-of-record/supported-countries) / [license keys](https://polar.sh/docs/features/benefits/license-keys) / [GitHub access](https://polar.sh/docs/features/benefits/github-access)
- Lemon Squeezy: [Saying goodbye to Lemon Squeezy](https://www.lemonsqueezy.com/blog/saying-goodbye-to-lemon-squeezy)
- Stripe: [Managed Payments eligibility](https://docs.stripe.com/payments/managed-payments/eligibility) / [pricing (Japan)](https://stripe.com/jp/managed-payments/pricing)
- PyPI: [pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) / [existing `agents-md-lint` package](https://pypi.org/project/agents-md-lint/)
- GitHub: [publishing actions](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace) / [SARIF support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) / [existing `agents-md-lint` action](https://github.com/marketplace/actions/agents-md-lint)
- Hacker News: [Show HN guidelines](https://news.ycombinator.com/showhn.html)
