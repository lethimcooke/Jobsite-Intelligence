"""Owner names for first-touch greetings (user, Dec 1: use Sellbird's free features).

Reads each queued S1 firm's own website (home page plus up to 5 team/about/contact pages) with Sellbird's people finder
(github.com/ethanplusai/sellbird, AGPL, installed only in local/tools/sellbird-venv; no model calls, no paid services,
nothing sent) and lists the owner it names. Free and about a minute for 250 sites.

  find   : writes data/owner_names.csv candidates (status "candidate") for every queued/deferred/held_stale S1 not yet
           checked. Review each candidate's evidence, then set status to "ok" or "reject".
  apply  : rewrites the greeting "Hi <company> team," to "Hi <First>," in queued/deferred/held_stale S1 bodies whose
           firm has an "ok" row. Never touches drafted or sent records. Run asi_ops.py validate afterwards.

Run with the Sellbird venv:  local/tools/sellbird-venv/Scripts/python.exe ops/routines/tools/owner_names.py --repo . find
"""
import argparse, asyncio, csv, datetime, glob, json, os, re
from urllib.parse import urlparse

FREE = {"gmail.com", "yahoo.com", "aol.com", "hotmail.com", "outlook.com", "verizon.net", "att.net", "sbcglobal.net",
        "icloud.com", "live.com", "msn.com", "comcast.net", "swbell.net", "me.com", "ymail.com"}
OWNER = re.compile(r"\b(owner|president|founder|co-founder|ceo|principal|general manager|proprietor)\b", re.I)
OPEN = ("queued", "deferred", "held_stale")
COLS = ["queue_id", "company", "to", "site", "first_name", "last_name", "title", "basis", "evidence", "url", "found_on", "status"]


def dom(u):
    u = (u or "").strip()
    if not u: return ""
    if "://" not in u: u = "http://" + u
    d = urlparse(u).netloc.lower().split(":")[0]
    return d[4:] if d.startswith("www.") else d


def open_s1(repo):
    for f in sorted(glob.glob(os.path.join(repo, "ops", "queue", "*.json"))):
        q = json.load(open(f, encoding="utf-8"))
        for r in q["records"]:
            if r.get("stage") == "S1" and r.get("status") in OPEN: yield f, q, r


def load(path):
    return list(csv.DictReader(open(path, encoding="utf-8"))) if os.path.exists(path) else []


def name_ok(p, company, local):
    """Rejects what the finder sometimes returns as a person: a slogan, a brand, the company's own name, or a name
    other than the one the address belongs to."""
    fn, ln = (p.get("first_name") or "").strip(), (p.get("last_name") or "").strip()
    if not (fn and ln and fn[0].isupper() and ln[0].isupper() and fn.isalpha() and len(fn) > 1): return False
    words = set(re.findall(r"[a-z]+", company.lower()))
    if fn.lower() in words or ln.lower() in words and len(words) <= 2: return False
    # an address that is someone's first name (michelle.x@, chris@) belongs to that person
    m = re.match(r"([a-z]{3,})", local)
    if m and m.group(1) != fn.lower() and not local.startswith(fn.lower()) and m.group(1) in NAMEY: return False
    return True


LISTS = ["data/master_prospect_list.csv", "data/adjacent_trades_list.csv"]  # --lists overrides (Jobsite: data/hauler_list_*.csv)
NAMEY = set()  # first names seen on any site this run; filled before name_ok is used


async def find(repo, today):
    import httpx
    from sellbird.collectors.people import find_people, menu_links
    path = os.path.join(repo, "data", "owner_names.csv")
    rows = load(path); done = {r["to"].lower() for r in rows}
    sites = {}
    for f in [x for pat in LISTS for x in glob.glob(os.path.join(repo, pat))]:
        for r in csv.DictReader(open(f, encoding="utf-8")):
            w = r.get("website") or r.get("site") or r.get("domain") or ""
            if w:
                for e in [r.get("email_primary") or r.get("email") or ""] + (r.get("email_alternates") or "").split(";"):
                    if e.strip(): sites[e.strip().lower()] = w
                sites[(r.get("company") or r.get("name") or "").strip().lower()] = w
    todo = []
    for _, _, r in open_s1(repo):
        to = r["to"].strip().lower()
        if to in done: continue
        done.add(to)
        d = to.split("@")[1]
        site = sites.get(to) or sites.get((r.get("company") or "").strip().lower()) or ("" if d in FREE else d)
        todo.append({"queue_id": r["id"], "company": r.get("company", ""), "to": to,
                     "site": site if not site or "://" in site else "http://" + site})

    async def fetch(c, url):
        try:
            x = await c.get(url, timeout=15, follow_redirects=True)
            if x.status_code == 200 and "html" in x.headers.get("content-type", ""): return str(x.url), x.text
        except Exception: pass
        return None

    found = {}

    async def one(c, sem, x):
        if not x["site"]: return
        async with sem:
            home = await fetch(c, x["site"])
            if not home: return
            pages = [home]
            for u in menu_links(home[1], home[0], limit=5):
                p = await fetch(c, u)
                if p: pages.append(p)
            found[x["to"]] = find_people(pages, dom(x["site"]))

    sem = asyncio.Semaphore(8)
    async with httpx.AsyncClient(headers={"User-Agent": "Mozilla/5.0"}, verify=False) as c:
        await asyncio.gather(*(one(c, sem, x) for x in todo))
    for ppl in found.values():
        NAMEY.update((p.get("first_name") or "").lower() for p in ppl)
    new = 0
    for x in todo:
        ppl, local, pick = found.get(x["to"], []), x["to"].split("@")[0], None
        for p in ppl:
            fn = (p.get("first_name") or "").lower()
            if len(fn) > 2 and local.startswith(fn) and name_ok(p, x["company"], local): pick, why = p, "matches the address"; break
        if not pick:
            for p in ppl:
                if (p.get("owner") or OWNER.search(p.get("title") or "")) and name_ok(p, x["company"], local):
                    pick, why = p, "owner title on own site"; break
        if not pick: continue
        rows.append(dict(x, first_name=pick["first_name"], last_name=pick.get("last_name", ""), title=(pick.get("title") or "")[:80],
                         basis=why, evidence=(pick.get("evidence") or "")[:200], url=pick.get("url", ""), found_on=today,
                         status="ok" if why == "matches the address" else "candidate"))
        new += 1
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print(f"checked {len(todo)} firms, {len(found)} sites read, {new} owners named -> {path}")


def apply(repo):
    ok = {r["to"].lower(): r for r in load(os.path.join(repo, "data", "owner_names.csv")) if r["status"] == "ok"}
    changed, files = 0, {}
    for f, q, r in open_s1(repo):
        o = ok.get(r["to"].strip().lower())
        if not o: continue
        body = r.get("body", "")
        new = re.sub(r"\AHi [^\n,]* team,", f"Hi {o['first_name']},", body, count=1)
        if new != body:
            r["body"] = new; changed += 1; files[f] = q
    for f, q in files.items():
        with open(f, "w", encoding="utf-8", newline="\n") as fh: json.dump(q, fh, indent=2, ensure_ascii=False); fh.write("\n")
    print(f"greetings changed: {changed} in {len(files)} queue files")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--repo", default="."); a.add_argument("cmd", choices=["find", "apply"])
    a.add_argument("--lists", nargs="*", help="prospect list CSVs (globs) holding each firm's website")
    x = a.parse_args()
    if x.lists: LISTS[:] = x.lists
    if x.cmd == "find": asyncio.run(find(x.repo, datetime.date.today().isoformat()))
    else: apply(x.repo)
