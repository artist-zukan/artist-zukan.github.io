"""本人のページにYouTubeを埋め込めない人（チャンネル番号が分からない人）のうち、次に調べる人を出す。調べ終えたら --done で記録し、180日は出さない。"""
import argparse, datetime as dt
from common import *

PATH = DATA / "youtube_checked.json"
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=3)
ap.add_argument("--done", type=int, nargs="*", default=[])
o = ap.parse_args()
log = json.loads(PATH.read_text("utf-8")) if PATH.exists() else {}
if o.done:
    log.update({str(i): TODAY.isoformat() for i in o.done})
    PATH.write_text(json.dumps(log, indent=0) + "\n", "utf-8")
    print("調査済みにしました:", o.done)
else:
    old = (TODAY - dt.timedelta(days=180)).isoformat()
    lacks = [a for a in load_artists() if not any(youtube_channel(l["url"]) for l in a["links"])]
    rest = [a for a in lacks if log.get(str(a["id"]), "") < old]
    # @名前などのリンクはあるのに番号が無い人、手で加えた人、最近載った人の順
    rest.sort(key=lambda a: (not any(l["type"] == "youtube" for l in a["links"]), not a.get("submitted_links"), -a["id"]))
    print(f"埋め込みなし: {len(lacks)}人、うち未調査: {len(rest)}人")
    for a in rest[:o.n]:
        print(json.dumps({"id": a["id"], "name": a["name"], "aka": a.get("aka", []), "pref": a.get("pref"), "links": [l["url"] for l in a["links"]],
                          "works": [f"{r['date'][:4]} {r['title']}" for r in a["releases"][:5]]}, ensure_ascii=False))
