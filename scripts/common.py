"""共通処理: 設定、リンクの分類、読みの行分け。"""
import json, re, unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ARTISTS = DATA / "artists"
CONFIG = json.loads((ROOT / "config.json").read_text("utf-8"))

# key, 表示名, グループ, ドメイン
PLATFORMS = [
    ("official", "公式サイト", "公式", None),
    ("blog", "ブログ", "公式", None),
    ("note", "note", "公式", r"(^|\.)note\.com$"),
    ("ameblo", "アメブロ", "公式", r"(^|\.)ameblo\.jp$"),
    ("fanclub", "ファンクラブ", "公式", r"(^|\.)(fanicon\.net|bitfan\.id)$"),
    ("litlink", "リットリンク", "リンクまとめ", r"(^|\.)lit\.link$"),
    ("linktree", "Linktree", "リンクまとめ", r"(^|\.)linktr\.ee$"),
    ("linkcore", "LinkCore", "リンクまとめ", r"(^|\.)linkco\.re$"),
    ("linkfire", "lnk.to", "リンクまとめ", r"(^|\.)lnk\.to$"),
    ("x", "X", "SNS", r"(^|\.)(x|twitter)\.com$"),
    ("instagram", "Instagram", "SNS", r"(^|\.)instagram\.com$"),
    ("tiktok", "TikTok", "SNS", r"(^|\.)tiktok\.com$"),
    ("threads", "Threads", "SNS", r"(^|\.)threads\.(net|com)$"),
    ("facebook", "Facebook", "SNS", r"(^|\.)facebook\.com$"),
    ("youtube", "YouTube", "動画", r"(^|\.)youtube\.com$"),
    ("niconico", "ニコニコ", "動画", r"(^|\.)nicovideo\.jp$"),
    ("twitch", "Twitch", "動画", r"(^|\.)twitch\.tv$"),
    ("spotify", "Spotify", "サブスク", r"^open\.spotify\.com$"),
    ("apple", "Apple Music", "サブスク", r"^(music|itunes)\.apple\.com$"),
    ("ytmusic", "YouTube Music", "サブスク", r"^music\.youtube\.com$"),
    ("amazon", "Amazon Music", "サブスク", r"^music\.amazon\."),
    ("line", "LINE MUSIC", "サブスク", r"^(music\.line\.me|lin\.ee)$"),
    ("awa", "AWA", "サブスク", r"(^|\.)awa\.fm$"),
    ("recochoku", "レコチョク", "サブスク", r"(^|\.)recochoku\.jp$"),
    ("mora", "mora", "サブスク", r"(^|\.)mora\.jp$"),
    ("deezer", "Deezer", "サブスク", r"(^|\.)deezer\.com$"),
    ("tidal", "TIDAL", "サブスク", r"(^|\.)tidal\.com$"),
    ("soundcloud", "SoundCloud", "サブスク", r"(^|\.)soundcloud\.com$"),
    ("bandcamp", "Bandcamp", "サブスク", r"(^|\.)bandcamp\.com$"),
    ("eggs", "Eggs", "サブスク", r"(^|\.)eggs\.mu$"),
    ("wikipedia", "Wikipedia", "資料", r"^ja\.wikipedia\.org$"),
]
LABEL = {k: l for k, l, _, _ in PLATFORMS}
GROUP = {k: g for k, _, g, _ in PLATFORMS}
ORDER = {k: i for i, (k, *_ ) in enumerate(PLATFORMS)}
GROUP_ORDER = ["公式", "SNS", "動画", "サブスク", "資料"]


def shown(links):
    """サイトに載せるリンク。リットリンクやLinkCoreなどのまとめサービスは控えるだけで載せない。"""
    return [l for l in links if GROUP[l["type"]] != "リンクまとめ"]


def safe_url(u):
    u = (u or "").strip()
    try:
        p = urlparse(u)
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.hostname or re.search(r"[\s<>\"']", u):
        return None
    return u


def classify(url, default=None):
    """URLを (プラットフォーム, 正規化URL) にする。不明なドメインはdefault、無ければNone。"""
    url = safe_url(url)
    if not url:
        return None
    p = urlparse(url)
    host = p.hostname.lower()
    # music.youtube.com は youtube.com より先に判定する
    if host == "music.youtube.com":
        return "ytmusic", url
    for key, _, _, pat in PLATFORMS:
        if pat and re.search(pat, host):
            if key == "x":
                url = re.sub(r"^https?://(www\.|mobile\.)?(twitter|x)\.com", "https://x.com", url)
            elif key == "apple":
                aid = apple_id(url)
                if aid and "/artist/" in url:
                    url = f"https://music.apple.com/jp/artist/{aid}"
            elif key == "instagram":
                url = re.sub(r"^https?://(www\.)?instagram\.com", "https://www.instagram.com", url)
            return key, url.split("?")[0] if key in ("x", "instagram", "tiktok", "spotify") else url
    return (default, url) if default else None


def apple_id(url):
    m = re.search(r"/(?:id)?(\d{5,})(?:[/?#]|$)", url or "")
    return m.group(1) if m else None


def spotify_id(url):
    m = re.search(r"open\.spotify\.com/(?:intl-\w+/)?artist/([A-Za-z0-9]{22})", url or "")
    return m.group(1) if m else None


def youtube_channel(url):
    m = re.search(r"youtube\.com/channel/(UC[\w-]{22})", url or "")
    return m.group(1) if m else None


def add_link(links, url, default=None):
    c = classify(url, default)
    if not c or re.search(r"(^|\.)(lineblog\.me|plus\.google\.com|vine\.co|ustream\.tv)$", urlparse(url).hostname.lower()):
        return      # 分類できないもの、終了したサービス
    key, u = c
    canon = lambda s: re.sub(r"^https?://(www\.)?", "", s).rstrip("/").lower()
    if any(canon(x["url"]) == canon(u) for x in links):
        return
    if sum(x["type"] == key for x in links) >= (2 if key in ("official", "x", "instagram") else 1):
        return
    links.append({"type": key, "url": u})


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").casefold()
    return "".join(c for c in s if unicodedata.category(c)[0] in "LN")


ROWS = ["あ", "か", "さ", "た", "な", "は", "ま", "や", "ら", "わ"]
_KANA = {}
for row, chars in zip(ROWS, ["あいうえおぁぃぅぇぉゔ", "かきくけこがぎぐげごゕゖ", "さしすせそざじずぜぞ",
                             "たちつてとだぢづでどっ", "なにぬねの", "はひふへほばびぶべぼぱぴぷぺぽ",
                             "まみむめも", "やゆよゃゅょ", "らりるれろ", "わゐゑをんゎ"]):
    for c in chars:
        _KANA[c] = row
_ROMA = {**dict.fromkeys("aiueov", "あ"), **dict.fromkeys("kgq", "か"), **dict.fromkeys("szjx", "さ"),
         **dict.fromkeys("tdc", "た"), "n": "な", **dict.fromkeys("hbpf", "は"), "m": "ま", "y": "や",
         **dict.fromkeys("rl", "ら"), "w": "わ"}


def to_hira(s):
    s = unicodedata.normalize("NFKC", s or "")
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


def row_of(*names):
    """読み（かな→ローマ字の順に渡す）から五十音の行を決める。"""
    for n in names:
        for c in to_hira(n):
            if c in _KANA:
                return _KANA[c]
            d = unicodedata.normalize("NFKD", c)[0].lower()
            if d in _ROMA:
                return _ROMA[d]
            if c.isalnum():
                break       # 漢字・数字始まりは次の候補へ
    return "他"


_ROMAN = dict(zip("あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんがぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽゃゅょぁぃぅぇぉゔ",
    "a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po ya yu yo a i u e o vu".split()))


def kana_fits(kana, name, roma):
    """よみが芸名のものか。Wikidataのよみは本名のことがあるので、名前やローマ字と比べる。"""
    k = norm(to_hira(kana))
    inname = [c for c in to_hira(name) if c in _ROMAN]
    if inname and sum(c in k for c in inname) < len(inname) * 0.7:
        return False
    flat = lambda s: "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if "a" <= c <= "z")
    if name.isascii() and flat(name):       # 英字だけの芸名は、その綴りと直接くらべる
        return SequenceMatcher(None, flat("".join(_ROMAN.get(c, "") for c in k)), flat(name)).ratio() >= 0.6
    if not roma:
        return bool(inname)
    a, ws = flat("".join(_ROMAN.get(c, "") for c in k)), roma.split()
    return max(SequenceMatcher(None, a, flat("".join(w))).ratio() for w in (ws, ws[::-1])) >= 0.5


def plain_title(t):
    """「夜鷹 - Yodaka」のように後ろに付いた英訳を外す。"""
    m = re.fullmatch(r"(.*[ぁ-ヶ一-龠].*?)\s*-\s*[ -~]*[A-Za-z][ -~]*", t)
    return m.group(1) if m else t


def deezer_artist(a):
    """Spotifyの画像が無い人のための控え。名前に加えて作品名の一致も確かめ、(番号, 画像URL) を返す。"""
    did = a.get("deezer_id") or next((m.group(1) for l in a["links"] if (m := re.search(r"deezer\.com/(?:\w+/)?artist/(\d+)", l["url"]))), None)
    if did:
        hits = [get(f"https://api.deezer.com/artist/{did}") or {}]
    else:
        roma = (a.get("roma") or "").split()
        names = {norm(x) for x in (a["name"], *a.get("aka", []), "".join(roma), "".join(roma[::-1])) if norm(x)}
        mine = {norm(r["title"]) for r in a["releases"]}
        hits = []
        for x in ((get("https://api.deezer.com/search/artist", {"q": a["name"], "limit": 10}) or {}).get("data") or []):
            if norm(x.get("name")) not in names:
                continue
            albums = (get(f"https://api.deezer.com/artist/{x['id']}/albums", {"limit": 200}) or {}).get("data") or []
            theirs = {norm(re.sub(r"\s+-\s+(Single|EP)$", "", y.get("title", ""))) for y in albums}
            if len(mine & theirs) >= min(2, len(mine)) and mine:
                hits.append(x)
    for x in hits:
        pic = safe_url(x.get("picture_medium")) or ""
        if x.get("id") and pic and "/artist//" not in pic and urlparse(pic).hostname.endswith((".dzcdn.net", ".deezer.com")):
            return x["id"], pic
    return None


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
            add = [r for r in merge_releases([], {}, xs) if norm(r["title"]) not in have]
            if add:
                a["releases"] = sorted(a["releases"] + add, key=lambda r: (r["date"], r["title"]), reverse=True)
                save(a)
                new += len(add)
    print(f"新作の確認: {len(ids)}人、追加 {new}作品")


def fill_icons(artists, deadline, limit=80):
    """画像が無い人を調べる。見つからなかった人は30日おいてからまた調べる。"""
    old = (dt.date.fromisoformat(TODAY) - dt.timedelta(days=30)).isoformat()
    todo = [a for a in artists if not a.get("icon") and a.get("icon_tried", "") < old][:limit]
    found = 0
    for a in todo:
        if time.monotonic() > deadline:
            break
        hit = attempt(deezer_artist, a)
        a["icon_tried"] = TODAY
        if hit:
            a["deezer_id"], a["icon"] = hit
            add_link(a["links"], f"https://www.deezer.com/artist/{hit[0]}")
            a["links"].sort(key=lambda l: ORDER[l["type"]])
            found += 1
        save(a)
    if todo:
        print(f"画像の控え: {len(todo)}人中 {found}人で見つかりました")


def load_artists():
    return [json.loads(p.read_text("utf-8")) for p in sorted(ARTISTS.glob("*.json"))]
