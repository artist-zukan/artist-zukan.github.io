"""Apple Musicの窓口がローマ字で返した作品名を、日本語の作品名にまとめ直す。"""
import datetime as dt
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher

from common import ORDER, norm

try:
    import pykakasi
    _kks = pykakasi.kakasi()
except ImportError:          # 読みの変換が使えない時は、まとめずにそのまま出す
    _kks = None

JA = re.compile(r"[ぁ-ヶ一-龠々]")
_SYL = re.compile(r"(?:(?:kky|ssh|tch|cch|tts|ppy|sh|ch|ts|kk|ss|tt|pp|[kgsztdnhbpmr]y|[kgsztdnhbpmyrwjf])?[aiueo]|n|m(?=[bmp]))+")


def is_romaji(t):
    """ローマ字として読める題名か。英語の題名を巻き込まないための目安。"""
    w = re.sub(r"[^a-z]", "", t.lower())
    return t.isascii() and len(w) >= 3 and bool(_SYL.fullmatch(w))


def _flat(s):
    s = re.sub(r"[^a-z0-9]", "", s.lower())
    for x, y in (("ou", "o"), ("oo", "o"), ("uu", "u"), ("wo", "o"), ("sy", "sh"), ("si", "shi"), ("tu", "tsu"), ("ha", "wa"), ("he", "e")):
        s = s.replace(x, y)
    return s


def closeness(roma, ja):
    a = _flat(roma)
    return max((SequenceMatcher(None, a, _flat("".join(x["hepburn"] for x in _kks.convert(p)))).ratio()
                for p in [ja, *re.split(r"[/／~〜～(（\-]", ja)] if JA.search(p)), default=0) if a else 0


def _same(roma, ja):
    """同じ作品と見てよい近さ（だめなら0）。「Distant Journey / Toohi Tabiji」のような併記は片方ずつ比べる。"""
    a, b = (Counter(re.findall(r"\d+|\b[IVX]+\b", unicodedata.normalize("NFKC", t))) for t in (roma, ja))
    if a and b and b - a:           # vol.1 と vol.2、II と III は別の作品
        return 0
    x, y = (re.sub(r"\s*[(\[（［].*?[)\]）］]", "", t) for t in (roma, ja))
    if x and y and x != roma and y != ja:     # 「(Live at …)」が同じだけの別の曲を除く
        roma, ja = x, y
    s = closeness(roma, ja)
    if s >= (0.53 if is_romaji(roma) else 0.82):
        return s
    parts = [p for p in re.split(r"\s+[/-]\s+", roma) if is_romaji(p) and len(p) >= 5]
    s = max((closeness(p, ja) for p in parts), default=0)
    return s if s >= 0.8 else 0


def _day(r):
    try:
        return dt.date.fromisoformat(r["date"])
    except ValueError:          # 年だけ・月だけの作品
        return None


def fold(releases):
    """同じ日に出た「Himawari No Yakusoku」と「ひまわりの約束」を、日本語のほうへ1つにまとめる。"""
    if not _kks:
        return releases
    pairs = []
    for n, r in enumerate(releases):
        day = _day(r)
        if day and r["title"].isascii() and re.search("[A-Za-z]{2}", r["title"]):
            for j in releases:
                if JA.search(j["title"]) and _day(j) and (gap := abs((_day(j) - day).days)) <= 45:
                    s = _same(r["title"], j["title"])
                    if s and (gap == 0 or s >= 0.9):        # 配信の登録日が少しずれているだけのもの
                        pairs.append((s - gap / 1000, -n, r, j))
    gone, used = set(), set()
    for _, _, r, j in sorted(pairs, key=lambda p: p[:2], reverse=True):
        if id(r) in gone or id(j) in used:      # 1対1だけ。会場別のライブ盤などはまとめない
            continue
        gone.add(id(r)); used.add(id(j))
        new = {l["type"] for l in r["links"]}
        j["links"] = sorted(r["links"] + [l for l in j["links"] if l["type"] not in new], key=lambda l: ORDER[l["type"]])
    return [r for r in releases if id(r) not in gone]


def rename(releases, titles):
    """本人の表記に直す（data/titles.json）。同じ名前が2つになったら1つにまとめる。"""
    fix, out = {norm(k): v for k, v in (titles or {}).items()}, {}
    for r in releases:
        r["title"] = fix.get(norm(r["title"]), r["title"])
        k = (norm(r["title"]), r["date"]) if norm(r["title"]) in {norm(v) for v in fix.values()} else id(r)
        if k in out:
            have = {l["type"] for l in out[k]["links"]}
            out[k]["links"] += [l for l in r["links"] if l["type"] not in have]
        else:
            out[k] = r
    return list(out.values())


def from_names(releases, name_of):
    """ローマ字で入っている題名を、Apple Musicの日本語の作品名に直す。"""
    for r in releases:
        if not JA.search(r["title"]) and (n := name_of(r)) and JA.search(n):
            r["title"] = n
    return releases


def unite(releases):
    """同じ題名で、発売日も近いものは1つにまとめる。"""
    out = {}
    for r in sorted(releases, key=lambda r: (r["date"], -len(r["links"]))):
        near = next((x for x in out.get(norm(r["title"]), []) if x["date"][:4] == r["date"][:4] and
                     (not _day(x) or not _day(r) or abs((_day(x) - _day(r)).days) <= 45)), None) if norm(r["title"]) else None
        if near:
            have = {l["type"] for l in near["links"]}
            near["links"] = sorted(near["links"] + [l for l in r["links"] if l["type"] not in have], key=lambda l: ORDER[l["type"]])
            if r["kind"] == "Album":
                near["kind"] = "Album"
        else:
            out.setdefault(norm(r["title"]), []).append(r)
    return sorted((r for rs in out.values() for r in rs), key=lambda r: (r["date"], r["title"]), reverse=True)


def yomi(name):
    """旧名義を、よみがなでも探せるように。「中村舞子」→「なかむらまいこ」"""
    return "".join(x["hira"] for x in _kks.convert(name)) if _kks and re.search(r"[一-龥]", name) else ""


def roma(text):
    """よみがな（なければ名前）から、ヘボン式のローマ字を作る。日本語を打てない人も探せるように。「ほのん」→「honon」"""
    if not _kks or not text:
        return ""
    return " ".join(w for w in ("".join(x["hepburn"] for x in _kks.convert(part)) for part in text.split()) if w).lower()
