"""data/ を、Reactの画面づくり（web/）が読む web/.data/site.json にまとめる。"""
import datetime as dt
import hashlib
import os
from urllib.parse import unquote
from common import *
from titles import fold, from_names, rename, unite, yomi, roma

S = CONFIG
REPO = os.environ.get("GITHUB_REPOSITORY", "artist-zukan/artist-zukan.github.io")
owner, name = REPO.split("/")
host = f"{owner.lower()}.github.io"
if S["custom_domain"]:
    ORIGIN, BASE = f"https://{S['custom_domain']}", "/"
else:
    ORIGIN, BASE = f"https://{host}", "/" if name.lower() == host else f"/{name}/"


def short(url):
    s = unquote(re.sub(r"^https?://(www\.)?", "", url)).rstrip("/")
    m = re.match(r"(?:x|instagram|tiktok|youtube)\.com/@?([^/]+)$", s)
    return "@" + m.group(1) if m else s.split("/")[0]


def slim(links):
    ls = [l for l in shown(links) if safe_url(l["url"])]
    ls.sort(key=lambda l: (GROUP_ORDER.index(GROUP[l["type"]]), ORDER[l["type"]]))
    return [{"t": l["type"], "l": LABEL[l["type"]], "g": GROUP[l["type"]], "u": l["url"], "s": short(l["url"])} for l in ls]


def inside(a, r):
    """配信のリンクが無いシングルは、その曲が入っているアルバムから聴けるようにする。"""
    if r["links"]:
        return None
    for x in sorted(a["releases"], key=lambda x: (abs(int(x["date"][:4] or 0) - int(r["date"][:4] or 0)), x["date"])):
        if x["links"] and norm(r["title"]) in map(norm, songs(a, x)):
            return {"t": x["title"], "l": slim(x["links"])}


def songs(a, r):
    """収録曲。題名と同じ1曲だけのシングルなら出さない。"""
    ts = r.get("songs") or next((a.get("tracks", {}).get(i) for l in r["links"] if l["type"] == "apple" and (i := apple_id(l["url"]))), None) or []
    return [] if len(ts) == 1 and norm(ts[0]) == norm(r["title"]) else ts


VT = json.loads((DATA / "video_titles.json").read_text("utf-8")) if (DATA / "video_titles.json").exists() else {}


def yid(u):
    m = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", u or "")
    return m[1] if m else ""


def about(a, people):
    """人となり: 本人の言葉（申請フォーム）、編集部のひとこと、取材記事（題名は載せず、自前の紹介文とリンクだけ）。"""
    p = people.get(str(a["id"])) or people.get(a["name"], {})
    return {"voice": a.get("voice", []), "note": p.get("note", ""), "tags": p.get("tags", []), "roles": p.get("roles", []), "craft": p.get("craft", ""), "intro": p.get("intro", "")[:120], "related": [{"v": x["id"], "t": (VT.get(x["id"]) or {}).get("title") or x.get("title", ""), "c": (VT.get(x["id"]) or {}).get("author", ""), "n": x.get("note", "")} for x in p.get("related", []) if re.fullmatch(r"[\w-]{11}", x.get("id", ""))], "videos": [{"v": x["id"], "t": x.get("title", "")} for x in p.get("videos", []) if re.fullmatch(r"[\w-]{11}", x.get("id", ""))],
            "guest": [{"t": x["title"], "b": x["by"], "k": x["kind"], "r": x.get("role", ""), "y": str(x.get("year") or ""), "d": x.get("date", ""), "o": x.get("on", ""), "u": safe_url(x.get("url")) or ""}
                      for x in sorted(p.get("guest", []), key=lambda x: str(x.get("date") or x.get("year") or ""), reverse=True)],
            "radio": [{"t": x["title"], "s": x["station"], "w": x.get("when", ""), "u": safe_url(x.get("url")) or "", "r": safe_url(x.get("radiko")) or ""} for x in p.get("radio", [])],
            "only": [{"t": x.get("title") or (VT.get(yid(x["url"])) or {}).get("title", ""), "w": x["where"], "y": str(x.get("year") or ""), "u": x["url"]} for x in p.get("only", []) if safe_url(x["url"]) and (x.get("title") or (VT.get(yid(x["url"])) or {}).get("title"))],
            "arts": [{"t": x["about"], "m": x["media"], "y": str(x.get("year") or ""), "u": x["url"]} for x in p.get("articles", []) if safe_url(x["url"])]}


ROLE_ORDER = ["作詞", "作曲", "作詞・作曲", "編曲", "コーラス編曲", "演奏", "プロデュース", "録音", "エンジニア", "ミックス", "マスタリング",
              "アートディレクション", "デザイン", "デザイン・イラスト", "アートワーク", "イラスト", "写真", "ライナーノーツ", "スペシャルサンクス"]


def in_order(c):
    """役割の並びをそろえる。作詞と作曲が同じ人なら1行にまとめる。"""
    c = {k: list(v) if isinstance(v, list) else [v] for k, v in c.items() if v}
    if c.get("作詞") and c.get("作詞") == c.get("作曲"):
        c["作詞・作曲"] = list(dict.fromkeys([*c.pop("作詞"), *c.get("作詞・作曲", [])])); c.pop("作曲")
    both = set(c.get("作詞・作曲", []))      # 「作詞・作曲」に名前があれば、作詞・作曲それぞれには重ねて出さない
    for k in ("作詞", "作曲"):
        if k in c:
            c[k] = [n for n in c[k] if n not in both]
            if not c[k]:
                c.pop(k)
    return [[k, c[k]] for k in sorted(c, key=lambda k: ROLE_ORDER.index(k) if k in ROLE_ORDER else 99)]


def join_roles(*cs):
    out = {}
    for c in cs:
        for k, v in (c or {}).items():
            out[k] = list(dict.fromkeys([*out.get(k, []), *(v if isinstance(v, list) else [v])]))
    return out


def credits(a, r, hand):
    """作品のクレジット（c）と、収録曲ごとのクレジット（sc）。data/credits.json に手で書いた分があれば足す。"""
    got = a.get("credits", {})
    work, song = got.get("works", {}), got.get("songs", {})
    mine = {norm(k): v for k, v in (hand.get(str(a["id"])) or hand.get(a["name"], {})).items() if k != "name"}
    ts, t = songs(a, r), norm(r["title"])
    per = [in_order(join_roles(song.get(norm(x)), mine.get(norm(x)) if norm(x) != t else None)) for x in ts]
    c = join_roles(work.get(t), mine.get(t))
    if not ts:
        c = join_roles(song.get(t), c)
    else:       # アルバムは、編曲をした人だけ上にまとめ、残りは曲ごとに出す
        c = join_roles({"編曲": list(dict.fromkeys(n for p in per for k, names in p if k == "編曲" for n in names))[:8]}, c)
    c = in_order(c)
    return {**({"c": c} if c else {}), **({"sc": per} if any(per) else {})}


def relate(arts, pages):
    """つながり: 参加バンド・メンバー（MusicBrainz）、feat.での共演、楽曲提供やデザインなどで関わった人。図鑑に載っている人どうしはリンクする。"""
    by_mbid = {a["mbid"]: a for a in arts if a.get("mbid")}
    by_id = {a["id"]: a for a in arts}
    sure = {k: v for k, v in pages.items() if len(k) >= 7 or (len(k) >= 3 and re.search("[\u3040-\u30ff\u4e00-\u9fff]", k))}     # 短い英字の名前は同名の別人が多いので結ばない
    out = {a["id"]: {} for a in arts}

    def tie(a, b, text):
        if a["id"] != b["id"]:
            out[a["id"]].setdefault(b["id"], []).append(text)
    for a in arts:
        for r in a["releases"]:
            ts = next((a.get("tracks", {}).get(i) for l in r["links"] if l["type"] == "apple" and (i := apple_id(l["url"]))), None) or []
            for t in dict.fromkeys([r["title"], *ts]):
                for part in re.findall(r"(?:^|[\s(（\[])(?:feat\.?|ft\.|featuring|with)\s+([^)）\]]+)", t, re.I):
                    for n in re.split(r"\s*(?:,|、|&|＆| and |×)\s*", part):
                        if norm(n) in sure:
                            b = by_id[sure[norm(n)]]
                            s = re.sub(r"\s*[(（\[]?(?:duet\s+)?(?:(?<=[\s(（\[])(?:feat|ft|with)\b).*$", "", t, flags=re.I)
                            tie(a, b, f"「{s}」で共演"); tie(b, a, f"「{s}」で共演")
        ids, jobs = a.get("credit_ids", {}), {}
        for c in [*a.get("credits", {}).get("works", {}).values(), *a.get("credits", {}).get("songs", {}).values()]:
            for k, names in c.items():
                for n in names:
                    if ids.get(n) in by_mbid:
                        jobs.setdefault(ids[n], {})[k] = 1
        for m, ks in jobs.items():
            b, song = by_mbid[m], [k for k in ("作詞", "作曲", "作詞・作曲") if k in ks]
            made = "作詞・作曲" if len(song) > 1 else song[0] if song else ""
            rest = "・".join(sorted(set(ks) - set(song), key=lambda k: ROLE_ORDER.index(k) if k in ROLE_ORDER else 99)[:3])
            if made:        # 提供した曲も、カバーも含む
                tie(a, b, f"歌った曲の{made}"); tie(b, a, f"{made}した曲を歌っている")
            if rest:
                tie(a, b, f"作品で{rest}を担当"); tie(b, a, f"この人の作品で{rest}を担当")
    return {k: {b: list(dict.fromkeys(ts))[:2] for b, ts in v.items()} for k, v in out.items()}


def units(a, pages, ties=None, mbids=None):
    """つながり。本人の別名義やバンド、共演した人、作品に関わった人。"""
    out = []
    for u in a.get("units", []):
        ls = []
        for x in u.get("links", []):
            add_link(ls, x, "official")
        out.append({"n": u["name"], "d": u.get("about", ""), "l": slim(ls), **({"p": pages[norm(u["page"])]} if norm(u.get("page")) in pages else {})})
    have = {norm(x["n"]) for x in out} | {norm(a["name"])}
    for b in sorted(a.get("bands", []), key=lambda b: b["ended"]):
        if norm(b["name"]) not in have:
            have.add(norm(b["name"]))
            p = (mbids or {}).get(b["mbid"]) or pages.get(norm(b["name"]) if len(norm(b["name"])) >= 5 else "")
            out.append({"n": b["name"], "d": ("メンバーとして参加" if b["member"] else "メンバー") + ("（過去）" if b["ended"] else ""), "l": [], **({"p": p} if p else {})})
    for i, text in sorted((ties or {}).items(), key=lambda x: -len(x[1]))[:30]:
        if norm(text[0]) not in have:
            out.append({"n": text[0], "d": "、".join(text[1:]), "l": [], "p": i})
    return out


def place(lives):
    """会場の住所と公式サイト。どれかの予定に書いてあれば、同じ会場のほかの予定にも使う。"""
    out = {}
    for x in lives.values():
        for e in x.get("events", []):
            v = out.setdefault(norm(e.get("venue")), {})
            for k in ("address", "venue_url", "pref"):
                if e.get(k):
                    v.setdefault(k, e[k])
    return out


def live(a, lives, picked, today, halls):
    """ライブ: これからの予定（過ぎた分は自動で消える）、いまの活動の形、公式の予定ページ。data/live.json は手と週1回の検索で足す。"""
    x = lives.get(str(a["id"])) or lives.get(a["name"], {})
    ev = sorted((e for e in x.get("events", []) if e["date"] >= today.isoformat()), key=lambda e: e["date"])
    out = {"ev": [{"d": e["date"], "t": e["title"], "v": e.get("venue", ""), "p": e.get("pref") or halls.get(norm(e.get("venue")), {}).get("pref", ""),
                   "m": e.get("time", ""), "ad": e.get("address") or (halls.get(norm(e.get("venue")), {}).get("address", "") if e.get("venue") else ""),
                   "vu": safe_url(e.get("venue_url") or (halls.get(norm(e.get("venue")), {}).get("venue_url") if e.get("venue") else "")) or "",
                   "u": safe_url(e.get("url")) or ""} for e in ev],
           "st": [{"a": s["app"], "w": s.get("when", ""), "u": safe_url(s.get("url")) or ""} for s in x.get("streams") or a.get("streams", [])], "style": x.get("style", ""), "page": safe_url(x.get("page") or a.get("live_page")) or "", "c": x.get("checked", "")}
    recent = any(r["date"] >= f"{today.year - 3}" for r in a["releases"]) or norm(a["name"]) in picked
    return out if out["ev"] or out["st"] or out["style"] or out["page"] else {"find": 1} if recent and not a.get("passed") and not a.get("ended") else None


def words(w):
    """検索で当てる言葉: キーワード、記事の紹介文、本人の回答、編集部のひとこと。"""
    return " ".join([*w["tags"], *w["roles"], *(f"{x['t']} {x['b']}" for x in w["guest"]), *(x["t"] for x in w["only"]), *(x["t"] for x in w["arts"]), *(t for _, t in w["voice"]), w["note"]]).strip()


TIEUPS = None


def tieup(a, r):
    """ドラマや映画、CMで使われた曲なら、その作品名を添える（data/tieups.json）。"""
    global TIEUPS
    if TIEUPS is None:
        p = DATA / "tieups.json"
        TIEUPS = {}
        for h in json.loads(p.read_text("utf-8")) if p.exists() else []:
            if h.get("name") and h.get("title"):
                w = h["work"] if re.fullmatch(r"CM|スポーツ|合唱", h["kind"]) else f"「{h['work']}」"
                TIEUPS[(norm(h["name"]), norm(h["title"]))] = f"{h['kind']}{w}{h.get('role') or 'で使われた曲'}"
    return TIEUPS.get((norm(a["name"]), norm(plain_title(r["title"])))) or TIEUPS.get((norm(a["name"]), norm(r["title"])))


def detail(a, pages, ties, mbids, hand):
    first = lambda fn: next((fn(l["url"]) for l in a["links"] if fn(l["url"])), None)
    ig = first(lambda u: (re.fullmatch(r"https://www\.instagram\.com/([\w.]+)/?", u) or [None, None])[1])
    return {"id": a["id"], "name": a["name"], "kana": a.get("kana") or a.get("roma") or "", "pref": a.get("pref") or "",
            "aka": a.get("aka", []), "units": units(a, pages, ties, mbids), "genres": [g["label"] for g in S["genres"] if g["key"] in a["genres"]], "updated": a["updated"],
            "icon": safe_url(a.get("icon")) or "", "links": slim(a["links"]),
            "embed": {"spotify": first(spotify_id), "youtube": first(youtube_channel), "instagram": ig},
            "releases": [{"t": r["title"], "k": r["kind"], "y": r["date"][:4], "l": slim(r["links"]), **({"a": x} if (x := inside(a, r)) else {}), **({"b": r["by"]} if r.get("by") else {}), **({"s": ts} if (ts := songs(a, r)) else {}), **({"tu": tu} if (tu := tieup(a, r)) else {}), **credits(a, r, hand)} for r in a["releases"]]}


def chronicle(arts, today):
    """音楽年表: 年ごとの「よく知られた歌」（data/hits.json）、最初の作品を出した人、その年に作品を出した人。10年ごとに分ける。"""
    p = DATA / "hits.json"
    hits = json.loads(p.read_text("utf-8")) if p.exists() else []
    who, years = {norm(a["name"]): a for a in arts}, {}
    of = lambda y: years.setdefault(y, {"y": y, "h": [], "d": [], "w": []})

    def listen(a, h):       # 同じ題名の作品が、その年に近いものほど優先
        same = [r for r in a["releases"] if norm(r["title"]) == norm(h["title"])]
        return slim(list({l["type"]: l for r in sorted(same, key=lambda r: abs(int(r["date"][:4] or 0) - h["year"]), reverse=True) for l in r["links"]}.values()))

    for h in hits:
        a = who.get(norm(h["name"]))
        if not a:       # まだ載っていない人の歌は、載った日から出る
            continue
        of(h["year"])["h"].append({"i": a["id"], "t": h["title"], "l": listen(a, h), **({"m": h["note"]} if h.get("note") else {})})
    p = DATA / "tieups.json"        # ドラマや映画、CMから広まった歌
    for h in json.loads(p.read_text("utf-8")) if p.exists() else []:
        a = who.get(norm(h.get("name")))      # まだ載っていない人の歌や、歌の無い映画も、名前だけで出す
        of(h["year"]).setdefault("m", []).append({"i": a["id"] if a else 0, "n": h.get("name", ""), "t": h.get("title", ""), "l": listen(a, h) if a else [],
                                                  "k": h["kind"], "w": h["work"], "p": h.get("plot", ""), "o": h["how"]})
    for a in arts:
        rs, seen = sorted((r for r in a["releases"] if r["date"] and r["date"] <= today.isoformat()), key=lambda r: r["date"]), set()
        for r in rs:
            y = int(r["date"][:4])
            if y in seen:
                continue
            seen.add(y)
            of(y)["w" if len(seen) > 1 else "d"].append([a["id"], re.sub(r"\s*[(（][^()（）]*Remaster(?:ed)?[)）]", "", plain_title(r["title"])), sum(x["date"][:4] == r["date"][:4] for x in rs)])
    e = DATA / "events.json"
    for x in json.loads(e.read_text("utf-8")) if e.exists() else []:
        if x["year"] in years:
            years[x["year"]].update({"e": x["news"], "b": x["boom"]})
    people = {a["id"]: [a["name"], safe_url(a.get("icon")) or ""] for a in arts}
    out = {}
    for y in sorted(years):
        out.setdefault(y // 10 * 10, []).append(years[y])
    return [{"dec": d, "years": ys, "who": {i: people[i] for i in sorted({x["i"] for y in ys for x in y["h"] + y.get("m", []) if x["i"]} | {x[0] for y in ys for x in y["d"] + y["w"]})}} for d, ys in out.items()]


def main():
    blocked = {l.split("#")[0].strip() for l in (DATA / "blocklist.txt").read_text("utf-8").splitlines()} - {""}
    arts = [a for a in load_artists() if not {f"site:{a['id']}", a.get("qid"), a.get("mbid")} & blocked]
    names = json.loads((DATA / "titles.json").read_text("utf-8")) if (DATA / "titles.json").exists() else {}
    for a in arts:      # 元データはそのまま残し、見せる時だけ整える
        drop = {norm(t) for t in a.get("skip_works", [])}       # 同名の別人の作品
        a["releases"] = [r for r in a["releases"] if norm(r["title"]) not in drop]
        from_names(a["releases"], lambda r: next((a.get("album_names", {}).get(i) for l in r["links"] if l["type"] == "apple" and (i := apple_id(l["url"]))), None))
        a["releases"] = unite(fold(rename(a["releases"], names.get(str(a["id"])))))
    people = json.loads((DATA / "people.json").read_text("utf-8")) if (DATA / "people.json").exists() else {}
    life = {a["id"]: about(a, people) for a in arts}
    bpath = DATA / "birthdays.json"
    bdays = json.loads(bpath.read_text("utf-8")) if bpath.exists() else {}
    for a in arts:     # people.json の birthday（"MM-DD"）があればそちらを優先
        p = people.get(str(a["id"])) or people.get(a["name"], {})
        if re.fullmatch(r"\d\d-\d\d", b := p.get("birthday", "") or bdays.get(str(a["id"]), "")):
            a["_bd"] = b
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    m = DATA / "manual.json"
    picked = {norm(e.get("name")) for e in json.loads(m.read_text("utf-8")) if not e.get("big")} if m.exists() else set()
    lives = json.loads((DATA / "live.json").read_text("utf-8")) if (DATA / "live.json").exists() else {}
    halls = place(lives)
    for a in arts:
        if x := live(a, lives, picked, today, halls):
            life[a["id"]]["live"] = x
            if "路上" in x.get("style", "") and "路上ライブ" not in life[a["id"]]["tags"]:
                life[a["id"]]["tags"] = [*life[a["id"]]["tags"], "路上ライブ"]      # キーワード検索でも見つかるように
    gigs = sorted(({"i": a["id"], "n": a["name"], "v": safe_url(a.get("icon")) or "", **e} for a in arts for e in life[a["id"]].get("live", {}).get("ev", [])), key=lambda e: e["d"])
    pages = {norm(a["name"]): a["id"] for a in arts}
    hand = json.loads((DATA / "credits.json").read_text("utf-8")) if (DATA / "credits.json").exists() else {}
    since3 = f"{today.year - 3}{today.isoformat()[4:]}"
    now = lambda a: not a.get("passed") and not a.get("ended") and max([r["date"] for r in a["releases"]], default="") >= since3      # いま活動している人
    staff = lambda a: " ".join(list(dict.fromkeys(n for n in a.get("credit_ids", {}) if norm(n) != norm(a["name"])))[:60])
    index = [{"i": a["id"], "n": a["name"], "k": a.get("kana") or "", "r": a.get("roma") or roma(a.get("kana") or a["name"]), "a": " ".join(x for n in a.get("aka", []) for x in (n, yomi(n), roma(n)) if x) + (" " + roma(a["kana"]) if a.get("roma") and a.get("kana") else "") + " " + re.sub(r"(?<=[aiueo])[uh](?![aiueo])|(?<=o)o", "", roma(a.get("kana") or a["name"])), **({"old": a["aka"]} if a.get("aka") else {}),
              "w": row_of(a.get("kana"), a["name"], a.get("roma")), "p": a.get("pref") or "", "g": a["genres"],
              "v": safe_url(a.get("icon")) or "", "y": max([r["date"] for r in a["releases"]], default=""), "d": a["added"], **({"u": 1} if now(a) else {}), **({"b": a["_bd"]} if a.get("_bd") else {}),
              **({"s": x} if (x := " ".join([words(life[a["id"]]), *(u["name"] for u in a.get("units", [])), staff(a)]).strip()) else {}), **({"t": t} if (t := life[a["id"]]["tags"]) else {})}
             for a in arts]
    since = f"{today.year - 3}-01-01"       # 新作ページは月ごとにさかのぼれる。入口には最近4か月を出す
    news = [{"i": a["id"], "n": a["name"], "v": safe_url(a.get("icon")) or "", "t": r["title"], "k": r["kind"], "d": r["date"], "l": slim(r["links"])}
            for a in arts for r in a["releases"] if len(r["date"]) == 10 and since <= r["date"] <= today.isoformat()]
    # トップの「クローズアップ」。大きく取り上げられる機会が少なく、今も活動している人を日替わりで6人
    q = DATA / "queue.json"
    fame = {c["qid"]: c.get("n", 99) for c in json.loads(q.read_text("utf-8"))["items"] if c.get("qid")} if q.exists() else {}
    active = (today - dt.timedelta(days=540)).isoformat()
    faces = []
    for a in arts:
        w, new = life[a["id"]], next((r for r in sorted(a["releases"], key=lambda r: r["date"], reverse=True) if r["date"] <= today.isoformat()), None)
        small = not a.get("qid") or fame.get(a["qid"], 99) <= 3 or norm(a["name"]) in picked
        if small and (w["voice"] or w["note"] or (new and new["date"] >= active)):
            text = w["voice"][0][1] if w["voice"] else w["note"] or (w["arts"][0]["t"] if w["arts"] else f"最新作「{new['title']}」 {int(new['date'][:4])}年" + (f"{int(new['date'][5:7])}月" if len(new["date"]) >= 7 else ""))
            faces.append({"i": a["id"], "n": a["name"], "v": safe_url(a.get("icon")) or "", "t": text[:60]})
    faces.sort(key=lambda x: hashlib.md5(str(x["i"]).encode()).hexdigest())      # 追加順に偏らないように混ぜる
    print(f"クローズアップの候補 {len(faces)}人")
    k = today.toordinal() * 6 % max(len(faces), 1)
    faces = (faces[k:] + faces[:k])[:6]
    best = {}       # 同じ日の「夜鷹」と「夜鷹 - Yodaka」は、リンクの多いほうだけ残す
    for x in news:
        x["t"] = plain_title(x["t"])
        k = (x["i"], x["d"], norm(x["t"]))
        if k not in best or len(x["l"]) > len(best[k]["l"]):
            best[k] = x
    news = list(best.values())
    news.sort(key=lambda x: (x["d"], x["i"]), reverse=True)
    st = DATA / "status.json"
    out = ROOT / "web" / ".data" / "site.json"
    out.parent.mkdir(exist_ok=True)
    ties, names_of, mbids = relate(arts, pages), {a["id"]: a["name"] for a in arts}, {a["mbid"]: a["id"] for a in arts if a.get("mbid")}
    out.write_text(json.dumps({"site": {"name": S["site_name"], "tagline": S["tagline"], "origin": ORIGIN, "base": BASE, "repo": REPO, "form": safe_url(S.get("form_url")) or "", "entries": S.get("form_entries", {}), "mail": S.get("contact_email", ""),
        "genres": [{"key": g["key"], "label": g["label"]} for g in S["genres"]],
        "updated": json.loads(st.read_text("utf-8"))["date"] if st.exists() else ""},
        "index": index, "faces": faces, "gigs": gigs[:60], "news": news, "lately": (today - dt.timedelta(days=120)).isoformat(), "years": chronicle(arts, today), "artists": [{**detail(a, pages, {i: [names_of[i], *t] for i, t in ties[a["id"]].items()}, mbids, hand), **life[a["id"]]} for a in arts]}, ensure_ascii=False), "utf-8")
    print(f"{len(arts)}組 → {ORIGIN}{BASE}")


if __name__ == "__main__":
    main()
