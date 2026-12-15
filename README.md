# アーティスト図鑑

日本のシンガーソングライターの公式リンクと作品をまとめるサイトです。GitHub Actionsが毎日3時台に新しいアーティストを追加し、GitHub Pagesに公開します。サーバー代もAPIキーも要りません。

## 運用

- **今すぐ集める**: Actions →「毎日の収集と公開」→ Run workflow
- **1日の件数を変える**: `config.json` の `new_per_day`（手動実行のときは入力欄の数が優先）
- **掲載依頼を受ける**: 届いたIssueを確認し、「掲載OK」ラベルを付けると次回の収集で載ります
- **掲載をやめる**: `data/blocklist.txt` に `site:番号`（ページURL末尾の番号）を1行足す
- **ジャンルを増やす**: `config.json` の `genres` に1項目足す
- **独自ドメイン**: Settings → Pages で設定し、`config.json` の `custom_domain` にも書く。以前のURLは自動で転送されます

## データ

Wikidata、MusicBrainz、iTunes Search APIから取得しています。Spotifyのアイコンは画像を保存せず、埋め込み用に公開されたURLを参照します。リットリンクは規約で他ユーザーの情報収集や競合事業への利用が禁じられているため、ページの読み取りはせず、URLへのリンクだけを載せます。
