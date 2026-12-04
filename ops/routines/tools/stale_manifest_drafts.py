"""List old Jobsite manifest and prepared-batch drafts to delete. Read-only: prints draft IDs, deletes nothing.

User, Dec 4: the close-out deletes Jobsite's ASI-MANIFEST and JSI-PREPARED drafts whose send date is before
yesterday. Today's and yesterday's stay (the Sender sums the day's caps across manifests; the late reconcile reads
them), and so does anything for a later day. Only drafts whose decoded business is "Jobsite Intelligence" are listed;
ASI's and Flooring's manifests are theirs.

  PY -I ops/routines/tools/stale_manifest_drafts.py <list_drafts result .json> --today YYYY-MM-DD

Input: a saved list_drafts DRAFT_VIEW_FULL result for subject:(JSI-PREPARED OR ASI-MANIFEST).
Output: one "DELETE <draft id> <subject>" line per stale draft, "KEEP ..." lines, then a count.
"""
import argparse, base64, gzip, json, re, sys
from datetime import date, timedelta

BUSINESS = "Jobsite Intelligence"
SUBJ = re.compile(r"^(ASI-MANIFEST|JSI-PREPARED) v1 (\d{4}-\d{2}-\d{2}) ")


def decode_business(body):
    try:
        j = json.loads(gzip.decompress(base64.b64decode(re.sub(r"\s", "", body or ""))))
    except Exception:
        return None
    return (j.get("prepared") or j).get("business")


def stale(drafts, today):
    cutoff = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    out = []
    for d in drafts:
        m = SUBJ.match(d.get("subject") or "")
        if not m:
            continue
        body = d.get("plaintextBody") or re.sub(r"<[^>]+>", "", d.get("htmlBody") or "")
        if decode_business(body) != BUSINESS:
            continue
        out.append(("DELETE" if m.group(2) < cutoff else "KEEP", d["id"], d["subject"][:60]))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("drafts"); ap.add_argument("--today", required=True)
    a = ap.parse_args()
    rows = stale(json.load(open(a.drafts, encoding="utf-8")).get("drafts") or [], a.today)
    for r in rows:
        print(*r)
    print(f"delete {sum(r[0] == 'DELETE' for r in rows)}, keep {sum(r[0] == 'KEEP' for r in rows)}")
    sys.exit(0)
