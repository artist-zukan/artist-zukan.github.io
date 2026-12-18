# アーティスト図鑑

日本のシンガーソングライターの公式リンクと作品をまとめるサイトです。GitHub Actionsが毎日3時台に新しいアーティストを追加し、GitHub Pagesに公開します。サーバー代もAPIキーも要りません。

## 運用

- **今すぐ集める**: Actions →「毎日の収集と公開」→ Run workflow
- **1日の件数を変える**: `config.json` の `new_per_day`（手動実行のときは入力欄の数が優先）
- **掲載依頼を受ける**: 申請フォームの回答スプレッドシートで「掲載OK」にチェックすると、次回の収集で載ります（`config.json` の `form_url` と `approved_csv` で設定。連絡先は公開用シートに入れません）。GitHubのIssueで届いた分は「掲載OK」ラベルを付けます
- **先に載せたい人**: `data/priority.txt` に名前を1行ずつ書くと、候補の中にいれば優先されます
- **手で加える人**: `data/manual.json` に名前と公式リンクを書くと、次の収集で載ります
- **画像が無い人を調べる**: `python scripts/todo_images.py` で次に調べる人が出ます。見つけたリンクは `data/manual.json` に `"id": ページ番号` つきで書き、`--done 番号` で調査済みにします
- **バンドなど別の名義の作品**: `data/manual.json` のその人に `units`（名義の名前・Apple Musicの作品番号 `albums`・公式リンク）を書くと、「◯◯ 名義」と付いて作品一覧に並びます
- **ライブ情報**: `data/live.json` に、番号ごとに `page`（公式の予定ページ）、`events`（`date`・`title`・`pref`・`venue` 会場名・`time`「17:30開場 / 18:00開演」・`address` 会場の住所・`venue_url` ライブハウスの公式サイト・`url` 告知かチケット。会場の住所とサイトは分かるときに必ず入れる。同じ会場は1回書けばほかの予定にも出ます）、`style`（例: いまは路上ライブが中心です。本人の発信で確かめられたときだけ）、`streams`（配信アプリ: `app`・`when`「毎週水曜 21時ごろ」・`url`）、`checked`（確認日）を書く。過ぎた予定は自動で消えます
- **YouTubeの埋め込みが無い人を調べる**: `python scripts/todo_youtube.py` で次に調べる人が出ます。`https://www.youtube.com/channel/UC…` の形のリンクを `data/manual.json` に足すと、本人のページに動画が出ます
- **クレジット**: 作詞・作曲・編曲、録音、デザイン、写真はMusicBrainzから毎日60人ずつ集めます。手で足すときは `data/credits.json` に `{"番号": {"作品名": {"編曲": ["名前"], "スペシャルサンクス": ["名前"]}}}` と書きます（本人や事務所から届いたもの、CDや公式サイトで確かめたものだけ）
- **追加の配分**: 大御所や亡くなった方も載せますが、最近3年に新作の無い方は1日の追加の3分の1まで（あふれた分は `data/later.json` に控え、翌日以降に）。トップは今歌っている人を先に出します
- **音楽年表の歌**: `data/hits.json` に年・名前・曲名を1行ずつ書く（`note` は任意）。まだ載っていない人の歌は、その人が載った日から出ます。その年のできごととブームは `data/events.json`、ドラマや映画、CMから広まった歌は `data/tieups.json`
- **掲載をやめる**: `data/blocklist.txt` に `site:番号`（ページURL末尾の番号）を1行足す
- **ジャンルを増やす**: `config.json` の `genres` に1項目足す（`intro_word` は、日本語版Wikipediaの紹介文の冒頭にあるべき肩書き）
- **独自ドメイン**: Settings → Pages で設定し、`config.json` の `custom_domain` にも書く。以前のURLは自動で転送されます

## しくみ

1. `scripts/collect.py` が公開APIから集め、`data/artists/` に1人1ファイルで保存
2. `scripts/export.py` が画面用にまとめる
3. `web/`（React + Vite）が全ページを静的HTMLにして `dist/` に書き出す

デザインの色・文字・余白は `web/src/style.css` の先頭にまとめています。手元で確かめるには `python scripts/export.py && cd web && npm ci && npm run build`。

## データ

Wikidata、MusicBrainz、iTunes Search APIから取得し、人選には日本語版Wikipediaの紹介文を使っています（本文は保存しません）。アイコンは画像を保存せず、SpotifyまたはDeezerが公開しているURLを参照します。lit.linkやLinkCoreなどのまとめページは、本人のSNSや公式サイトに貼られているURLをリンクとして載せます。ページの中身を自動で読み取ることはしません（lit.linkは規約で他ユーザーの情報収集を禁じています）。毎週の作業でも、本人のプロフィール欄などでURLを見かけたら `data/manual.json` の links に足すだけにします。

## 足りないリンクを補う

`data/check.md` に、まとめページは分かっているのにSNSなどが足りない人が並びます。ページを自分で開いて確かめ、Issueの「掲載を依頼する」にリンク先を貼り、「掲載OK」ラベルを付けると次回の収集で加わります。

## 取材記事とキーワード（data/people.json）

週に一度の調査では、記事を調べる人について、同じ検索結果や公式プロフィールから次のことも分かれば足す。確かめられたことだけを書き、無ければ書かない。
- `roles`: 観光大使、ふるさと大使などの公的な肩書（正式な名前で。自治体や本人の公式プロフィールで確かめる。例 `["やまなし大使"]`）
- `guest`: ほかの人の名義の作品への参加や楽曲提供。`{"title", "by" 相手の名前, "kind": "コラボ" か "提供", "role": "作詞・作曲", "year"}`
- `only`: 1つのサービスやYouTubeでしか聴けない曲。`{"title", "where": "LINE MUSIC限定", "year", "url"}`


- 大切にすること: 芸能人ではなく、自分の歌を作って歌い続けている人。知られていない人ほど優先する。
- `articles` は1人3件まで。`about` は見出しを写さず、分かる人となりを自分の言葉で30字前後に。
- `tags` は検索で使うキーワード（例: 看護師、ピアノ、路上ライブ）。本人が取材や公式プロフィールで公表している仕事・楽器・活動だけを、1人3つまで。前の仕事は「元看護師」のように書く。病気、家族、恋愛、信条、国籍などは書かない。

## タイアップとラジオ

- `data/tieups.json` … ドラマ・映画・アニメ・CMなどで使われた曲。`{"year", "kind", "work", "plot", "name", "title", "how", "role"}`。role は「主題歌」「エンディングテーマ」など。作品一覧の曲名の下と、年表に出ます。
- `data/people.json` の `radio` … 本人がパーソナリティのレギュラー番組。`[{"title", "station", "when", "url", "radiko"}]`。radiko は放送局のライブページ（例 `https://radiko.jp/#!/live/FMTOYAMA`）。いま放送中だと公式サイトで確かめられたものだけ載せ、終わった番組は消します。
- `data/people.json` の `guest` … ほかの人に提供した曲や、参加した曲。`[{"title", "by"（歌う人）, "kind"（提供・コラボなど）, "role"（作詞・作曲など）, "date"（発売日 YYYY-MM-DD）, "year", "on"（収録作品やタイアップ）, "url"}]`。本人の公式サイトの WORKS などで確かめたものだけ。発売日の新しい順に出ます。
