"""data/ から dist/ に静的サイトを書き出す。"""
import html, json, os, shutil, sys
from urllib.parse import quote
from common import *

OUT = ROOT / "dist"
S = CONFIG
REPO = os.environ.get("GITHUB_REPOSITORY", "owner/artist-zukan")
owner, name = REPO.split("/")
host = f"{owner.lower()}.github.io"
BASE = (f"https://{S['custom_domain']}/" if S["custom_domain"] else
        f"https://{host}/" if name.lower() == host else f"https://{host}/{name}/")
e = lambda s: html.escape(str(s or ""), quote=True)
KIND = {"Album": "アルバム", "EP": "EP", "Single": "シングル"}
SEARCH = [("spotify", "Spotify", "https://open.spotify.com/search/{}"),
          ("apple", "Apple Music", "https://music.apple.com/jp/search?term={}"),
          ("ytmusic", "YouTube Music", "https://music.youtube.com/search?q={}"),
          ("amazon", "Amazon Music", "https://music.amazon.co.jp/search/{}")]


def page(title, desc, body, root, path, ld=None):
    ldjson = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>' if ld else ""
    return f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(BASE + path)}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="website"><meta property="og:url" content="{e(BASE + path)}">
<meta name="theme-color" content="#0b4f43"><link rel="icon" href="{root}icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{root}style.css">{ldjson}</head><body>
<header class="top"><a class="brand" href="{root}">{e(S['site_name'])}</a>
<nav><a href="{root}about/">このサイトについて</a></nav></header>
{body}
<footer><p>データ: <a href="https://www.wikidata.org/">Wikidata</a>、<a href="https://musicbrainz.org/">MusicBrainz</a>、Apple Music（iTunes Search API）</p>
<p><a href="{root}about/#request">掲載・修正・削除の依頼</a></p></footer>
</body></html>"""


def write(path, text):
    p = OUT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, "utf-8")


def avatar(a, cls=""):
    ini = e((a["name"] or "?")[0])
    img = f'<img src="{e(a["icon"])}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">' if safe_url(a.get("icon")) else ""
    return f'<span class="av {cls}" aria-hidden="true">{ini}{img}</span>'


def ext(url, label, cls=""):
    return f'<a class="{cls}" href="{e(url)}" target="_blank" rel="noopener">{label}</a>'


def short(url):
    s = re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
    m = re.match(r"(?:x|instagram|tiktok)\.com/@?([^/]+)$", s)
    return "@" + m.group(1) if m else (s if len(s) < 40 else s[:38] + "…")


def links_html(a):
    out = []
    for g in GROUP_ORDER:
        ls = [l for l in a["links"] if GROUP[l["type"]] == g and safe_url(l["url"])]
        if ls:
            out.append(f'<h3>{g}</h3><ul class="links">' + "".join(
                "<li>" + ext(l["url"], f'<b>{e(LABEL[l["type"]])}</b><span>{e(short(l["url"]))}</span>') + "</li>" for l in ls) + "</ul>")
    return "".join(out)


def embeds_html(a):
    first = lambda fn: next((fn(l["url"]) for l in a["links"] if fn(l["url"])), None)
    out, sid, yt = [], first(spotify_id), first(youtube_channel)
    if sid:
        out.append(f'<iframe title="Spotifyプレーヤー" loading="lazy" height="352" src="https://open.spotify.com/embed/artist/{sid}" allow="encrypted-media; fullscreen"></iframe>')
    if yt:
        out.append(f'<iframe class="yt" title="YouTubeの最新動画" loading="lazy" src="https://www.youtube-nocookie.com/embed/videoseries?list=UU{yt[2:]}" allow="encrypted-media; fullscreen; picture-in-picture" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>')
    ig = first(lambda u: (re.fullmatch(r"https://www\.instagram\.com/([\w.]+)/?", u) or [None, None])[1])
    if ig:
        out.append(f'<div class="tap"><button type="button" data-embed="https://www.instagram.com/{e(ig)}/embed/" data-title="Instagram">Instagramをここに表示</button></div>')
    return f'<section><h2>聴く・見る</h2><div class="embeds">{"".join(out)}</div></section>' if out else ""


def releases_html(a):
    if not a["releases"]:
        return '<section><h2>作品</h2><p class="none">リリース情報はまだ集まっていません。</p></section>'
    rows, last = [], None
    for r in a["releases"]:
        y = r["date"][:4] or "年不明"
        have = {l["type"] for l in r["links"]}
        q = quote(f"{a['name']} {r['title']}", safe="")
        direct = "".join(ext(l["url"], e(LABEL[l["type"]]), "go") for l in r["links"] if safe_url(l["url"]))
        find = "".join(ext(u.format(q), e(n)) for k, n, u in SEARCH if k not in have)
        rows.append(f'<li{"" if y == last else " class=ny"}><span class="y">{"" if y == last else y}</span><div>'
                    f'<p class="t">{e(r["title"])}<small>{KIND.get(r["kind"], e(r["kind"]))}</small></p>'
                    f'<p class="subs">{direct}</p><details><summary>ほかのサブスクで探す</summary><p class="find">{find}</p></details></div></li>')
        last = y
    return f'<section><h2>作品 <small>{len(rows)}</small></h2><ol class="rel">{"".join(rows)}</ol></section>'


def artist_page(a):
    glabel = "・".join(g["label"] for g in S["genres"] if g["key"] in a["genres"])
    meta = " / ".join(x for x in [glabel, f"{a['pref']}出身" if a.get("pref") else ""] if x)
    n = len(a["links"])
    issue = f"https://github.com/{REPO}/issues/new?template=fix.yml&title=" + quote(f"修正・削除: {a['name']}（{a['id']}）")
    body = f"""<main class="artist"><div class="hero">{avatar(a, "big")}<div>
<h1>{e(a['name'])}</h1><p class="kana">{e(a.get('kana') or a.get('roma'))}</p><p class="meta">{e(meta)}</p></div></div>
<section><h2>リンク <small>{n}</small></h2>{links_html(a)}</section>{embeds_html(a)}{releases_html(a)}
<p class="foot">{a['updated'].replace('-', '/')} 確認　<a href="{e(issue)}" target="_blank" rel="noopener">この情報を直す・消す</a></p></main>
<script>document.querySelectorAll('[data-embed]').forEach(b=>b.onclick=()=>{{const f=document.createElement('iframe');f.src=b.dataset.embed;f.title=b.dataset.title;f.height=480;b.parentNode.replaceWith(f)}})</script>"""
    ld = {"@context": "https://schema.org", "@type": "MusicGroup", "name": a["name"],
          "url": f"{BASE}artist/{a['id']}/", "sameAs": [l["url"] for l in a["links"]]}
    return page(f"{a['name']}のSNS・サブスク・作品リンク | {S['site_name']}",
                f"{a['name']}の公式サイト、SNS、YouTube、サブスクへのリンク{n}件と、リリース作品{len(a['releases'])}件のまとめ。",
                body, "../../", f"artist/{a['id']}/", ld)


def visible(a):
    return {**a, "links": shown(a["links"]),
            "releases": [{**r, "links": shown(r["links"])} for r in a["releases"]]}


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "site", OUT)
    blocked = {l.split("#")[0].strip() for l in (DATA / "blocklist.txt").read_text("utf-8").splitlines()}
    arts = [visible(a) for a in load_artists() if not {f"site:{a['id']}", a.get("qid"), a.get("mbid")} & (blocked - {""})]
    idx = []
    for a in arts:
        write(f"artist/{a['id']}/index.html", artist_page(a))
        groups = [l["type"] for l in a["links"] if l["type"] != "wikipedia"]
        idx.append({"i": a["id"], "n": a["name"], "k": a.get("kana") or "", "r": a.get("roma") or "",
                    "w": row_of(a.get("kana"), a["name"], a.get("roma")), "p": a.get("pref") or "", "g": a["genres"],
                    "v": a["icon"] if safe_url(a.get("icon")) else "", "s": list(dict.fromkeys(LABEL[t] for t in groups)),
                    "c": len(a["releases"]), "y": max([r["date"][:4] for r in a["releases"]], default=""), "d": a["added"]})
    write("index.json", json.dumps(idx, ensure_ascii=False, separators=(",", ":")))
    status = json.loads((DATA / "status.json").read_text("utf-8")) if (DATA / "status.json").exists() else {}
    genres = [{"key": g["key"], "label": g["label"]} for g in S["genres"]]
    home = f"""<main class="home"><h1>{e(S['tagline'])}</h1>
<label class="search"><span class="vh">アーティストを検索</span><input id="q" type="search" placeholder="名前・よみ・ローマ字で検索" autocomplete="off"></label>
<div class="tabs" id="rows" role="group" aria-label="五十音"></div>
<div class="bar"><p id="count" aria-live="polite">{len(arts)}組</p>
<select id="genre" aria-label="ジャンル"{' hidden' if len(genres) < 2 else ''}><option value="">すべてのジャンル</option>{"".join(f'<option value="{g["key"]}">{e(g["label"])}</option>' for g in genres)}</select>
<select id="pref" aria-label="出身地"><option value="">出身地すべて</option></select>
<select id="sort" aria-label="並び順"><option value="kana">五十音順</option><option value="new">追加が新しい順</option><option value="rel">最近リリースした順</option></select></div>
<ul id="list" class="list"></ul><button id="more" type="button" hidden>もっと見る</button>
<noscript><p>一覧の表示にはJavaScriptが必要です。</p></noscript>
<p class="foot">{e(status.get('date', '').replace('-', '/'))} 更新　毎日少しずつ増えています</p></main><script src="app.js"></script>"""
    write("index.html", page(f"{S['site_name']} | シンガーソングライターのSNS・サブスクリンク集", S["tagline"], home, "", ""))
    about = f"""<main class="text"><h1>このサイトについて</h1>
<p>{e(S['site_name'])}は、日本のアーティストの公式サイト、SNS、YouTube、サブスクのリンクと、リリース作品をまとめる非公式のサイトです。いまはシンガーソングライターを中心に、毎日少しずつ追加しています。</p>
<h2>情報の集め方</h2><p>WikidataとMusicBrainzという公開データベースと、Apple Musicの公開検索から自動で集めています。誤りや抜けが含まれることがあります。画像は保存せず、各サービスが埋め込み用に公開しているものを表示しています。</p>
<h2>作品のリンク</h2><p>色つきのボタンは作品ページに直接つながります。「ほかのサブスクで探す」は、そのサービスの検索結果を開きます。</p>
<h2 id="request">掲載・修正・削除の依頼</h2><p>ご本人からの依頼を優先して対応します。送信にはGitHubのアカウント（無料）が必要です。</p>
<ul class="links"><li><a href="https://github.com/{e(REPO)}/issues/new?template=add.yml"><b>掲載を依頼する</b><span>名前とリンクを送る</span></a></li>
<li><a href="https://github.com/{e(REPO)}/issues/new?template=fix.yml"><b>修正・削除を依頼する</b><span>どのページかを伝える</span></a></li></ul></main>"""
    write("about/index.html", page(f"このサイトについて | {S['site_name']}", S["tagline"], about, "../", "about/"))
    write("404.html", page(f"ページが見つかりません | {S['site_name']}", "", f'<main class="text"><h1>ページが見つかりません</h1><p><a href="{e(BASE)}">トップで名前を検索する</a></p></main>', BASE, "404.html"))
    urls = ["", "about/"] + [f"artist/{a['id']}/" for a in arts]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
          "".join(f"<url><loc>{BASE}{u}</loc></url>" for u in urls) + "</urlset>")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")
    print(f"{len(arts)}組を書き出しました → {BASE}")


if __name__ == "__main__":
    main()
