"""Cross-check prospects across Jobsite (JSI), Austin Signage (ASI) and Texas Flooring (TFI). Read-only.

User, Dec 4: run daily in the close-out so no prospect gets email from two businesses. Matches on exact email,
non-free-mail domain (emails and websites) and normalized company name, across each business's lists, queues,
ledgers and the shared Sender Log. Never writes to ASI's or TFI's files.

  PY -I ops/routines/tools/crosscheck_businesses.py --out <scratch>\\crosscheck_<today>.csv
     [--jsi <repo>] [--asi <repo>] [--tfi <dir>]

Exit 0: no JSI overlap. Exit 2: a JSI prospect (email or domain) also appears in ASI or TFI; the JSI rows are listed
as "JSI-HOLD" lines: hold any queued or drafted JSI record for them (the other business found or wrote it first unless
JSI already sent). ASI-TFI overlaps are reported as counts only (theirs to settle).
"""
import argparse, csv, glob, json, os, re, sys
from collections import defaultdict

csv.field_size_limit(10**8)
_ap = argparse.ArgumentParser()
_ap.add_argument("--out", required=True)
_ap.add_argument("--jsi", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
_ap.add_argument("--asi", default=r"D:\Workspace\austin-signage-repo")
_ap.add_argument("--tfi", default=r"D:\Workspace\flooring-pilot")
_args = _ap.parse_args()
JSI, ASI, TFI = _args.jsi, _args.asi, _args.tfi
for _n, _p in (("ASI", ASI), ("TFI", TFI)):
    if not os.path.isdir(_p):
        print(f"WARNING: {_n} folder not found ({_p}); its prospects were not checked")
EMAIL = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
FREE = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "aol.com", "icloud.com", "live.com", "msn.com",
        "att.net", "sbcglobal.net", "comcast.net", "me.com", "ymail.com", "protonmail.com", "verizon.net", "mail.com"}
OURS = {"asterfieldgroup.com", "claimcascade.com", "asterfield.com"}
ALIAS_BIZ = {"sites@asterfieldgroup.com": "JSI", "dfwjobsite@asterfieldgroup.com": "JSI", "sajobsite@asterfieldgroup.com": "JSI",
             "fieldwork@asterfieldgroup.com": "ASI", "houston@asterfieldgroup.com": "ASI", "dfw@asterfieldgroup.com": "ASI",
             "sanantonio@asterfieldgroup.com": "ASI", "flooring@asterfieldgroup.com": "TFI"}
SKIP_DOM = OURS | {"example.com", "sentry.io", "wixpress.com", "domain.com", "email.com", "godaddy.com", "squarespace.com"}

def dom(x):
    x = x.lower().strip()
    if "@" in x: x = x.split("@", 1)[1]
    x = re.sub(r"^https?://", "", x).split("/")[0].split(":")[0]
    return x[4:] if x.startswith("www.") else x

def norm_co(n):
    n = re.sub(r"[^a-z0-9 ]", " ", (n or "").lower())
    n = re.sub(r"\b(llc|inc|ltd|lp|co|corp|corporation|company|the|l l c|of texas|tx)\b", " ", n)
    return " ".join(n.split())

# per business: email -> set(status), domain -> set(status), company -> set(status)
data = {b: {"email": defaultdict(set), "domain": defaultdict(set), "co": defaultdict(set), "src": defaultdict(set)} for b in ("JSI", "ASI", "TFI")}

def add(b, status, email=None, site=None, company=None, src=""):
    d = data[b]
    if email:
        for e in EMAIL.findall(email):
            e = e.lower().strip(".")
            dm = dom(e)
            if dm in SKIP_DOM or e.endswith((".png", ".jpg", ".webp")): continue
            d["email"][e].add(status); d["src"][e].add(src)
            if dm not in FREE:
                d["domain"][dm].add(status); d["src"][dm].add(src)
    if site:
        dm = dom(site)
        if dm and "." in dm and dm not in SKIP_DOM | FREE and not dm.endswith(("texas.gov", "google.com", "facebook.com", "yelp.com")):
            d["domain"][dm].add(status); d["src"][dm].add(src)
    if company:
        c = norm_co(company)
        if len(c) >= 4: d["co"][c].add(status)

def rows(path):
    try:
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
            yield from csv.DictReader(f)
    except FileNotFoundError:
        return

# ---- JSI
for p in glob.glob(JSI + r"\data\hauler_list_*.csv"):
    for r in rows(p):
        st = "sent" if re.search(r"S1 sent|Replied|S2|S5|Declined|opt", r.get("outreach_status", ""), re.I) else "listed"
        add("JSI", st, r.get("email", "") + " " + r.get("site_emails", ""), r.get("domain"), r.get("company"), os.path.basename(p))
for r in rows(JSI + r"\data\send_ledger.csv"):
    add("JSI", "sent", r.get("to"), None, r.get("company"), "send_ledger")
for p in glob.glob(JSI + r"\ops\queue\*.json"):
    for rec in json.load(open(p, encoding="utf-8"))["records"]:
        st = "sent" if rec.get("status") in ("sent_confirmed", "sent") else ("queued" if rec.get("status") in ("queued", "drafted", "deferred") else "listed")
        add("JSI", st, rec.get("to"), None, rec.get("company"), os.path.basename(p))
for p in glob.glob(JSI + r"\data\to_verify_*.csv"):
    for r in rows(p): add("JSI", "listed", r.get("email"), None, r.get("company"), os.path.basename(p))

# ---- ASI
for name in ("master_prospect_list.csv", "adjacent_trades_list.csv"):
    for r in rows(ASI + "\\data\\" + name):
        st = "sent" if re.search(r"sent|replied|declined|opt|form", r.get("outreach_status", ""), re.I) else "listed"
        add("ASI", st, (r.get("email_primary") or "") + " " + (r.get("email_alternates") or ""), r.get("website"), r.get("company"), name)
for r in rows(ASI + r"\data\send_ledger.csv"):
    add("ASI", "sent", r.get("to"), r.get("form_url"), r.get("company"), "send_ledger")
for p in glob.glob(ASI + r"\ops\queue\*.json"):
    try: recs = json.load(open(p, encoding="utf-8"))["records"]
    except Exception: continue
    for rec in recs:
        st = "sent" if str(rec.get("status", "")).startswith("sent") else ("queued" if rec.get("status") in ("queued", "drafted", "deferred") else "listed")
        add("ASI", st, rec.get("to"), None, rec.get("company"), "queue")

# ---- TFI
for r in rows(TFI + r"\tracker\suppliers.csv"):
    st = "sent" if (r.get("first_contact_date") or "").strip() else "listed"
    add("TFI", st, r.get("email"), (r.get("source_url") or "") or r.get("contact_form_url"), r.get("business"), "suppliers")
for r in rows(TFI + r"\tracker\outreach_log.csv"):
    v = r.get("recipient_address_or_url", "")
    if (r.get("result") or "").strip().lower() not in ("sent", ""):
        continue   # skipped or failed rows (e.g. the Sender's one-company SKIP) are not contact
    add("TFI", "sent", v if "@" in v else None, None if "@" in v else v, r.get("recipient_business"), "outreach_log")
for p in glob.glob(TFI + r"\outbox\*.json"):
    try: j = json.load(open(p, encoding="utf-8"))
    except Exception: continue
    for e in (j.get("entries") or j.get("records") or []):
        add("TFI", "queued", e.get("to"), None, e.get("company") or e.get("business"), os.path.basename(p))

# ---- Shared Sender Log (every live send by any business, keyed by from alias)
logs = sorted(glob.glob(TFI + r"\outbox\scratch\*\sender_log*.csv"), key=os.path.getmtime)
if logs:
    for r in rows(logs[-1]):
        if r.get("mode") == "LIVE" and r.get("result") == "SENT":
            b = ALIAS_BIZ.get((r.get("from") or "").lower())
            if b: add(b, "sent", r.get("to"), None, None, "sender_log")

RANK = {"sent": 3, "queued": 2, "listed": 1}
def best(s): return max(s, key=RANK.get) if s else ""

out = []
pairs = [("JSI", "ASI"), ("JSI", "TFI"), ("ASI", "TFI")]
for a, b in pairs:
    for kind in ("email", "domain"):
        for k in sorted(set(data[a][kind]) & set(data[b][kind])):
            out.append({"pair": f"{a}-{b}", "match": kind, "key": k, a: best(data[a][kind][k]), b: best(data[b][kind][k]),
                        "sources": "; ".join(sorted(data[a]["src"][k]))[:80] + " | " + "; ".join(sorted(data[b]["src"][k]))[:80]})
    for k in sorted(set(data[a]["co"]) & set(data[b]["co"])):
        out.append({"pair": f"{a}-{b}", "match": "company", "key": k, a: best(data[a]["co"][k]), b: best(data[b]["co"][k]), "sources": ""})

for b in data: print(b, "emails", len(data[b]["email"]), "domains", len(data[b]["domain"]), "companies", len(data[b]["co"]))
print("sender log:", logs[-1] if logs else None)
fields = ["pair", "match", "key", "JSI", "ASI", "TFI", "sources"]
with open(_args.out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(out)
both_sent = [o for o in out if sum(1 for b in ("JSI", "ASI", "TFI") if o.get(b) == "sent") >= 2]
active = [o for o in out if sum(1 for b in ("JSI", "ASI", "TFI") if o.get(b) in ("sent", "queued")) >= 2]
print("overlaps", len(out), "| both sides sent", len(both_sent), "| both sides sent or queued", len(active))
jsi_hits = [o for o in out if o["pair"].startswith("JSI") and o["match"] in ("email", "domain")]
jsi_names = [o for o in out if o["pair"].startswith("JSI") and o["match"] == "company"]
for o in jsi_hits:
    print("JSI-HOLD", o["match"], o["key"], {b: o.get(b) for b in ("JSI", "ASI", "TFI") if o.get(b)}, o["sources"])
for o in jsi_names:
    print("JSI-NAME (check by hand; same name, different address)", o["key"], {b: o.get(b) for b in ("JSI", "ASI", "TFI") if o.get(b)})
other = [o for o in out if o["pair"] == "ASI-TFI"]
print("ASI-TFI overlaps (theirs to settle):", len(set(o["key"] for o in other if o["match"] != "company")),
      "keys;", len([o for o in other if o["match"] == "domain" and o.get("ASI") == "sent" and o.get("TFI") == "sent"]), "domains with sends logged by both (the Sender skips the later one)")
sys.exit(2 if jsi_hits else 0)
