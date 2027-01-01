# Monetization & Launch Kit / 収益化・公開キット

OSS の中核（OSS Core）を無料で配り、追加ルールとチーム向け CI 機能を有料で販売するための計画です。作業の一覧は [HUMAN_TODO.md](../HUMAN_TODO.md) にあります。

This is the plan for a free OSS core with paid rule packs and team CI features. Launch copy is in English.

- **状態**: 計画。有料版は未実装・未販売です。価格は検証前の仮説です。
- **外部サービスの情報**: 2027-01-01 に確認しました。手数料や規約は、契約の直前に[出典](#出典--sources)で再確認してください。
- **数値の扱い**: 利用者数・売上・効果の数値は、実測値がないため記載していません。文面にも書き足さないでください。

## 1. 公開前に解決すること / Launch gates

| # | 条件 | 理由 | 担当 |
| --- | --- | --- | --- |
| G1 | 配布名と action 名を決める | `agents-md-lint` は、PyPI でも GitHub Marketplace でも別作者が使用済み。用途も近く、混同される | 人間 |
| G2 | 指摘メッセージを英語でも出力する | 英語圏の利用者に内容が伝わるようにする。**実装済み**（既定は英語、`--lang ja` で日本語） | 開発 |
| G3 | 実際の GitHub ランナーで action を確認する | テストはローカルの bash で action の処理を実行しているだけで、GitHub 上では未検証 | 人間 |
| G4 | PyPI とタグを公開する | 固定できるバージョンがないと、CI に安心して導入できない | 人間 |
| G5 | 有料版の成果物を完成させる | 存在しない機能を販売しない | 開発 |

無料版の告知には G1〜G4、有料版の販売開始には G1〜G5 が必要です。

## 2. 製品構成 / Packaging

| | OSS Core | Pro Rule Pack | Team CI Bundle |
| --- | --- | --- | --- |
| 対象 | すべての開発者 | 個人・フリーランス | 複数のリポジトリを持つチーム |
| 価格（仮説） | 無料（MIT） | **$29 買い切り** | **$9/月（BYOK）** |
| 内容 | 現在の全14ルール、text/JSON/SARIF、GitHub Action | 追加ルールと、スタック別の設定テンプレート | Pro の内容に加え、複数リポジトリの共通設定と、LLM による意味的な矛盾の検査 |
| LLM | 使わない | 使わない | 利用者自身の API キーを使う |
| 状態 | 実装済み | **未実装** | **未実装** |

### 守る境界

1. **無料の機能を有料へ移さない。** 既存のルール・出力形式・action は OSS に残します。
2. **OSS Core は実行時依存ゼロ・通信なしを保つ。** ライセンス確認や LLM の呼び出しを Core に入れません。
3. **誤検出の修正は OSS で行う。** 有料にするのは新しい検査と運用機能だけです。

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
2. **PyPI**: Trusted Publisher を登録し、次の案を `.github/workflows/release.yml` として別の PR で追加する。API トークンは作らない。

   ```yaml
   name: release
   on:
     push:
       tags: ["v*"]
   permissions:
     contents: read
   jobs:
     build:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v7
         - uses: actions/setup-python@v7
           with:
             python-version: "3.12"
         - run: python -m pip install build && python -m build
         - uses: actions/upload-artifact@v7
           with:
             name: dist
             path: dist/
     publish:
       needs: build
       runs-on: ubuntu-latest
       environment: pypi # Required reviewers で人間の承認を必須にする
       permissions:
         id-token: write
       steps:
         - uses: actions/download-artifact@v8
           with:
             name: dist
             path: dist/
         - uses: pypa/gh-action-pypi-publish@release/v1
   ```

   追加するときに、各 action の現行バージョンを確認し、コミット SHA に固定する。
3. **Marketplace**: リリースの作成画面で「Publish this Action to the GitHub Marketplace」を選ぶ。公開リポジトリであること、直下に `action.yml` があること、名前が一意であること、2要素認証が条件。GitHub の事前審査はない。
4. **告知**: Show HN と Product Hunt は別の日にし、それぞれの質問に回答できる時間を確保する。
5. **有料版**: 無料版への反応から追加ルールを選び、G5 を満たしてから Polar の商品を公開する。

問題があれば、PyPI は該当バージョンを yank し、修正版を出します。action は修正版のタグを追加し、公開済みのタグは動かしません。

## 5. 公開文面 / Launch copy

`<NAME>` は決定した名前に置き換えます。文面は G1〜G4 を満たした状態を前提にしています。

### GitHub Marketplace

- **Name**: `Agent Instructions Lint (SARIF)`（仮）
- **Primary category**: Code quality（公開画面の選択肢で確認）

> **Lint the instructions your coding agents follow.**
>
> AGENTS.md, CLAUDE.md and SKILL.md drift as a repository changes. This action finds conflicting directives, references to missing files, undefined commands and package manager / lockfile mismatches.
>
> - Linting is offline: no LLM, no API key
> - SARIF 2.1.0 output for GitHub Code Scanning
> - 14 rules with configurable severity and inline suppression
>
> Checks are heuristic, so review findings before acting on them.

### PyPI

- **Summary**: `Offline linter for AGENTS.md, CLAUDE.md and SKILL.md: conflicts, stale references and repository drift`
- **Keywords**: `agents-md, claude-md, linter, sarif, static-analysis, github-actions`

### Show HN

> **Title**: Show HN: <NAME> – an offline linter for AGENTS.md and CLAUDE.md
>
> I kept finding instruction files that no longer matched the repository: one section said npm, another said pnpm, and a referenced doc had been deleted. Coding agents take those files at face value.
>
> <NAME> is a small Python CLI that checks for this. It looks for conflicting directives, missing paths, undefined npm/uv/make/just commands, lockfile mismatches, old dates and broken SKILL.md frontmatter. It uses only the standard library and makes no network calls. Output is text, JSON or SARIF, and there is a GitHub Action.
>
> It is line-based and heuristic, not semantic. It does not understand conditions, quotes or paraphrases, so expect some false positives and misses. You can suppress a rule per line or change its severity in a TOML file.
>
> The linter is MIT licensed. I would like to hear which kinds of drift you see in your own repositories, and which findings are wrong.

- 最初の段落は実体験かどうかを確認し、違う場合は書き換えます。
- 登録なしで試せる無料版を紹介します。販売ページは投稿しません。
- 投票やコメントを知人に頼みません。有料版を予定している場合、質問されたら隠さず答えます。

### Product Hunt

- **Tagline**: `Catch conflicting and stale instructions in AGENTS.md`
- **Description**:

  > An offline linter for AGENTS.md, CLAUDE.md and SKILL.md. It finds conflicting directives, missing files, undefined commands and lockfile mismatches. No LLM or API key. Free and MIT licensed, with a GitHub Action and SARIF output.

- **First comment**:

  > Hi, I'm the maker. Coding agents rely on instruction files, but nothing tells you when those files fall out of sync with the repository. This tool does that with plain static checks. It is heuristic, so false positives happen, and reports of them are the most useful feedback you can give me.

### Pro（G5 を満たした後だけ使う）

> **Pro Rule Pack — $29, one-time.** Additional drift rules and configuration templates for common stacks. Runs offline, like the core.
>
> **Team CI Bundle — $9/month, bring your own key.** Everything in Pro, plus shared configuration across repositories and LLM-assisted conflict checks. Your API key stays in your environment, and your instruction files go directly to the LLM provider you choose, not to us.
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
