#!/usr/bin/env python3
"""Punchlist content engine CLI.

Usage:
  python3 engine/pl.py status                         # pipeline board
  python3 engine/pl.py set <id> <STATUS> [--note TEXT]
  python3 engine/pl.py approve <id> --by NAME         # owner approval gate
  python3 engine/pl.py queue                          # approved items ready for Metricool
  python3 engine/pl.py payload <id> --when ISO --networks instagram,tiktok
  python3 engine/pl.py add-lead --content <id> --keyword K --industry I --revenue R [--qualified yes/no]
  python3 engine/pl.py report [--out reports/dashboard.html]

Data lives in data/*.csv (open in Sheets/Excel). No credentials are stored here:
publishing goes through the Metricool connector, called by Claude, after approval.
"""
import argparse, csv, datetime as dt, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CONTENT = DATA / "content.csv"
LEADS = DATA / "leads.csv"
METRICS = DATA / "metrics.csv"

STATUSES = [
    "IDEA", "SCRIPTED", "OWNER_REVIEW_SCRIPT", "BLOCKED", "APPROVED_SCRIPT", "RECORDED",
    "EDITING", "OWNER_REVIEW_FINAL", "APPROVED", "SCHEDULED", "PUBLISHED", "ANALYZED",
]
# Statuses that may only be reached through `approve` (never via `set`).
GATED = {"APPROVED"}
# Statuses that require a prior owner approval.
NEEDS_APPROVAL = {"SCHEDULED", "PUBLISHED", "ANALYZED"}


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def write(path, fields, rows):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)  # atomic replace: no half-written CSVs


def find(rows, cid):
    for r in rows:
        if r["id"] == cid:
            return r
    sys.exit(f"error: no content item {cid!r}")


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def cmd_status(_):
    _, rows = read(CONTENT)
    width = max(len(r["title"]) for r in rows)
    for r in sorted(rows, key=lambda r: int(r["day"] or 0)):
        note = f"  ! {r['notes']}" if r["status"] == "BLOCKED" and r["notes"] else ""
        print(f"D{r['day']:>2} {r['id']:<8} {r['format']:<8} {r['title']:<{width}} {r['status']}{note}")
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("\n" + " · ".join(f"{k}: {v}" for k, v in counts.items()))


def cmd_set(a):
    status = a.status.upper()
    if status not in STATUSES:
        sys.exit(f"error: unknown status {status}. Valid: {', '.join(STATUSES)}")
    if status in GATED:
        sys.exit("error: use `approve <id> --by NAME` to approve; approval cannot be set directly")
    fields, rows = read(CONTENT)
    r = find(rows, a.id)
    if status in NEEDS_APPROVAL and not r["approved_by"]:
        sys.exit(f"error: {a.id} has no owner approval; cannot move to {status}")
    r["status"] = status
    if a.note is not None:
        r["notes"] = a.note
    write(CONTENT, fields, rows)
    print(f"{a.id} -> {status}")


def cmd_approve(a):
    fields, rows = read(CONTENT)
    r = find(rows, a.id)
    if r["status"] not in ("OWNER_REVIEW_FINAL", "OWNER_REVIEW_SCRIPT"):
        sys.exit(f"error: {a.id} is {r['status']}; only items in OWNER_REVIEW_* can be approved")
    if r["status"] == "OWNER_REVIEW_SCRIPT":
        r["status"] = "APPROVED_SCRIPT"  # script approval; final cut still needs review
    else:
        r["status"] = "APPROVED"
        r["approved_by"], r["approved_at"] = a.by, now()
    write(CONTENT, fields, rows)
    print(f"{a.id} -> {r['status']} (by {a.by})")


def cmd_queue(_):
    _, rows = read(CONTENT)
    ready = [r for r in rows if r["status"] == "APPROVED" and r["approved_by"]]
    if not ready:
        print("Publishing queue is empty (nothing has final owner approval).")
    for r in ready:
        print(f"{r['id']}  {r['title']}  final={r['final_file'] or 'MISSING'}  thumb={r['thumbnail_file'] or 'MISSING'}")


def cmd_payload(a):
    """Build the post data Claude passes to Metricool's createScheduledPost tool.
    Refuses anything without final owner approval or without a final file."""
    _, rows = read(CONTENT)
    r = find(rows, a.id)
    if r["status"] != "APPROVED" or not r["approved_by"]:
        sys.exit(f"error: {a.id} is not owner-approved ({r['status']}); refusing to build a publish payload")
    if not r["final_file"]:
        sys.exit(f"error: {a.id} has no final_file")
    cap_path = ROOT / "captions" / f"{a.id}.txt"
    if not cap_path.exists():
        sys.exit(f"error: caption file missing: {cap_path.relative_to(ROOT)}")
    payload = {
        "content_id": a.id,
        "publish_at": a.when,
        "networks": a.networks.split(","),
        "text": cap_path.read_text(encoding="utf-8").strip(),
        "media_file": r["final_file"],
        "thumbnail_file": r["thumbnail_file"],
        "note": "Media must be uploaded to a public URL before Metricool can attach it. Claude fills blogId from getBrandSettings.",
    }
    print(json.dumps(payload, indent=2))


def cmd_add_lead(a):
    fields, rows = read(LEADS)
    _, content = read(CONTENT)
    if a.content and a.content not in {c["id"] for c in content}:
        sys.exit(f"error: unknown content id {a.content}")
    lead = {k: "" for k in fields}
    lead.update(lead_id=f"L{len(rows) + 1:04d}", date=dt.date.today().isoformat(), source_content_id=a.content or "",
                channel=a.channel, keyword=a.keyword or "", name_or_handle=a.handle or "", industry=a.industry or "",
                revenue_range=a.revenue or "", qualified=a.qualified or "")
    rows.append(lead)
    write(LEADS, fields, rows)
    print(f"added {lead['lead_id']}")


def cmd_report(a):
    from report import build  # local module
    out = ROOT / a.out
    build(ROOT, out)
    print(f"wrote {out.relative_to(ROOT)}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("status").set_defaults(f=cmd_status)
    x = s.add_parser("set"); x.add_argument("id"); x.add_argument("status"); x.add_argument("--note"); x.set_defaults(f=cmd_set)
    x = s.add_parser("approve"); x.add_argument("id"); x.add_argument("--by", required=True); x.set_defaults(f=cmd_approve)
    s.add_parser("queue").set_defaults(f=cmd_queue)
    x = s.add_parser("payload"); x.add_argument("id"); x.add_argument("--when", required=True)
    x.add_argument("--networks", default="instagram"); x.set_defaults(f=cmd_payload)
    x = s.add_parser("add-lead"); x.add_argument("--content"); x.add_argument("--channel", default="instagram_dm")
    x.add_argument("--keyword"); x.add_argument("--handle"); x.add_argument("--industry"); x.add_argument("--revenue")
    x.add_argument("--qualified", choices=["yes", "no"]); x.set_defaults(f=cmd_add_lead)
    x = s.add_parser("report"); x.add_argument("--out", default="reports/dashboard.html"); x.set_defaults(f=cmd_report)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main()
