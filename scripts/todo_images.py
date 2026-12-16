"""画像が無い人のうち、次に調べる人を出す。調べ終えたら --done で記録し、90日は出さない。"""
import argparse, datetime as dt
from common import *

PATH = DATA / "image_checked.json"
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=5)
ap.add_argument("--done", type=int, nargs="*", default=[])
o = ap.parse_args()
log = json.loads(PATH.read_text("utf-8")) if PATH.exists() else {}
if o.done:
    log.update({str(i): TODAY.isoformat() for i in o.done})
    PATH.write_text(json.dumps(log, indent=0) + "\n", "utf-8")
    print("調査済みにしました:", o.done)
else:
    old = (TODAY - dt.timedelta(days=90)).isoformat()
    rest = [a for a in load_artists() if not a.get("icon") and log.get(str(a["id"]), "") < old]
    # SNSのリンクが少ない人から先に
    rest.sort(key=lambda a: (sum(l["type"] in ("x", "instagram") for l in a["links"]), a["id"]))
    print(f"画像なしで未調査: {len(rest)}人")
    for a in rest[:o.n]:
        print(json.dumps({"id": a["id"], "name": a["name"], "aka": a.get("aka", []), "pref": a.get("pref"), "qid": a.get("qid"),
                          "links": [l["url"] for l in a["links"]], "works": [f"{r['date'][:4]} {r['title']}" for r in a["releases"][:5]]}, ensure_ascii=False))
