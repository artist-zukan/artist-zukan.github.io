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
    ("blog", "ブログ", "公式", r"(^blog\.|(^|\.)(hatenablog\.(com|jp)|hatenadiary\.(com|jp|org)|hateblo\.jp|livedoor\.(blog|jp|biz)|blog\.jp|blog\d*\.fc2\.com|seesaa\.net|jugem\.jp|exblog\.jp|cocolog-nifty\.com|muragon\.com|blog\.goo\.ne\.jp|blogspot\.com|tumblr\.com|blog\.livedoor\.jp)$)"),
    ("note", "note", "公式", r"(^|\.)note\.com$"),
    ("ameblo", "アメブロ", "公式", r"(^|\.)ameblo\.jp$"),
    ("fanclub", "ファンクラブ", "公式", r"(^|\.)(fanicon\.net|bitfan\.id)$"),
    ("shop", "グッズ・通販", "物販", r"(^|\.)(base\.shop|base\.ec|thebase\.in|theshop\.jp|stores\.jp|suzuri\.jp|booth\.pm|minne\.com|creema\.jp|myshopify\.com|up-t\.jp|ttrinity\.jp)$"),
    ("litlink", "lit.link", "リンクまとめ", r"(^|\.)lit\.link$"),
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
    ("showroom", "SHOWROOM", "ライブ配信", r"(^|\.)showroom-live\.com$"),
    ("17live", "17LIVE", "ライブ配信", r"(^|\.)17\.live$"),
    ("pococha", "Pococha", "ライブ配信", r"(^|\.)pococha\.com$"),
    ("twitcasting", "ツイキャス", "ライブ配信", r"(^|\.)twitcasting\.tv$"),
    ("whowatch", "ふわっち", "ライブ配信", r"(^|\.)whowatch\.tv$"),
    ("mixch", "ミクチャ", "ライブ配信", r"(^|\.)mixch\.tv$"),
    ("bigo", "BIGO LIVE", "ライブ配信", r"(^|\.)bigo\.tv$"),
    ("iriam", "IRIAM", "ライブ配信", r"(^|\.)iriam\.(com|app)$"),
    ("standfm", "stand.fm", "ライブ配信", r"(^|\.)stand\.fm$"),
    ("spoon", "Spoon", "ライブ配信", r"(^|\.)spooncast\.net$"),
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
GROUP_ORDER = ["公式", "物販", "リンクまとめ", "SNS", "動画", "ライブ配信", "サブスク", "資料"]


def shown(links):
    """サイトに載せるリンク。lit.linkやLinkCoreなどのまとめページも、リンクとして載せる（ページの中身は読みに行かない）。"""
    return list(links)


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
    if not c or re.search(r"(^|\.)(lineblog\.me|plus\.google\.com|vine\.co|ustream\.tv|tosp\.co\.jp)$", urlparse(url).hostname.lower()):
        return      # 分類できないもの、終了したサービス
    key, u = c
    canon = lambda s: re.sub(r"^https?://(www\.)?", "", s).rstrip("/").lower()
    if any(canon(x["url"]) == canon(u) for x in links):
        return
    if sum(x["type"] == key for x in links) >= (2 if key in ("official", "shop", "x", "instagram") else 1):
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


def load_artists():
    return [json.loads(p.read_text("utf-8")) for p in sorted(ARTISTS.glob("*.json"))]
