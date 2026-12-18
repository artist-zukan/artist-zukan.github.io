"""候補の一覧表（非公開。リポジトリには置かない）から、まだ調べていない人を少しずつ出す。

使い方:
  python scripts/todo_sheet.py 一覧表.csv --n 8        次に調べる人を出す
  python scripts/todo_sheet.py 一覧表.csv --done 12 40  その行番号の人を調査済みにする

調査済みの記録 data/sheet_checked.json には、名前そのものではなくハッシュだけを残す。
一覧表の評価やメモ欄は、読むだけで、どこにも書き出さない。
"""
import argparse, csv, glob, hashlib, json, re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "data" / "sheet_checked.json"


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"[（(].*?[)）]", "", s)
    return re.sub(r"[\s・、。!！?？]", "", s).lower()


def key(s):
    return hashlib.sha256(("artist-zukan:" + norm(s)).encode()).hexdigest()[:16]


def rows(path):
    out = []
    for r in csv.reader(open(path, encoding="utf-8-sig")):
        if len(r) > 1 and r[0].strip().isdigit() and r[1].strip():
            rate = r[3].strip() if len(r) > 3 else ""
            out.append((int(r[0]), r[1].strip(), int(rate) if rate.isdigit() else 0))
    return out


def on_site():
    have = set()
    for f in glob.glob(str(ROOT / "data" / "artists" / "*.json")):
        a = json.loads(Path(f).read_text("utf-8"))
        for n in [a["name"], *[x if isinstance(x, str) else x.get("name", "") for x in a.get("aka") or []]]:
            have.add(norm(n))
    for e in json.loads((ROOT / "data" / "manual.json").read_text("utf-8")):
        have.add(norm(e["name"]))
    return have


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--done", type=int, nargs="*")
    o = ap.parse_args()
    done = set(json.loads(LOG.read_text("utf-8"))) if LOG.exists() else set()
    R = rows(o.csv)
    if o.done:
        no = {n: name for n, name, _ in R}
        done |= {key(no[n]) for n in o.done if n in no}
        LOG.write_text(json.dumps(sorted(done), indent=0) + "\n", "utf-8")
        print(f"調査済みにしました: {len(o.done)}人")
        return
    have, seen, todo = on_site(), set(), []
    for n, name, rate in R:
        k = norm(name)
        if not k or k in have or k in seen or key(name) in done:
            continue
        seen.add(k)
        todo.append((-rate, n, name))
    todo.sort()
    print(f"未調査: {len(todo)}人")
    for _, n, name in todo[: o.n]:
        print(f"{n}\t{name}")


if __name__ == "__main__":
    main()
