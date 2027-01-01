# HUMAN TODO

> 人間にしかできない作業の記録。形式: `- [ ] 内容 #p1〜#p3 #タグ`。完了したら `- [x]`。
> 背景と文面は [docs/MONETIZATION_LAUNCH_KIT.md](docs/MONETIZATION_LAUNCH_KIT.md) を参照。上から順に進める。

## 1. 名前の決定（ほかのすべての前提）

- [ ] PyPI の配布名を決める。`agents-md-lint` は別作者が使用済み。候補は `agent-instructions-lint`（推奨。用途が伝わる）と `agent-file-drift`（短いが、矛盾の検査は伝わらない）。どちらも 2027-01-02 時点で PyPI・npm・Marketplace に未登録。単数形の `agent-instruction-lint` は別の名前として第三者が取得できる点に注意する。`instruction-drift-lint` は、PyPI にある同種のツール `instruction-drift` と紛らわしいため候補から外した。決定後、`pyproject.toml` の `name` と README の変更を依頼する #p1 #setup
- [ ] Marketplace の action 名を決める。`agents-md-lint` は別作者が使用済みのため、`action.yml` の `name` は仮に `Agent Instructions Lint (SARIF)` としている。一意かどうかは手順3の公開画面で確認する #p1 #setup

## 2. PyPI（Trusted Publisher）

- [ ] PyPI アカウントを作成またはログインし、2要素認証を有効にする #p1 #setup
- [ ] GitHub の Settings → Environments で `pypi` を作成し、Required reviewers に自分を設定する #p1 #setup
- [ ] PyPI のアカウント画面の Publishing で pending publisher を登録する。プロジェクト名=決定した配布名、Owner=`Y-Kanekoo`、Repository=`agents-md-lint`、Workflow=`release.yml`、Environment=`pypi`。登録だけでは名前は予約されないため、次の公開まで間を空けない #p1 #setup
- [ ] キットにある `release.yml` の案を別の PR で追加・マージした後、`v` で始まるタグを push し、`pypi` 環境の承認画面で公開を承認する #p1 #deploy

## 3. GitHub Marketplace

- [ ] GitHub の2要素認証を有効にし、GitHub Marketplace Developer Agreement に同意する #p1 #setup
- [ ] テスト用の公開リポジトリで README のワークフローを実行し、Code Scanning に指摘が表示されることを確認する（実際の GitHub ランナーでは未検証） #p1 #deploy
- [ ] GitHub の Releases → Draft a new release で `v0.2.0` などのタグを作り、「Publish this Action to the GitHub Marketplace」を選んで公開する。その後、README の `@main` をタグかコミット SHA に置き換える #p1 #deploy

## 4. Polar.sh（有料版が完成してから公開する）

- [ ] Polar.sh に組織を作成し、本人確認と、日本の銀行口座への支払い設定を完了する。個人で登録できるかを Stripe Connect Express の要件で確認する #p1 #setup
- [ ] Polar のサンドボックスで商品「Pro Rule Pack」（$29・買い切り）と「Team CI Bundle」（$9・月額）を作成し、ライセンスキーとファイル配布の特典を付けて、購入から返金まで試す #p1 #setup
- [ ] 返金条件・利用規約・プライバシーポリシーと、日本での所得税・消費税の扱いを確認する。必要なら税理士に相談する #p1 #setup
- [ ] 有料版の成果物が完成し、サンドボックスでの確認が済んでから、本番の商品を公開する #p1 #deploy

Lemon Squeezy の商品作成は不要。2026-11-16 に新規ストアの受付を終了し、2027-03-31 に決済処理を停止するため。

## 5. 告知

- [ ] キットの公開条件をすべて満たした後、Show HN と Product Hunt の文面を自分の言葉に直して投稿し、当日は質問に回答する #p2 #deploy
