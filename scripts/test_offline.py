"""通信なしの動作確認。架空のアーティストで収集から書き出しの手前までを通す。"""
import json, sys, tempfile
from pathlib import Path
import common, collect as c

WD = {"labels": {"ja": {"value": "見本 うた子"}, "en": {"value": "Utako Mihon"}}, "sitelinks": {},
      "claims": {p: [{"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": v}}}] for p, v in {
          "P1814": "みほん うたこ", "P856": "https://example.com/", "P2002": "mihon", "P434": "mb-1", "P2850": "123456789",
          "P2397": "UC" + "a" * 22, "P1902": "A" * 22}.items()}}
MB = {"name": "見本 うた子", "relations": [
    {"type": "social network", "url": {"resource": "https://twitter.com/mihon"}},
    {"type": "social network", "url": {"resource": "https://lit.link/mihon"}},
    {"type": "official homepage", "ended": True, "url": {"resource": "https://old.example.com/"}}]}


def fake(url, params=None, headers=None):
    p = params or {}
    if "sparql" in url:
        if "P570" in p["query"]:
            return {"results": {"bindings": [{"i": {"value": "http://www.wikidata.org/entity/Q1"}}]}}
        if "P131" in p["query"]:
            return {"results": {"bindings": [{"l": {"value": "長野県"}}]}}
        e = lambda q, t: {"item": {"value": "http://www.wikidata.org/entity/" + q}, "title": {"value": t}}
        return {"results": {"bindings": [e("Q1", "見本うた子"), e("Q2", "女優見本")]}}
    if "extracts" in str(p):
        return {"query": {"pages": [{"title": "見本うた子", "extract": "見本 うた子（みほん うたこ、1990年 - ）は、日本のシンガー・ソングライター、俳優。長野県出身。"},
                                    {"title": "女優見本", "extract": "女優見本（じょゆう）は、日本の女優、歌手、モデル、シンガーソングライター。"}]}}
    if "wbgetentities" in str(p):
        return {"entities": {"Q1": WD}}
    if url.endswith("/ws/2/artist"):
        return {"count": 0, "artists": []}
    if "/ws/2/artist/" in url:
        return {"relations": [{"type": "member of band", "direction": "forward", "ended": True, "artist": {"name": "見本バンド", "id": "mb-b"}}]} if p.get("inc") == "artist-rels" else MB
    if url.endswith("/recording"):
        who = lambda n: {"name": n, "id": "id-" + n}
        return {"recording-count": 1, "recordings": [{"title": "夜明けの歌", "relations": [{"type": "arranger", "artist": who("編曲 太郎")},
            {"type": "performance", "work": {"relations": [{"type": "lyricist", "artist": who("見本 うた子")}, {"type": "composer", "artist": who("見本 うた子")}]}}]}]}
    if url.endswith("/release") and "artist-rels" in p["inc"]:
        return {"release-count": 1, "releases": [{"title": "夜明けの歌", "relations": [{"type": "photography", "artist": {"name": "写真 花子", "id": "id-p"}}]}]}
    if url.endswith("release-group"):
        return {"release-group-count": 1, "release-groups": [{"id": "g1", "title": "夜明けの歌", "primary-type": "Single", "first-release-date": "2021-04-01"}]}
    if url.endswith("/release"):
        return {"release-count": 1, "releases": [{"release-group": {"id": "g1"}, "relations": [
            {"type": "free streaming", "url": {"resource": "https://linkco.re/abc"}}]}]}
    if "itunes" in url and "/search" in url:
        hit = lambda i, n, t: {"artistId": i, "artistName": n, "collectionName": t}
        return {"results": [hit(1, "手動 花", "別人の歌"), hit(123456789, "手動 花", "はじめの一枚 - Single"), hit(3, "他人", "はじめの一枚")] if p["term"] == "手動 花" else []}
    if "itunes" in url and p.get("entity") == "song":
        so = lambda n, t: {"wrapperType": "track", "kind": "song", "collectionId": 987654321, "trackNumber": n, "trackName": t, "collectionName": "夜明けの歌 - Single"}
        return {"results": [so(2, "ユメの列車"), so(1, "夜明けの歌")]}
    if "itunes" in url:
        al = lambda t, d: {"wrapperType": "collection", "artistId": 123456789, "collectionName": t, "releaseDate": d,
                           "collectionViewUrl": "https://music.apple.com/jp/album/x/987654321?uo=4"}
        return {"results": [al("夜明けの歌 - Song of Dawn - Single", "2021-04-02T07:00:00Z"), al("はじめの一枚", "2023-01-01T08:00:00Z")]}
    if "oembed" in url:
        return {"thumbnail_url": "https://i.scdn.co/image/abc"}
    if "deezer" in url:
        pic = lambda h: f"https://cdn-images.dzcdn.net/images/artist/{h}/250x250-000000-80-0-0.jpg"
        if "/search/" in url:
            return {"data": [{"id": 7, "name": p["q"], "picture_medium": pic("wrong")}, {"id": 8, "name": p["q"], "picture_medium": pic("right")}]}
        return {"data": [{"title": "夜明けの歌", "release_date": "2021-04-02"}, {"title": "はじめの一枚", "release_date": "2023-01-01"}] if "/8/" in url else [{"title": "別の人の歌", "release_date": "1999-01-01"}]}
    raise AssertionError(url)


c.get = fake
c.CONFIG["approved_csv"] = ""      # 本物の申請は読みに行かない
with tempfile.TemporaryDirectory() as t:
    c.DATA = Path(t); c.ARTISTS = c.DATA / "artists"; c.REPO = ""
    c.ARTISTS.mkdir(); (c.DATA / "blocklist.txt").write_text("")
    c.load_artists = lambda: [c.json.loads(p.read_text("utf-8")) for p in c.ARTISTS.glob("*.json")]
    sys.argv = ["collect.py", "--new", "5"]
    c.main(); c.main()      # 2回目で重複しないこと
    (a,) = c.load_artists()
    types = [l["type"] for l in a["links"]]
    assert types == ["official", "litlink", "x", "youtube", "spotify", "apple"], types
    assert "litlink" not in [l["type"] for l in common.shown(a["links"])]
    assert "lit.link/mihon — 未登録: Instagram" in (c.DATA / "check.md").read_text("utf-8")
    assert a["tracks"]["987654321"] == ["夜明けの歌", "ユメの列車"] and a["album_names"]["987654321"] == "夜明けの歌", a.get("tracks")
    assert a["passed"] and a["bands"] == [{"name": "見本バンド", "mbid": "mb-b", "member": True, "ended": True}], a.get("bands")
    import export as x
    assert x.credits(a, a["releases"][1], {"1": {"夜明けの歌": {"スペシャルサンクス": "駅前のみなさん"}}}) == {
        "c": [["編曲", ["編曲 太郎"]], ["写真", ["写真 花子"]], ["スペシャルサンクス", ["駅前のみなさん"]]], "sc": [[["作詞・作曲", ["見本 うた子"]], ["編曲", ["編曲 太郎"]]], []]}, x.credits(a, a["releases"][1], {})
    assert a["pref"] == "長野県" and a["icon"].endswith("abc")
    assert [(r["title"], r["date"], [l["type"] for l in r["links"]]) for r in a["releases"]] == [
        ("はじめの一枚", "2023-01-01", ["apple"]), ("夜明けの歌", "2021-04-01", ["linkcore", "apple"])], a["releases"]

    # 申請フォーム: 新規、同じ行の再取り込み、修正、削除
    row = lambda **k: {"依頼の種類": "新しく載せたい", "アーティスト名（必須）": "", "よみがな": "", "出身の都道府県": "", "リンク": "", "掲載ページのURL": "", **k}
    rows = [row(**{"アーティスト名（必須）": "路上 歌", "よみがな": "ロジョウ ウタ", "出身の都道府県": "三重県", "リンク": "https://x.com/rojo\nhttps://lit.link/rojo\nグッズ https://rojo.example/shop\nhttps://rojo.base.shop/\nライブ：https://rojo.example/live\n配信 https://www.showroom-live.com/r/rojo 毎週水曜21時ごろ", "歌い始めたきっかけは？": "駅前で聴いた歌", "ステージを降りると、どんな人？": ""})]
    c.CONFIG["approved_csv"] = "x"; c.fetch_approved = lambda url: rows
    c.main(); c.main()
    b = [x for x in c.load_artists() if x["id"] == 2]
    assert len(c.load_artists()) == 2 and b[0]["name"] == "路上 歌" and b[0]["kana"] == "ろじょう うた" and b[0]["pref"] == "三重県" and b[0]["live_page"] == "https://rojo.example/live" and b[0]["streams"] == [{"app": "SHOWROOM", "url": "https://www.showroom-live.com/r/rojo", "when": "毎週水曜21時ごろ"}] and "showroom" in [l["type"] for l in b[0]["links"]] and [l["url"] for l in b[0]["links"] if l["type"] == "shop"] == ["https://rojo.example/shop", "https://rojo.base.shop/"] and b[0]["voice"] == [["歌い始めたきっかけ", "駅前で聴いた歌"]], b
    rows.append(row(**{"依頼の種類": "掲載内容を直したい", "アーティスト名（必須）": "見本 うた子", "よみがな": "みほん うたよ", "掲載ページのURL": "https://artist-zukan.github.io/artist/1/"}))
    c.main()
    assert next(x for x in c.load_artists() if x["id"] == 1)["kana"] == "みほん うたよ"
    rows.append(row(**{"依頼の種類": "掲載を削除したい", "アーティスト名（必須）": "路上 歌", "掲載ページのURL": "https://artist-zukan.github.io/artist/2/"}))
    rows.append(row(**{"アーティスト名（必須）": "次の人", "リンク": "https://x.com/next"}))
    c.main()
    assert sorted(x["id"] for x in c.load_artists()) == [1, 3], "消した番号を使い回さない"
    (c.DATA / "manual.json").write_text(c.json.dumps([{"name": "手動 花", "kana": "しゅどう はな", "aka": ["旧 花"], "works": ["はじめの一枚"], "links": ["https://x.com/hana"]}], ensure_ascii=False), "utf-8")
    c.main(); c.main()
    assert [x["name"] for x in sorted(c.load_artists(), key=lambda x: x["id"])] == ["見本 うた子", "次の人", "手動 花"]
    h = next(x for x in c.load_artists() if x["name"] == "手動 花")
    assert h["apple_ids"] == [123456789] and len(h["releases"]) == 2 and h["aka"] == ["旧 花"], h
    assert h["icon"].endswith("right/250x250-000000-80-0-0.jpg") and h["deezer_id"] == 8, h
    n = next(x for x in c.load_artists() if x["name"] == "次の人")
    assert not n.get("icon"), "作品が無い人は照合できないので画像を付けない"
    z = {"jp_titles": {"2023-01-01": "はじめの一枚"}, "releases": []}
    assert c.jp_titles(z, [{"title": "Hajime no Ichimai", "date": "2023-01-01"}])[0]["title"] == "はじめの一枚"
    assert "新作の確認" and c.fresh_releases([h], c.time.monotonic() + 9) is None and len(h["releases"]) == 2, h["releases"]
    (c.DATA / "priority.txt").write_text("後の人\n", "utf-8")
    (c.DATA / "queue.json").write_text(c.json.dumps({"updated": c.TODAY, "items": [{"qid": "Q8", "mbid": None, "genre": "ssw", "n": 1, "name": "先の人"}, {"qid": "Q9", "mbid": None, "genre": "ssw", "n": 2, "name": "後の人"}]}), "utf-8")
    assert [x["qid"] for x in c.load_queue()] == ["Q9", "Q8"]
c.picked_albums = lambda ids: [{"collectionName": "青い歌 - Single", "releaseDate": "2024-09-25", "collectionViewUrl": "https://music.apple.com/jp/album/x/55"}]
u = c.unit_works([{"title": "ひとりの歌", "date": "2025-01-01", "links": []}], [{"name": "見本バンド", "albums": [55]}], [])
assert [(r["title"], r.get("by")) for r in u] == [("ひとりの歌", None), ("青い歌", "見本バンド")], u
c.picked_albums = lambda ids: []
assert [r["title"] for r in c.unit_works([], [{"name": "見本バンド", "albums": [55]}], u)] == ["青い歌"], "取れない日は前の分を残す"
assert [common.row_of(x) for x in ("みほん", "ヴィ", "Goto", "Éric", "椎名")] == ["ま", "あ", "か", "あ", "他"]
assert common.classify("javascript:alert(1)", "official") is None
assert c.is_genre("見本は、日本のシンガーソングライター、俳優。", "シンガーソングライター") and c.is_genre("見本は、日本の歌手、シンガーソングライター。", "シンガーソングライター")
assert not c.is_genre("見本は、日本の俳優、シンガーソングライター。", "シンガーソングライター") and not c.is_genre("見本は、日本の実業家、元シンガーソングライター。", "シンガーソングライター")
assert not c.is_genre("見本はアメリカ合衆国のシンガーソングライター。", "シンガーソングライター")
for k, n, r, want in [("まつもと ひでと", "Hide", "Hide", 0), ("いしはら たかまさ", "MIYAVI", "Miyavi", 0), ("てらだ みつお", "つんく♂", "Tsunku", 0),
                      ("がくと", "GACKT", "GACKT", 1), ("くらもち ゆき", "YUKI", "Yuki Isoya", 0), ("ゆき", "YUKI", "Yuki Isoya", 1), ("よねづ けんし", "米津玄師", "Kenshi Yonezu", 1), ("しいな りんご", "椎名林檎", "Ringo Sheena", 1),
                      ("つちや アンナ", "土屋アンナ", "Anna Tsuchiya", 1), ("あい", "AI", "Ai", 1), ("おおつか あい", "大塚愛", "Ai Otsuka", 1)]:
    assert common.kana_fits(k, n, r) == bool(want), (k, n)
s = c.parse_issue("### アーティスト名\n\n見本\n\n### よみがな\n\n_No response_\n\n### リンク\n\nhttps://lit.link/a\nhttps://a.example/")
assert s["name"] == "見本" and s["kana"] is None and [l["type"] for l in s["submitted_links"]] == ["litlink", "official"], s
w = c.add_works([{"title": "ある曲", "date": "2020-01-01", "kind": "Single", "links": []}], [{"title": "昔の曲", "date": "2018-06", "links": ["https://open.spotify.com/album/6kwV2EcnjRceVUUFL98Zxt", "https://www.youtube.com/watch?v=EHc1RZ2eH0M"]}])
assert [x["title"] for x in w] == ["ある曲", "昔の曲"] and len(w[1]["links"]) == 2, w
import titles
assert titles.from_names([{"title": "Palette"}, {"title": "Best"}], lambda r: {"Palette": "パレット"}.get(r["title"]))[0]["title"] == "パレット"
U = lambda t, d, l, k="Single": {"title": t, "date": d, "kind": k, "links": [{"type": l, "url": "https://a.example/" + l}]}
got = titles.unite([U("風", "2020-01-01", "apple"), U("風", "2020-01-09", "spotify"), U("風", "2024-01-01", "apple")])
assert [(x["date"], len(x["links"])) for x in got] == [("2024-01-01", 1), ("2020-01-01", 2)], got
R = lambda t, d="2020-01-01", l="apple": {"title": t, "date": d, "kind": "Single", "links": [{"type": l, "url": "https://a.example/" + l}]}
got = titles.fold([R("Himawari No Yakusoku"), R("ひまわりの約束", l="spotify"), R("Rain"), R("雨のち晴れ", "2020-01-02"), R("Live Vol. 1", "2020-01-03"), R("ライブ vol.2", "2020-01-03")])
assert [x["title"] for x in got] == ["ひまわりの約束", "Rain", "雨のち晴れ", "Live Vol. 1", "ライブ vol.2"] and len(got[0]["links"]) == 2, got
assert [x["title"] for x in titles.rename([R("Ai?Fuon")], {"AI?FUON": "愛?不穏"})] == ["愛?不穏"]
print("テストOK")

# 会場の住所やサイトがまだ無い予定のお知らせ(失敗にはしない)。公式サイトで確かめて data/live.json に足す
_ev = [e for x in json.loads((Path(__file__).resolve().parent.parent / "data/live.json").read_text()).values() for e in x.get("events", []) if e.get("venue")]
_ok = {e["venue"] for e in _ev if e.get("address")}
if _no := sorted({e["venue"] for e in _ev} - _ok):
    print("お知らせ：住所（address）と公式サイト（venue_url）を調べて足してほしい会場:", "、".join(_no))
