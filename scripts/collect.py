"""毎日の収集。公開API（Wikidata / MusicBrainz / iTunes Search / Spotify oEmbed）だけを使う。
APIキー不要。lit.linkとLinkCoreのページは読みに行かず、URLをリンクとして載せるだけ。"""
import argparse, csv, datetime as dt, hashlib, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from common import *
from titles import JA, fold, is_romaji

REPO = os.environ.get("GITHUB_REPOSITORY", "")
UA = f"ArtistZukan/1.0 (https://github.com/{REPO or 'example/artist-zukan'})"
WAIT = {"musicbrainz.org": 1.2, "itunes.apple.com": 3.5, "open.spotify.com": 1.0, "api.deezer.com": 0.3,
        "query.wikidata.org": 2.0, "www.wikidata.org": 1.0, "ja.wikipedia.org": 1.0}
_last, errors = {}, []
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()


def get(url, params=None, headers=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    host = urllib.parse.urlparse(url).hostname
    tries = 5 if host == "musicbrainz.org" else 3
    for attempt in range(tries):
        gap = WAIT.get(host, 0.5) - (time.monotonic() - _last.get(host, -99))
        if gap > 0:
            time.sleep(gap)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
            with urllib.request.urlopen(req, timeout=70) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 404, 410):
                return None
            err = f"{host}: HTTP {e.code}"
        except Exception as e:
            err = f"{host}: {type(e).__name__}"
        finally:
            _last[host] = time.monotonic()
        if attempt < tries - 1:
            time.sleep(min(5 * (attempt + 1) ** 2, 45))
    errors.append(err)
    raise RuntimeError(err)


def attempt(fn, *a, default=None):
    try:
        r = fn(*a)
        return default if r is None else r
    except Exception as e:
        print(f"  ! {fn.__name__}: {type(e).__name__}: {e}")
        return default


# ---------- 候補リスト ----------
def sparql(q):
    r = get("https://query.wikidata.org/sparql", {"query": q, "format": "json"})
    return r["results"]["bindings"] if r else []


def wikidata_candidates(genre):
    """(採用, 見送り)。Wikidataの職業欄は広すぎるので、紹介文の冒頭でそう名乗っている人だけを採る。"""
    rows = sparql("SELECT ?item (SAMPLE(?m) AS ?mbid) (MAX(?s) AS ?n) (SAMPLE(?t) AS ?title) (SAMPLE(?d) AS ?desc) (SAMPLE(?l) AS ?name) WHERE { " +
                  genre["wikidata_where"] + " ?item wikibase:sitelinks ?s. OPTIONAL { ?item wdt:P434 ?m } "
                  "OPTIONAL { ?a schema:about ?item; schema:isPartOf <https://ja.wikipedia.org/>; schema:name ?t } "
                  "OPTIONAL { ?item rdfs:label ?l FILTER(LANG(?l)='ja') } OPTIONAL { ?item schema:description ?d FILTER(LANG(?d)='ja') } } GROUP BY ?item ORDER BY ?n")
    val = lambda r, k: r.get(k, {}).get("value")
    titles = [val(r, "title") for r in rows if val(r, "title")]
    intro = {}
    for i in range(0, len(titles), 20):
        intro.update(attempt(wikipedia_intros, titles[i:i + 20], default={}))
    ok, ng = [], []
    for r in rows:
        c = {"qid": val(r, "item").rsplit("/", 1)[1], "mbid": val(r, "mbid"), "genre": genre["key"], "name": val(r, "name") or "", "n": int(val(r, "n") or 0)}
        text = intro.get(val(r, "title"))
        good = is_genre(text, genre["intro_word"]) if text else genre["intro_word"] in (val(r, "desc") or "")
        (ok if good else ng).append(c)
    return ok, ng


def wikipedia_intros(titles):
    r = get("https://ja.wikipedia.org/w/api.php", {"action": "query", "format": "json", "formatversion": 2, "prop": "extracts",
            "exintro": 1, "explaintext": 1, "exlimit": 20, "titles": "|".join(titles)})
    return {p["title"]: p.get("extract", "") for p in (r or {}).get("query", {}).get("pages", [])}


# 本業が音楽ではない人の肩書き。word より前にあれば、芸能活動が主とみて載せない
CELEB = re.compile("俳優|女優|声優|アイドル|タレント|実業家|YouTuber|ユーチューバー|演歌|コメディアン|お笑い|芸人|モデル|司会|アナウンサー|政治家|スポーツ|レスラー")


def is_genre(text, word):
    """「〇〇は、日本のシンガーソングライター、俳優。」の肩書きの3番目までに word があり、芸能の肩書きが先に無いか。"""
    text = re.sub(r"[（(][^（()）]*[）)]", "", re.sub(r"[（(][^（()）]*[）)]", "", text))
    first = re.split(r"。|\n", text.strip())[0].replace("シンガー・ソングライター", "シンガーソングライター")
    roles = first.split("は、", 1)[-1]
    if "日本" not in roles and re.search(r"アメリカ|イギリス|韓国|中国|台湾|カナダ|フランス|ブラジル|オーストラリア", roles):
        return False
    parts = re.split(r"[、，・／/]|および|兼", roles)[:3]
    k = next((i for i, x in enumerate(parts) if word in x), None)
    return k is not None and "元" + word not in parts[k] and not any(CELEB.search(x) for x in parts[:k])


def musicbrainz_candidates(genre):
    out, off = [], 0
    while off < 3000:
        r = get("https://musicbrainz.org/ws/2/artist",
                {"query": genre["musicbrainz_query"], "fmt": "json", "limit": 100, "offset": off})
        got = (r or {}).get("artists", [])
        out += [{"qid": None, "mbid": a["id"], "genre": genre["key"], "name": a.get("name", ""), "n": 0} for a in got]
        off += 100
        if not got or off >= r.get("count", 0):
            break
    return out


def wished():
    path = DATA / "priority.txt"
    return {norm(l) for l in path.read_text("utf-8").splitlines() if l.strip() and l[0] != "#"} if path.exists() else set()


def load_queue():
    path = DATA / "queue.json"
    q = json.loads(path.read_text("utf-8")) if path.exists() else {"updated": "", "items": []}
    age = (dt.date.fromisoformat(TODAY) - dt.date.fromisoformat(q["updated"])).days if q["updated"] else 999
    if age >= 7 or not q["items"] or "n" not in q["items"][0]:
        items, whole = [], True
        for g in (g for g in CONFIG["genres"] if g.get("auto", True)):      # "auto": false は手で加えるだけ
            wd, ng = attempt(wikidata_candidates, g, default=([], []))
            seen = {c["mbid"] for c in wd + ng}
            found = attempt(musicbrainz_candidates, g, default=None)
            mb = [c for c in found or [] if c["mbid"] not in seen]
            whole = whole and bool(wd) and found is not None
            print(f"候補 {g['label']}: Wikidata {len(wd)} / 見送り {len(ng)} / MusicBrainzのみ {len(mb)}")
            while wd or mb:          # 知名度の低い人から順に。Wikidataに無い人も4組に1組まぜる
                items += wd[:3] + mb[:1]
                wd, mb = wd[3:], mb[1:]
        if items:
            # 片方の取得に失敗した日は、翌日もう一度つくり直す
            q = {"updated": TODAY if whole else (dt.date.fromisoformat(TODAY) - dt.timedelta(days=6)).isoformat(), "items": items}
            path.write_text(json.dumps(q, ensure_ascii=False, separators=(",", ":")), "utf-8")
    first = wished()      # 候補の中にいれば先に載せる
    return sorted(q["items"], key=lambda c: norm(c.get("name")) not in first)


# ---------- 1組ぶんの情報 ----------
WD_LINKS = {"P856": "{}", "P2002": "https://x.com/{}", "P2003": "https://www.instagram.com/{}/",
            "P2397": "https://www.youtube.com/channel/{}", "P7085": "https://www.tiktok.com/@{}",
            "P2013": "https://www.facebook.com/{}", "P3040": "https://soundcloud.com/{}",
            "P1902": "https://open.spotify.com/artist/{}", "P2850": "https://music.apple.com/jp/artist/{}"}


def claims(ent, pid):
    cs = [c for c in ent.get("claims", {}).get(pid, [])
          if c.get("rank") != "deprecated" and "P582" not in c.get("qualifiers", {})
          and c["mainsnak"].get("snaktype") == "value"]
    cs.sort(key=lambda c: c["rank"] != "preferred")
    return [c["mainsnak"]["datavalue"]["value"] for c in cs]


def wikidata_entity(qid):
    r = get("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": qid, "format": "json",
            "props": "labels|claims|sitelinks", "languages": "ja|en", "sitefilter": "jawiki"})
    ent = (r or {}).get("entities", {}).get(qid)
    return ent if ent and "missing" not in ent else None




def wiki_qid(title):
    """日本語版Wikipediaの記事名から、歌手・音楽家・バンドの項目を見つける。同じ名前の別の職業の人は使わない。転送もたどる。"""
    r = get("https://ja.wikipedia.org/w/api.php", {"action": "query", "format": "json", "formatversion": 2, "redirects": 1, "titles": title,
            "prop": "pageprops|extracts", "ppprop": "wikibase_item|disambiguation", "exintro": 1, "explaintext": 1}) or {}
    for p in (r.get("query") or {}).get("pages", []):
        props = p.get("pageprops") or {}
        if p.get("missing") or "disambiguation" in props:
            print(f"  ? Wikipediaに記事がないか、同名の一覧: {title}")
        elif re.search("歌手|シンガー|ミュージシャン|音楽|バンド|ボーカル|ヴォーカル|アイドル", (p.get("extract") or "")[:400]):
            return props.get("wikibase_item")
        else:
            print(f"  ? 歌手の記事ではない: {title} … {(p.get('extract') or '')[:60]}")


def prefecture(qid):
    rows = sparql("SELECT ?l WHERE { wd:%s wdt:P19/wdt:P131* ?p. { ?p wdt:P31 wd:Q50337 } UNION "
                  "{ VALUES ?p { wd:Q1490 } } ?p rdfs:label ?l. FILTER(LANG(?l)='ja') } LIMIT 1" % qid)
    return rows[0]["l"]["value"] if rows else None


def mb_artist(mbid):
    return get(f"https://musicbrainz.org/ws/2/artist/{mbid}", {"inc": "url-rels+aliases", "fmt": "json"})


def mb_release_groups(mbid):
    out, off = [], 0
    while off < 300:
        p = {"artist": mbid, "type": "album|ep|single", "release-group-status": "website-default",
             "limit": 100, "offset": off, "fmt": "json"}
        r = get("https://musicbrainz.org/ws/2/release-group", p)
        if r is None:
            p.pop("release-group-status")
            r = get("https://musicbrainz.org/ws/2/release-group", p) or {}
        got = r.get("release-groups", [])
        out += got
        off += 100
        if not got or off >= r.get("release-group-count", 0):
            break
    return out


def mb_release_links(mbid):
    """作品(release-group)ごとの配信リンク。"""
    out, off = {}, 0
    while off < 300:
        r = get("https://musicbrainz.org/ws/2/release", {"artist": mbid, "inc": "url-rels+release-groups",
                "limit": 100, "offset": off, "fmt": "json"}) or {}
        for rel in r.get("releases", []):
            rg = (rel.get("release-group") or {}).get("id")
            for x in rel.get("relations", []):
                if rg and not x.get("ended") and x.get("type") in ("streaming", "free streaming", "purchase for download"):
                    add_link(out.setdefault(rg, []), x["url"]["resource"])
        off += 100
        if not r.get("releases") or off >= r.get("release-count", 0):
            break
    return out


def itunes_albums(aid):
    r = get("https://itunes.apple.com/lookup", {"id": aid, "entity": "album", "country": "jp", "lang": "ja_jp", "limit": 200})
    return [x for x in (r or {}).get("results", [])
            if x.get("wrapperType") == "collection" and str(x.get("artistId")) == str(aid)]


def picked_albums(ids):
    """別の人の曲も混ざっているページから、本人の作品だけを番号で選んで取る。"""
    r = get("https://itunes.apple.com/lookup", {"id": ",".join(map(str, ids)), "country": "jp", "lang": "ja_jp"})
    return [x for x in (r or {}).get("results", []) if x.get("wrapperType") == "collection"]


def add_works(rel, works):
    """手で確かめた作品を足す。同じ題名があればリンクだけ補う。"""
    for w in works:
        same = [r for r in rel if norm(r["title"]) == norm(w["title"])]
        hit = next((r for r in same if w.get("date") and r["date"] == w["date"]), same[0] if same else None)    # 同じ題名が何度も出ているときは、日付が合うものに
        if not hit:
            hit = {"title": w["title"], "kind": w.get("kind", "Single"), "date": w.get("date", ""), "links": [], **({"songs": w["songs"]} if w.get("songs") else {})}
            rel.append(hit)
        elif w.get("date"):         # 再発売や配信の日付ではなく、最初に出た日にそろえる
            hit["date"] = w["date"]
        for u in w.get("links", []):
            add_link(hit["links"], u)
        hit["links"].sort(key=lambda l: ORDER[l["type"]])
    return sorted(rel, key=lambda r: (r["date"], r["title"]), reverse=True)


def unit_works(rel, units, old):
    """バンドなど、本人の別の名義で出した作品を、名義の名前（by）を付けて足す。取れなければ前の分を残す。"""
    for u in units:
        if not u.get("albums"):
            continue        # 名義のほうにページがあるときは、リンクだけ
        got = merge_releases([], {}, attempt(picked_albums, u["albums"], default=[])) or [r for r in old if r.get("by") == u["name"]]
        rel = rel + [{**r, "by": u["name"]} for r in got]
    return sorted(rel, key=lambda r: (r["date"], r["title"]), reverse=True)


def find_apple(names, works):
    """名前と代表曲の両方が一致する、Apple Musicのアーティスト番号。同名の別人を拾わないための照合。"""
    ids = []
    for name in names:
        r = get("https://itunes.apple.com/search", {"term": name, "entity": "album", "attribute": "artistTerm",
                "country": "jp", "lang": "ja_jp", "limit": 200})
        for x in (r or {}).get("results", []):
            title = norm(re.sub(r"\s+-\s+(Single|EP)$", "", x.get("collectionName", "")))
            if norm(x.get("artistName")) == norm(name) and x["artistId"] not in ids and any(norm(w) in title for w in works):
                ids.append(x["artistId"])
    print(f"  Apple Music照合 {' / '.join(names)}: {ids or '見つからず'}")
    return ids


def spotify_icon(sid):
    """画像そのものは保存せず、Spotifyが埋め込み用に公開しているサムネイルのURLだけ控える。"""
    r = get("https://open.spotify.com/oembed", {"url": f"https://open.spotify.com/artist/{sid}"})
    u = safe_url((r or {}).get("thumbnail_url"))
    return u if u and urlparse(u).hostname.endswith((".scdn.co", ".spotifycdn.com")) else None


def deezer_artist(a):
    """Spotifyの画像が無い人のための控え。同名の別人を避けるため、作品名か発売日の一致も確かめる。
    (番号, 画像URL, {発売日: 日本語の作品名}) を返す。"""
    strip = lambda t: plain_title(re.sub(r"\s+-\s+(Single|EP)$", "", t or ""))
    did = a.get("deezer_id") or next((m.group(1) for l in a["links"] if (m := re.search(r"deezer\.com/(?:\w+/)?artist/(\d+)", l["url"]))), None)
    roma = (a.get("roma") or "").split()
    names = {norm(x) for x in (a["name"], *a.get("aka", []), "".join(roma), "".join(roma[::-1])) if norm(x)}
    found = [get(f"https://api.deezer.com/artist/{did}") or {}] if did else [
        x for x in ((get("https://api.deezer.com/search/artist", {"q": a["name"], "limit": 10}) or {}).get("data") or []) if norm(x.get("name")) in names]
    titles, dates = {norm(r["title"]) for r in a["releases"]}, {r["date"] for r in a["releases"] if len(r["date"]) == 10}
    for x in found:
        if not x.get("id"):
            continue
        albums = (get(f"https://api.deezer.com/artist/{x['id']}/albums", {"limit": 200}) or {}).get("data") or []
        same = sum(norm(strip(y.get("title"))) in titles or y.get("release_date") in dates for y in albums)
        if not did and (not titles or same < min(2, len(titles))):
            continue
        days = [y.get("release_date") for y in albums]
        jp = {y["release_date"]: strip(y["title"]) for y in albums
              if days.count(y.get("release_date")) == 1 and re.search(r"[ぁ-ヶ一-龠]", y.get("title", ""))}
        pic = safe_url(x.get("picture_medium")) or ""
        if len(albums) >= 4 and same < len(albums) * 0.5:
            pic = ""        # 同名の別人の作品が混ざったページは、写真も別人のことがある
        if "/artist//" in pic or not pic or not urlparse(pic).hostname.endswith((".dzcdn.net", ".deezer.com")):
            pic = ""
        return x["id"], pic, jp
    return None


def jp_titles(a, releases):
    """Apple Musicがローマ字で返した作品名を、同じ発売日の日本語名に置き換える。"""
    for r in releases:
        if r["title"].isascii() and r["date"] in a.get("jp_titles", {}) and sum(x["date"] == r["date"] for x in a["releases"] + releases) <= 2:
            r["title"] = a["jp_titles"][r["date"]]
    return releases


def fresh_releases(artists, deadline):
    """全員の新しい作品だけを、50人ずつまとめてApple Musicに聞く。全体の更新を待たずに新作が載る。"""
    who = {}
    for a in artists:
        for i in [apple_id(l["url"]) for l in a["links"] if l["type"] == "apple"] + a.get("apple_ids", []):
            if i:
                who.setdefault(str(i), a)
    ids, new = list(who), 0
    for k in range(0, len(ids), 50):
        if time.monotonic() > deadline:
            break
        r = attempt(get, "https://itunes.apple.com/lookup", {"id": ",".join(ids[k:k + 50]), "entity": "album", "country": "jp",
                    "lang": "ja_jp", "limit": 5, "sort": "recent"}, default={})
        got = {}
        for x in r.get("results", []):
            if x.get("wrapperType") == "collection" and str(x.get("artistId")) in who:
                got.setdefault(str(x["artistId"]), []).append(x)
        for i, xs in got.items():
            a = who[i]
            have = {norm(r["title"]) for r in a["releases"]}
            add = [r for r in jp_titles(a, merge_releases([], {}, xs)) if norm(r["title"]) not in have]
            if add:
                a["releases"] = sorted(a["releases"] + add, key=lambda r: (r["date"], r["title"]), reverse=True)
                save(a)
                new += len(add)
    print(f"新作の確認: {len(ids)}人、追加 {new}作品")


def album_id(r):
    return next((i for l in r["links"] if l["type"] == "apple" and (i := apple_id(l["url"]))), None)


def fill_tracks(artists, deadline, limit=500):
    """アルバムやシングルの収録曲を、20枚ずつまとめてApple Musicに聞く。一度取れたら聞き直さない。"""
    todo = [(i, a) for a in artists for r in a["releases"] if (i := album_id(r)) and i not in a.get("album_names", {})]
    done = 0
    for k in range(0, min(len(todo), limit * 20), 20):
        if time.monotonic() > deadline:
            break
        part, got, name = todo[k:k + 20], {}, {}
        r = attempt(get, "https://itunes.apple.com/lookup", {"id": ",".join(dict.fromkeys(i for i, _ in part)), "entity": "song",
                    "country": "jp", "lang": "ja_jp", "limit": 200})
        if r is None:
            continue
        for x in r.get("results", []):
            if x.get("wrapperType") == "track" and x.get("kind") == "song" and x.get("trackName"):
                got.setdefault(str(x.get("collectionId")), []).append((x.get("discNumber") or 1, x.get("trackNumber") or 0, plain_title(x["trackName"])))
                # 作品として聞くとローマ字なのに、曲として聞くと日本語の作品名が返る
                name[str(x.get("collectionId"))] = plain_title(re.sub(r"\s+-\s+(Single|EP)$", "", x.get("collectionName") or ""))
        for i, a in part:
            a.setdefault("tracks", {})[i] = list(dict.fromkeys(t for _, _, t in sorted(got.get(i, []))))
            a.setdefault("album_names", {})[i] = name.get(i, "") if JA.search(name.get(i, "")) else ""
            done += 1
        for a in {a["id"]: a for _, a in part}.values():
            save(a)
    print(f"収録曲: {done}枚を確認、残り {len(todo) - done}枚")


def add_albums(a, xs):
    """Apple Musicの作品のうち、まだ無いものだけを足す。足した数を返す。"""
    have = {norm(r["title"]): r for r in a["releases"]}
    new = []
    for r in jp_titles(a, merge_releases([], {}, xs)):
        if norm(r["title"]) not in have:
            new.append(r)
        elif not album_id(have[norm(r["title"])]):
            add_link(have[norm(r["title"])]["links"], next(l["url"] for l in r["links"]))
    a["releases"] = sorted(a["releases"] + new, key=lambda r: (r["date"], r["title"]), reverse=True)
    return len(new)


def fill_apple(artists, deadline, limit=60):
    """Apple Musicのページが分からない人を、名前と作品名2つ以上の一致で探し、足りない作品を補う。"""
    old = (dt.date.fromisoformat(TODAY) - dt.timedelta(days=60)).isoformat()
    todo = [a for a in artists if a["releases"] and not a.get("apple_ids") and not a.get("apple_albums") and a.get("apple_tried", "") < old
            and not any(l["type"] == "apple" for l in a["links"])][:limit]
    found = new = 0
    for a in todo:
        if time.monotonic() > deadline:
            break
        titles, hits, fine = {norm(r["title"]) for r in a["releases"] if len(norm(r["title"])) >= 2}, {}, True
        for name in dict.fromkeys([a["name"], *a.get("aka", [])]):
            r = attempt(get, "https://itunes.apple.com/search", {"term": name, "entity": "album", "attribute": "artistTerm", "country": "jp", "lang": "ja_jp", "limit": 200})
            fine = fine and r is not None
            for x in (r or {}).get("results", []):
                t = norm(plain_title(re.sub(r"\s+-\s+(Single|EP)$", "", x.get("collectionName", ""))))
                if norm(x.get("artistName")) == norm(name) and t in titles:
                    hits.setdefault(x["artistId"], set()).add(t)
        if fine:
            a["apple_tried"] = TODAY
        best = max(hits, key=lambda i: len(hits[i]), default=None)
        if best and len(hits[best]) >= min(2, len(titles)) and (len(hits[best]) >= 2 or len(next(iter(hits[best]))) >= 4):
            a["apple_ids"] = [best]
            add_link(a["links"], f"https://music.apple.com/jp/artist/{best}")
            a["links"].sort(key=lambda l: ORDER[l["type"]])
            n = add_albums(a, attempt(itunes_albums, best, default=[]))
            found += 1; new += n
            print(f"  Apple Musicのページが判明: {a['name']}（+{n}作品）")
        save(a)
    if todo:
        print(f"Apple Musicのページ探し: {len(todo)}人中 {found}人、追加 {new}作品")


# 作品や曲に関わった人の役割（MusicBrainzの関係の種類 → 表示名）。並びは表示の順
ROLES = {"lyricist": "作詞", "composer": "作曲", "writer": "作詞・作曲", "arranger": "編曲", "instrument arranger": "編曲", "vocal arranger": "コーラス編曲",
         "producer": "プロデュース", "recording": "録音", "engineer": "エンジニア", "mix": "ミックス", "mastering": "マスタリング",
         "art direction": "アートディレクション", "design": "デザイン", "graphic design": "デザイン", "design/illustration": "デザイン・イラスト",
         "artwork": "アートワーク", "illustration": "イラスト", "photography": "写真", "liner notes": "ライナーノーツ"}


def roles_of(relations, who):
    out = {}
    for x in relations or []:
        p = x.get("artist")
        if p and x.get("type") in ROLES and p.get("name") and p["name"] not in ("[unknown]", "[no artist]"):
            names = out.setdefault(ROLES[x["type"]], [])
            if p["name"] not in names:
                names.append(p["name"]); who[p["name"]] = p["id"]
    return out


def merge_roles(a, b):
    for k, names in b.items():
        a[k] = list(dict.fromkeys([*a.get(k, []), *names]))
    return a


def mb_pages(kind, mbid, inc, pages=3):
    for n in range(pages):
        r = get(f"https://musicbrainz.org/ws/2/{kind}", {"artist": mbid, "inc": inc, "limit": 100, "offset": n * 100, "fmt": "json"})
        yield from (r or {}).get(kind + "s", [])
        if not r or (n + 1) * 100 >= r.get(kind + "-count", 0):
            return


def fill_credits(artists, deadline, limit=60):
    """作詞・作曲・編曲やジャケットのデザイン・写真のクレジットと、参加しているバンドを、MusicBrainzから少しずつ集める。"""
    old = (dt.date.fromisoformat(TODAY) - dt.timedelta(days=90)).isoformat()
    todo = sorted((a for a in artists if a.get("mbid") and a.get("credits_tried", "") < old), key=lambda a: (a.get("credits_tried", ""), -int((a["releases"] or [{"date": "0"}])[0]["date"][:4] or 0)))[:limit]
    done = 0
    for a in todo:
        if time.monotonic() > deadline:
            break
        try:
            who, works, songs = {}, {}, {}
            for r in mb_pages("release", a["mbid"], "artist-rels+release-groups", 2):
                if c := roles_of(r.get("relations"), who):
                    for t in {norm(r.get("title")), norm((r.get("release-group") or {}).get("title"))} - {""}:
                        merge_roles(works.setdefault(t, {}), c)
            for r in mb_pages("recording", a["mbid"], "artist-rels+work-rels+work-level-rels", 3):
                c = roles_of(r.get("relations"), who)
                for x in r.get("relations", []):
                    merge_roles(c, roles_of((x.get("work") or {}).get("relations"), who))
                if c and norm(r.get("title")):
                    merge_roles(songs.setdefault(norm(r["title"]), {}), c)
            me = get(f"https://musicbrainz.org/ws/2/artist/{a['mbid']}", {"inc": "artist-rels", "fmt": "json"}) or {}
            a["bands"] = [{"name": x["artist"]["name"], "mbid": x["artist"]["id"], "member": x.get("direction") != "backward", "ended": bool(x.get("ended"))}
                          for x in me.get("relations", []) if x.get("type") == "member of band" and x.get("artist")]
        except Exception as e:
            print(f"  ! クレジット {a['name']}: {type(e).__name__}: {e}")
            continue
        a["credits"], a["credit_ids"], a["credits_tried"] = {"works": works, "songs": songs}, who, TODAY
        save(a); done += bool(works or songs)
    if todo:
        print(f"クレジット: {len(todo)}人を調べ、{done}人で見つかる")


def mark_passed(artists):
    """亡くなった方に印を付ける（チケット探しの案内を出さず、トップでは今歌っている人を先に出すため）。"""
    ids = {a["qid"]: a for a in artists if a.get("qid") and "passed" not in a}
    for k in range(0, len(ids), 300):
        part = list(ids)[k:k + 300]
        hit = {r["i"]["value"].rsplit("/", 1)[1] for r in sparql("SELECT DISTINCT ?i WHERE { VALUES ?i { %s } ?i wdt:P570 ?d }" % " ".join("wd:" + q for q in part))}
        for q in hit:
            ids[q]["passed"] = True
            save(ids[q])


def fill_icons(artists, deadline, limit=80):
    """画像が無い人と、日本語の作品名が分からない人を調べる。見つからなければ30日おいてからまた調べる。"""
    old = (dt.date.fromisoformat(TODAY) - dt.timedelta(days=30)).isoformat()
    roman = lambda a: (JA.search(a["name"]) or a.get("kana")) and any(is_romaji(r["title"]) for r in fold(json.loads(json.dumps(a["releases"]))))
    todo = [a for a in artists if not a.get("skip_deezer") and a.get("deezer_tried", "") < old and (not a.get("icon") or roman(a))][:limit]
    found = 0
    for a in todo:
        if time.monotonic() > deadline:
            break
        errs = len(errors)
        hit = attempt(deezer_artist, a)
        if not hit and len(errors) > errs:      # 相手が混んでいるだけのときは、調べた印を付けず、次の回でやり直す
            continue
        a.pop("icon_tried", None)
        a["deezer_tried"] = TODAY
        if hit:
            a["deezer_id"], pic, a["jp_titles"] = hit
            found += bool(pic and not a.get("icon"))
            a["icon"] = a.get("icon") or pic
            jp_titles(a, a["releases"])
            add_link(a["links"], f"https://www.deezer.com/artist/{hit[0]}")
            a["links"].sort(key=lambda l: ORDER[l["type"]])
        save(a)
    if todo:
        print(f"画像の控え: {len(todo)}人を確認、{found}人に画像を追加")


def merge_releases(groups, links, apple):
    out = []
    for g in groups:
        out.append({"title": plain_title(g["title"]), "kind": g.get("primary-type") or "Album",
                    "date": g.get("first-release-date") or "", "links": list(links.get(g["id"], []))})
    for a in apple:
        title, kind = a["collectionName"], "Album"
        m = re.search(r"\s+-\s+(Single|EP)$", title)
        if m:
            title, kind = title[:m.start()], m.group(1)
        title = plain_title(title)
        date = (a.get("releaseDate") or "")[:10]
        same = [r for r in out if norm(r["title"]) == norm(title)]
        hit = next((r for r in same if r["kind"] == kind), None)
        if not hit and len(same) == 1 and same[0]["date"][:4] == date[:4]:
            hit = same[0]
        if not hit:
            hit = {"title": title, "kind": kind, "date": date, "links": []}
            out.append(hit)
        if not hit["date"] or (date and date < hit["date"] and len(hit["date"]) >= 4):
            hit["date"] = date
        if not any(l["type"] == "apple" for l in hit["links"]):
            add_link(hit["links"], a["collectionViewUrl"].split("?")[0])
    for r in out:
        r["links"].sort(key=lambda l: ORDER[l["type"]])
    return sorted(out, key=lambda r: (r["date"], r["title"]), reverse=True)


def enrich(a):
    """レコードaを最新の情報で作り直す。取れなかった項目は前の値を残す。"""
    old, links, sub = dict(a), [], list(a.get("submitted_links", []))
    for l in sub:
        add_link(links, l["url"], l["type"])
    ent = wikidata_entity(a["qid"]) if a.get("qid") else None
    if ent:
        a["mbid"] = a.get("mbid") or next(iter(claims(ent, "P434")), None)
        if claims(ent, "P570"):
            a["passed"] = True        # 亡くなった方には、チケット探しの案内を出さない
        lab = ent.get("labels", {})
        a["name"] = (lab.get("ja") or lab.get("en") or {}).get("value") or a.get("name")
        a["roma"] = lab.get("en", {}).get("value") or a.get("roma")
        a["kana"] = next((k for k in claims(ent, "P1814") if kana_fits(k, a["name"], a["roma"])), None) or a.get("kana")
        for pid, tpl in WD_LINKS.items():
            for v in claims(ent, pid)[:2]:
                add_link(links, tpl.format(v), "official" if pid == "P856" else None)
        jw = ent.get("sitelinks", {}).get("jawiki", {}).get("title")
        if jw:
            add_link(links, "https://ja.wikipedia.org/wiki/" + urllib.parse.quote(jw.replace(" ", "_")))
        if not a.get("pref"):
            a["pref"] = attempt(prefecture, a["qid"])
    mb = mb_artist(a["mbid"]) if a.get("mbid") else None
    if mb:
        a["name"] = a.get("name") or mb["name"]
        if not a.get("kana"):
            for al in mb.get("aliases", []):
                if re.fullmatch(r"[ぁ-ゖァ-ヶー・,、\s]+", al.get("sort-name") or ""):
                    a["kana"] = to_hira(al["sort-name"].replace(",", ""))
                    break
        if not a.get("roma") and re.search("[A-Za-z]", mb.get("sort-name", "")):
            a["roma"] = mb["sort-name"].replace(",", "")
        for x in mb.get("relations", []):
            if x.get("ended") or "url" not in x:
                continue
            u, t = x["url"]["resource"], x.get("type")
            if t == "wikidata" and not a.get("qid"):
                a["qid"] = u.rsplit("/", 1)[1]
            elif t not in ("wikidata", "wikipedia", "image", "lyrics", "other databases"):
                add_link(links, u, {"official homepage": "official", "blog": "blog"}.get(t))
    a["name"] = a.get("fixed", {}).get("name") or re.sub(r"\s*[（(](シンガーソングライター|歌手|ミュージシャン|音楽家)[）)]$", "", a.get("name") or "") or None
    if not a.get("name"):
        return None
    if not a.get("kana") and re.fullmatch(r"[ぁ-ゖァ-ヶー・\s]+", a["name"]):
        a["kana"] = to_hira(a["name"]).replace("・", " ")
    a.update(a.get("fixed", {}))       # ご本人の申請を優先する
    if not ent and not mb and not sub and not a.get("works"):
        return old if old.get("links") else None

    groups = attempt(mb_release_groups, a["mbid"], default=[]) if a.get("mbid") else []
    rlinks = attempt(mb_release_links, a["mbid"], default={}) if a.get("mbid") else {}
    aid = next((apple_id(l["url"]) for l in links if l["type"] == "apple" and apple_id(l["url"])), None)
    if not aid and a.get("works"):
        a["apple_ids"] = attempt(find_apple, [a["name"], *a.get("aka", [])], a["works"]) or a.get("apple_ids", [])
        if a["apple_ids"]:
            add_link(links, f"https://music.apple.com/jp/artist/{a['apple_ids'][0]}")
    if not aid and a.get("apple_ids"):
        add_link(links, f"https://music.apple.com/jp/artist/{a['apple_ids'][0]}")
    apple = []
    for i in dict.fromkeys(str(x) for x in [aid, *a.get("apple_ids", [])] if x):
        apple += attempt(itunes_albums, i, default=[])
    if a.get("apple_albums"):
        apple += attempt(picked_albums, a["apple_albums"], default=[])
    rel = merge_releases(groups, rlinks, apple)
    rel = add_works(jp_titles({**a, "releases": []}, rel), a.get("extra_works", []))
    rel = unit_works([r for r in rel if not r.get("by")], a.get("units", []), old.get("releases", []))
    a["releases"] = rel if len(rel) >= len(old.get("releases", [])) * 0.7 else old["releases"]
    sid = next((spotify_id(l["url"]) for l in links if l["type"] == "spotify" and spotify_id(l["url"])), None)
    if sid:
        a["icon"] = attempt(spotify_icon, sid) or a.get("icon")
    if a.get("skip_deezer"):        # 別人の写真が付いていた人
        a.pop("deezer_id", None)
        if "dzcdn" in (a.get("icon") or ""):
            a["icon"] = None
    if a.get("deezer_id"):
        add_link(links, f"https://www.deezer.com/artist/{a['deezer_id']}")
    a["links"] = sorted(links, key=lambda l: ORDER[l["type"]])
    a["updated"] = TODAY
    return a


def save(a):
    ARTISTS.mkdir(parents=True, exist_ok=True)
    (ARTISTS / f"{a['id']:06d}.json").write_text(json.dumps(a, ensure_ascii=False, indent=1) + "\n", "utf-8")


# ---------- 掲載依頼（GitHubのIssueで「掲載OK」ラベルが付いたものだけ） ----------
def gh(method, path, body=None):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}{path}", method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": UA,
                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or "null")


def gh_retry(path):
    for wait in (5, 20, None):
        try:
            return gh("GET", path)
        except urllib.error.HTTPError as e:
            if e.code < 500 or wait is None:
                raise
            time.sleep(wait)


def parse_issue(body):
    f = {}
    for part in re.split(r"(?m)^### ", body or "")[1:]:
        k, _, v = part.partition("\n")
        v = v.strip()
        f[k.strip()] = "" if v == "_No response_" else v
    links = []
    for u in re.findall(r"https?://[^\s<>\"'）)]+", f.get("リンク", "")):
        add_link(links, u, "official")
    kana = f.get("よみがな", "").splitlines()
    return {"name": (f.get("アーティスト名", "").splitlines() or [""])[0][:80],
            "kana": kana[0][:80] if kana else None, "submitted_links": links}


def same_artist(artists, s, page_id=None):
    """申請がどの掲載ページのことか。番号の指定が最優先。同名だけでは決めず、リンクの一致も見る。"""
    if page_id:
        return next((x for x in artists if x["id"] == page_id), None)
    urls = {l["url"].rstrip("/").lower() for l in s["submitted_links"]}
    return next((x for x in artists if norm(x["name"]) == norm(s["name"])
                 and urls & {l["url"].rstrip("/").lower() for l in x["links"]}), None)


def apply_submission(artists, s, next_id, page_id=None, qid=None, extra=None):
    """承認済みの申請を1件反映し、新しく増えたら1を返す。"""
    found = same_artist(artists, s, page_id)
    a = dict(found) if found else {"id": next_id, "added": TODAY, "genres": [CONFIG["genres"][0]["key"]]}
    if qid:
        a["qid"] = qid
    a.update(extra or {})
    links = list(s["submitted_links"])
    for l in a.get("submitted_links", []):      # 前に送られたリンクも残す
        add_link(links, l["url"], l["type"])
    a["submitted_links"] = links
    a["fixed"] = {**a.get("fixed", {}), **{k: s[k] for k in ("name", "kana", "pref") if s.get(k)}}
    a = enrich(a)
    if not a:
        raise RuntimeError("申請の内容を反映できません")
    save(a)
    if found:
        found.clear(); found.update(a)
        return 0
    artists.append(a)
    return 1


def submissions(artists, next_id):
    if not (REPO and os.environ.get("GITHUB_TOKEN")):
        return 0
    n = 0
    for i in gh_retry("/issues?state=open&per_page=20&labels=" + urllib.parse.quote("掲載OK")):
        s = parse_issue(i["body"])
        if not s["name"] or not s["submitted_links"]:
            continue
        n += apply_submission(artists, s, next_id + n)
        gh("POST", f"/issues/{i['number']}/comments", {"body": "掲載しました。ありがとうございます。"})
        gh("PATCH", f"/issues/{i['number']}", {"state": "closed"})
    return n


# ---------- 申請フォーム（スプレッドシートで「掲載OK」にした行の、公開してよい列だけが届く） ----------
def fetch_approved(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
        return list(csv.DictReader(io.StringIO(r.read().decode("utf-8-sig"))))


# 申請フォームの質問の書き出し → ページに出す見出し
VOICE = {"歌い始めた": "歌い始めたきっかけ", "最初に聴いて": "最初に聴いてほしい1曲", "ステージを降り": "ステージを降りると、どんな人？"}


def parse_row(row):
    """見出しは前方一致で読む（フォーム側で補足を書き足しても動くように）。"""
    col = lambda k: next(((v or "").strip() for h, v in row.items() if h and h.strip().startswith(k)), "")
    links = []
    gig, streams = "", []
    for line in col("リンク").splitlines():        # 「グッズ https://…」「ライブ https://…」の頭のひとことで、置き場所を決める
        for head, u in re.findall(r"([^\s:：]*)[\s:：]*(https?://[^\s<>\"'）)、,]+)", line):
            if "配信" in head and safe_url(u):       # 「配信 https://… 毎週水曜21時ごろ」
                kind = classify(u)
                app = LABEL[kind[0]] if kind else "ライブ配信"
                streams.append({"app": app, "url": u, "when": re.sub(r"\s+", " ", line.split(u, 1)[1]).strip(" 　、:：")[:60]})
                add_link(links, u)
            elif re.search("ライブ|チケット|公演", head):
                gig = gig or safe_url(u) or ""
            elif re.search("グッズ|物販|通販|ショップ", head) and safe_url(u) and len([x for x in links if x["type"] == "shop"]) < 2:
                links.append({"type": "shop", "url": u})        # 独自ドメインの通販もあるので、書かれたとおりに扱う
            else:
                add_link(links, u, "official")
    pref = re.search(r"北海道|東京都|京都府|大阪府|[一-龠]{2,3}県", col("出身"))
    page = re.search(r"/artist/(\d+)", col("掲載ページ"))
    return {"name": col("アーティスト名").split("\n")[0][:80], "kana": to_hira(col("よみがな").split("\n")[0])[:80],
            "pref": pref.group(0) if pref else "", "submitted_links": links, "live_page": gig, "streams": streams,
            "voice": [[q, col(k)[:600]] for k, q in VOICE.items() if col(k)]}, col("依頼"), int(page.group(1)) if page else None


def remove(artists, a):
    with (DATA / "blocklist.txt").open("a", encoding="utf-8") as f:
        f.write("".join(f"{x}\n" for x in (f"site:{a['id']}", a.get("qid"), a.get("mbid")) if x))
    (ARTISTS / f"{a['id']:06d}.json").unlink(missing_ok=True)
    artists.remove(a)


def form_submissions(artists, next_id):
    url = CONFIG.get("approved_csv")
    if not url:
        return 0
    path = DATA / "form_done.json"      # 反映済みの行（中身ではなくハッシュだけを残す）
    done = json.loads(path.read_text("utf-8")) if path.exists() else []
    n = 0
    for row in fetch_approved(url):
        mark = hashlib.sha256(json.dumps(row, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
        s, kind, page_id = parse_row(row)
        if mark in done or not s["name"]:
            continue
        try:
            if "削除" in kind:
                a = same_artist(artists, s, page_id)
                if not a:
                    print("  ! 削除依頼の対象ページが見つかりません")
                    continue
                remove(artists, a)
            elif s["submitted_links"] or s["live_page"] or page_id:
                if page_id and not same_artist(artists, s, page_id):
                    print("  ! 修正依頼の対象ページが見つかりません")
                    continue
                n += apply_submission(artists, s, next_id + n, page_id, extra={k: s[k] for k in ("voice", "live_page", "streams") if s[k]})
            else:
                continue
        except Exception as e:
            print(f"  ! 申請の反映: {type(e).__name__}: {e}")      # 次回もう一度ためす
            continue
        done.append(mark)
        path.write_text(json.dumps(done), "utf-8")
    print(f"フォームからの申請: 新規 {n}")
    return n


def manual_entries(artists, next_id):
    """data/manual.json: 管理人が本人の公式リンクを確かめて加えた人。"""
    path, log = DATA / "manual.json", DATA / "manual_done.json"
    done = json.loads(log.read_text("utf-8")) if log.exists() else []
    n = 0
    for e in json.loads(path.read_text("utf-8")) if path.exists() else []:
        mark = hashlib.sha256(json.dumps(e, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
        if mark in done:
            continue
        s = {"name": e["name"], "kana": e.get("kana"), "pref": e.get("pref"), "submitted_links": []}
        if e.get("wiki") and not e.get("qid"):
            e["qid"] = attempt(wiki_qid, e["wiki"])
            if not e["qid"] and not e.get("links"):
                print(f"  ! 歌手の記事が見つからない: {e['wiki']}")
                continue
        for u in e.get("links", []):
            add_link(s["submitted_links"], u, "official")
        s["submitted_links"] += [{"type": "shop", "url": u} for u in e.get("shops", []) if safe_url(u)]
        page_id = e.get("id") or next((x["id"] for x in artists if e.get("qid") and x.get("qid") == e["qid"]), None)
        same = [x["id"] for x in artists if norm(x["name"]) == norm(e["name"])]
        if not page_id and len(same) == 1 and not e.get("another"):     # すでに載っている人のページを二重に作らない。同姓同名の別人なら "another": true
            page_id = same[0]
        try:
            n += apply_submission(artists, s, next_id + n, page_id, e.get("qid"),
                                  {k: e[k] for k in ("aka", "works", "apple_ids", "apple_albums", "extra_works", "genres", "units", "skip_works", "ended", "skip_deezer") if e.get(k)})
        except Exception as x:
            print(f"  ! 手動の追加: {type(x).__name__}: {x}")
            continue
        done.append(mark)
        log.write_text(json.dumps(done), "utf-8")
    return n


def write_checklist(artists):
    """まとめページはあるのに主要リンクが足りない人の一覧。人が開いて確かめ、掲載フォームから補う。"""
    rows = []
    for a in artists:
        have = {l["type"] for l in a["links"]}
        hubs = [l["url"] for l in a["links"] if GROUP[l["type"]] == "リンクまとめ"]
        lack = [LABEL[k] for k in ("official", "x", "instagram", "youtube", "spotify", "apple") if k not in have]
        if hubs and lack:
            rows.append(f"- {a['name']}（{a['id']}）: {' '.join(hubs)} — 未登録: {'、'.join(lack)}")
    (DATA / "check.md").write_text("# 手で確かめるとリンクを補える人\n\n" + ("\n".join(rows) or "いまは居ません。") + "\n", "utf-8")


def video_titles():
    """people.json の related（関連する動画）の題名とチャンネル名を、YouTubeの oEmbed で控える。APIキー不要。"""
    src = DATA / "people.json"
    if not src.exists():
        return
    people = json.loads(src.read_text("utf-8"))
    path = DATA / "video_titles.json"
    known = json.loads(path.read_text("utf-8")) if path.exists() else {}
    for p in people.values():
        for v in [*p.get("related", []), *({"id": m[1]} for x in p.get("only", []) if not x.get("title") and (m := re.search(r"(?:v=|youtu\.be/)([\w-]{11})", x.get("url", ""))))]:
            i = v.get("id", "")
            if re.fullmatch(r"[\w-]{11}", i) and i not in known:
                r = get("https://www.youtube.com/oembed", {"url": f"https://www.youtube.com/watch?v={i}", "format": "json"})
                if r and r.get("title"):
                    known[i] = {"title": r["title"], "author": r.get("author_name", "")}
    path.write_text(json.dumps(known, ensure_ascii=False, indent=1) + "\n", "utf-8")


def birthdays():
    """Wikidataの生年月日（P569、日まで分かるもの、人のみ）から誕生日の「月-日」だけを控える。年は持たない。"""
    path = DATA / "birthdays.json"
    known = json.loads(path.read_text("utf-8")) if path.exists() else {}
    arts = [json.loads(f.read_text("utf-8")) for f in ARTISTS.glob("*.json")]
    todo = [(a["id"], a["qid"]) for a in arts if a.get("qid") and str(a["id"]) not in known]
    for k in range(0, len(todo), 50):
        part = todo[k:k + 50]
        r = get("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": "|".join(q for _, q in part), "props": "claims", "format": "json"})
        for i, q in part:
            c = ((r or {}).get("entities") or {}).get(q, {}).get("claims", {})
            human = any(x.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id") == "Q5" for x in c.get("P31", []))
            day = ""
            for x in c.get("P569", []):
                v = x.get("mainsnak", {}).get("datavalue", {}).get("value", {})
                if v.get("precision") == 11 and (m := re.match(r"[+-]\d+-(\d\d)-(\d\d)", v.get("time", ""))):
                    day = f"{m[1]}-{m[2]}"; break
            known[str(i)] = day if human else ""
    path.write_text(json.dumps(known, ensure_ascii=False, indent=0, sort_keys=True) + "\n", "utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", type=int, default=CONFIG["new_per_day"])
    ap.add_argument("--refresh", type=int, default=CONFIG["refresh_per_day"])
    o = ap.parse_args()
    deadline = time.monotonic() + CONFIG["max_minutes"] * 60
    artists = load_artists()
    blocked = {l.split("#")[0].strip() for l in (DATA / "blocklist.txt").read_text("utf-8").splitlines()} - {""}
    gone = [int(b[5:]) for b in blocked if re.fullmatch(r"site:\d+", b)]      # 消したページの番号は使い回さない
    nid = max([a["id"] for a in artists] + gone, default=0) + 1
    attempt(submissions, artists, nid, default=0)
    attempt(form_submissions, artists, max([a["id"] for a in artists] + [nid - 1]) + 1, default=0)
    attempt(manual_entries, artists, max([a["id"] for a in artists] + [nid - 1]) + 1, default=0)
    attempt(video_titles, default=None)
    attempt(birthdays, default=None)
    nid = max([a["id"] for a in artists] + [nid - 1]) + 1
    blocked = {l.split("#")[0].strip() for l in (DATA / "blocklist.txt").read_text("utf-8").splitlines()} - {""}
    qids, mbids = {a.get("qid") for a in artists} - {None}, {a.get("mbid") for a in artists} - {None}
    skip_path = DATA / "skipped.json"     # リンクも作品も無かった候補。毎日調べ直さない
    skipped = set(json.loads(skip_path.read_text("utf-8"))) if skip_path.exists() else set()
    # 大御所や亡くなった方も載せるが、今の人が埋もれないよう、1日の追加の3分の1まで。あふれた人は later に控え、翌日以降に先に載せる
    later_path, first = DATA / "later.json", wished()
    later = json.loads(later_path.read_text("utf-8")) if later_path.exists() else []
    recent, past, quota = f"{int(TODAY[:4]) - 3}{TODAY[4:]}", 0, (o.new + 2) // 3
    queue = load_queue()
    waiting = [c for c in queue if (c["qid"] or c["mbid"]) in later and norm(c.get("name")) not in first][:quota]
    head = [c for c in queue if norm(c.get("name")) in first]
    added = fails = 0
    byhand = {norm(a["name"]) for a in artists if not a.get("qid") and not a.get("mbid")}     # 手で足した人を、もう一度足さない
    for c in head + waiting + queue:
        if added >= o.new or fails >= 5 or time.monotonic() > deadline - CONFIG["max_minutes"] * 24:
            break
        key = c["qid"] or c["mbid"]
        if key in later and past >= quota and norm(c.get("name")) not in first:
            continue
        if norm(c.get("name")) in byhand or {c["qid"], c["mbid"]} & (blocked | skipped) or c["qid"] in qids or c["mbid"] in mbids:
            continue
        a = {"id": nid, "name": None, "kana": None, "roma": None, "genres": [c["genre"]],
             "pref": None, "qid": c["qid"], "mbid": c["mbid"], "added": TODAY}
        try:
            a = enrich(a)
        except Exception as e:
            print(f"  ! {key}: {type(e).__name__}: {e}")
            fails += 1
            continue
        fails = 0
        dup = a and ((a.get("qid") in qids) or (a.get("mbid") in mbids) or {a.get("qid"), a.get("mbid")} & blocked)
        useful = a and ([l for l in shown(a["links"]) if l["type"] != "wikipedia"] or a["releases"])
        unknown = not (a and a["releases"]) and norm(c.get("name")) not in wished()      # 作品が1つも確かめられない人は見送る
        if dup or not useful or unknown:
            skipped.add(key)
            continue
        veteran = a.get("passed") or max((r["date"] for r in a["releases"]), default="") < recent
        if veteran and norm(c.get("name")) not in first:
            if past >= quota:
                later.append(key)
                continue
            past += 1
        later = [k for k in later if k != key]
        save(a)
        artists.append(a)
        qids.add(a.get("qid")); mbids.add(a.get("mbid"))
        qids.discard(None); mbids.discard(None)
        nid += 1; added += 1
        print(f"+ {a['id']} {a['name']}（リンク{len(a['links'])} / 作品{len(a['releases'])}）")
    refreshed = 0
    for a in sorted((x for x in artists if x["updated"] < TODAY), key=lambda x: x["updated"])[:o.refresh]:
        if time.monotonic() > deadline:
            break
        r = attempt(enrich, a)
        if r:
            save(r); refreshed += 1
    attempt(fresh_releases, artists, deadline)
    attempt(fill_apple, artists, deadline)
    attempt(fill_tracks, artists, deadline)
    attempt(mark_passed, artists)
    attempt(fill_credits, artists, deadline, 60 if o.new else 5)      # 手で足したときの更新は早く終わらせる
    fill_icons(artists, deadline)
    write_checklist(load_artists())
    skip_path.write_text(json.dumps(sorted(skipped)), "utf-8")
    later_path.write_text(json.dumps(list(dict.fromkeys(later))), "utf-8")
    print(f"完了: 追加 {added} / 更新 {refreshed} / 合計 {len(artists)} / 通信エラー {len(errors)}")
    if o.new and added == refreshed == 0 and errors:
        sys.exit("1件も取得できませんでした: " + ", ".join(sorted(set(errors))))      # 日付を進めないので、次の枠でやり直す
    st = DATA / "status.json"
    daily = TODAY if o.new else (json.loads(st.read_text("utf-8")).get("daily", "") if st.exists() else "")     # 新しい人の追加まで済んだ日
    st.write_text(json.dumps({"date": TODAY, "daily": daily, "added": added, "refreshed": refreshed,
        "total": len(artists), "errors": len(errors)}, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
