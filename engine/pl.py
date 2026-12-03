#!/usr/bin/env python3
"""Punchlist content engine CLI.

  python3 engine/pl.py status
  python3 engine/pl.py gates                          # launch blockers
  python3 engine/pl.py gate <name> CLOSED --note "..." # owner confirmed a gate is resolved
  python3 engine/pl.py set <id> <STATUS> [--note TEXT]
  python3 engine/pl.py approve <id> --by NAME          # only names in data/approvers.txt; only when the owner said so
  python3 engine/pl.py queue
  python3 engine/pl.py payload <id> --when ISO --brand-label LABEL --networks instagram
  python3 engine/pl.py add-lead --keyword K [--industry I --revenue R --qualified yes]
  python3 engine/pl.py report

Rules enforced here (see tests/run_tests.sh):
  * status changes follow TRANSITIONS; APPROVED/APPROVED_SCRIPT only via `approve`
  * approval needs an approver from data/approvers.txt, no open [BRACKETS] in caption
  * final approval stores sha256 of final file + caption; payload refuses if either changed
  * rolling back an approved item clears its approval
  * payload refuses while any launch gate is OPEN, or if the Metricool brand is not "Punchlist Media"
"""
import argparse, csv, datetime as dt, hashlib, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CONTENT, LEADS, METRICS, GATES = (DATA / n for n in ("content.csv", "leads.csv", "metrics.csv", "launch-gates.csv"))
REQUIRED_BRAND = "Punchlist Media"
REVENUE_BUCKETS = ["<500K", "500K-1M", "1M-5M", "5M-20M", "20M+"]

TRANSITIONS = {
    "IDEA": {"SCRIPTED", "BLOCKED"},
    "SCRIPTED": {"OWNER_REVIEW_SCRIPT", "BLOCKED"},
    "OWNER_REVIEW_SCRIPT": {"SCRIPTED", "BLOCKED"},          # approve -> APPROVED_SCRIPT
    "BLOCKED": {"SCRIPTED", "OWNER_REVIEW_SCRIPT"},
    "APPROVED_SCRIPT": {"RECORDED", "SCRIPTED", "BLOCKED"},
    "RECORDED": {"EDITING"},
    "EDITING": {"OWNER_REVIEW_FINAL"},
    "OWNER_REVIEW_FINAL": {"EDITING"},                       # approve -> APPROVED
    "APPROVED": {"SCHEDULED", "EDITING"},
    "SCHEDULED": {"PUBLISHED", "APPROVED"},
    "PUBLISHED": {"ANALYZED"},
    "ANALYZED": set(),
}
STATUSES = list(TRANSITIONS)


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def write(path, fields, rows):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(rows)
    tmp.replace(path)


def die(msg):
    sys.exit(f"error: {msg}")


def find(rows, cid):
    for r in rows:
        if r["id"] == cid:
            return r
    die(f"no content item {cid!r}")


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def approvers():
    p = DATA / "approvers.txt"
    if not p.exists():
        return set()
    txt = p.read_text().split(":", 1)[-1]
    return {n.strip().lower() for n in txt.split(",") if n.strip()}


def caption_path(cid):
    return ROOT / "captions" / f"{cid}.txt"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def fingerprint(r):
    parts = []
    for p in (ROOT / r["final_file"] if r["final_file"] else None, caption_path(r["id"])):
        if p is None or not p.exists():
            return None
        parts.append(sha(p))
    return "-".join(parts)


def open_gates():
    if not GATES.exists():
        return []
    return [g for g in read(GATES)[1] if g["status"].upper() != "CLOSED"]


# ---------------- commands ----------------
def cmd_status(_):
    _, rows = read(CONTENT)
    width = max(len(r["title"]) for r in rows)
    for r in sorted(rows, key=lambda r: int(r["day"] or 0)):
        note = f"  ! {r['notes']}" if r["status"] == "BLOCKED" and r["notes"] else ""
        print(f"D{r['day']:>2} {r['id']:<8} {r['format']:<8} {r['cta_keyword']:<10} {r['title']:<{width}} {r['status']}{note}")
    g = open_gates()
    if g:
        print(f"\nLAUNCH BLOCKED by {len(g)} open gate(s): " + ", ".join(x["gate"] for x in g) + "  (pl.py gates)")


def cmd_gates(_):
    for g in read(GATES)[1]:
        print(f"{g['status']:<7} {g['gate']:<20} {g['owner_action']}")


def cmd_gate(a):
    fields, rows = read(GATES)
    for g in rows:
        if g["gate"] == a.name:
            g["status"] = a.state.upper()
            if a.note:
                g["notes"] = f"{a.note} ({now()})"
            write(GATES, fields, rows)
            print(f"{a.name} -> {g['status']}")
            return
    die(f"no gate {a.name}")


def cmd_set(a):
    status = a.status.upper()
    if status not in STATUSES:
        die(f"unknown status {status}. Valid: {', '.join(STATUSES)}")
    fields, rows = read(CONTENT)
    r = find(rows, a.id)
    if status not in TRANSITIONS[r["status"]]:
        die(f"{a.id}: {r['status']} -> {status} is not allowed (allowed: {', '.join(sorted(TRANSITIONS[r['status']])) or 'none'}; approvals use `approve`)")
    if r["status"] == "APPROVED" and status == "EDITING":
        r["approved_by"] = r["approved_at"] = r["approval_hash"] = ""   # rollback clears approval
    if status in ("SCRIPTED", "BLOCKED") and r["status"] == "APPROVED_SCRIPT":
        r["script_approved_by"] = ""
    r["status"] = status
    if a.note is not None:
        r["notes"] = a.note
    write(CONTENT, fields, rows)
    print(f"{a.id} -> {status}")


def cmd_approve(a):
    if a.by.strip().lower() not in approvers():
        die(f"{a.by!r} is not an approver (data/approvers.txt). Only record an approval the owner gave explicitly.")
    fields, rows = read(CONTENT)
    r = find(rows, a.id)
    cap = caption_path(a.id)
    if cap.exists() and re.search(r"\[[A-Z]", cap.read_text()):
        die(f"{a.id}: caption still has [BRACKETS] to fill")
    if r["status"] == "OWNER_REVIEW_SCRIPT":
        r["status"], r["script_approved_by"] = "APPROVED_SCRIPT", f"{a.by} {now()}"
    elif r["status"] == "OWNER_REVIEW_FINAL":
        fp = fingerprint(r)
        if not fp:
            die(f"{a.id}: final file or caption missing; nothing to approve")
        r["status"], r["approved_by"], r["approved_at"], r["approval_hash"] = "APPROVED", a.by, now(), fp
    else:
        die(f"{a.id} is {r['status']}; only OWNER_REVIEW_SCRIPT or OWNER_REVIEW_FINAL items can be approved")
    write(CONTENT, fields, rows)
    print(f"{a.id} -> {r['status']} (by {a.by})")


def cmd_queue(_):
    _, rows = read(CONTENT)
    ready = [r for r in rows if r["status"] == "APPROVED" and r["approved_by"]]
    print("\n".join(f"{r['id']}  {r['title']}  final={r['final_file']}" for r in ready) or "Publishing queue is empty.")
    if open_gates():
        print("NOTE: launch gates open — payloads will be refused (pl.py gates)")


def cmd_payload(a):
    """Post data for Metricool's createScheduledPostForReview. Claude must pass the brand label it got from
    getBrandSettings; anything but 'Punchlist Media' is refused (the account also holds Sugar Stoop Bakery)."""
    if a.brand_label.strip() != REQUIRED_BRAND:
        die(f"brand {a.brand_label!r} is not {REQUIRED_BRAND!r}; refusing (never post Punchlist content to another brand)")
    gates = open_gates()
    if gates:
        die("launch gates open: " + ", ".join(g["gate"] for g in gates))
    _, rows = read(CONTENT)
    r = find(rows, a.id)
    if r["status"] != "APPROVED" or not r["approved_by"]:
        die(f"{a.id} is not owner-approved ({r['status']})")
    if fingerprint(r) != r["approval_hash"]:
        die(f"{a.id}: final file or caption changed since approval — needs re-approval")
    print(json.dumps({
        "endpoint": "createScheduledPostForReview (fallback createScheduledPost only if owner authorized auto-publishing)",
        "brand_label": REQUIRED_BRAND, "content_id": a.id, "publish_at": a.when, "networks": a.networks.split(","),
        "text": caption_path(a.id).read_text(encoding="utf-8").strip(),
        "media_file": r["final_file"], "thumbnail_file": r["thumbnail_file"], "approval_hash": r["approval_hash"],
    }, indent=2))


def cmd_add_lead(a):
    fields, rows = read(LEADS)
    _, content = read(CONTENT)
    by_kw = {c["cta_keyword"].upper(): c["id"] for c in content}
    src = a.content or by_kw.get((a.keyword or "").upper(), "")
    if a.content and a.content not in {c["id"] for c in content}:
        die(f"unknown content id {a.content}")
    if a.revenue and a.revenue not in REVENUE_BUCKETS:
        die(f"revenue must be one of {REVENUE_BUCKETS}")
    if not src:
        print("warning: lead not attributed to any content (unknown keyword)", file=sys.stderr)
    nums = [int(x["lead_id"][1:]) for x in rows if x["lead_id"][1:].isdigit()]
    lead = {k: "" for k in fields}
    lead.update(lead_id=f"L{(max(nums) if nums else 0) + 1:04d}", date=dt.date.today().isoformat(), source_content_id=src,
                channel=a.channel, keyword=(a.keyword or "").upper(), name_or_handle=a.handle or "", industry=a.industry or "",
                revenue_range=a.revenue or "", qualified=a.qualified or "")
    rows.append(lead)
    write(LEADS, fields, rows)
    print(f"added {lead['lead_id']} (content: {src or 'unattributed'})")


def cmd_report(a):
    from report import build
    out = ROOT / a.out
    build(ROOT, out, a.since)
    print(f"wrote {out.relative_to(ROOT)}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("status").set_defaults(f=cmd_status)
    s.add_parser("gates").set_defaults(f=cmd_gates)
    x = s.add_parser("gate"); x.add_argument("name"); x.add_argument("state", choices=["OPEN", "CLOSED", "open", "closed"])
    x.add_argument("--note"); x.set_defaults(f=cmd_gate)
    x = s.add_parser("set"); x.add_argument("id"); x.add_argument("status"); x.add_argument("--note"); x.set_defaults(f=cmd_set)
    x = s.add_parser("approve"); x.add_argument("id"); x.add_argument("--by", required=True); x.set_defaults(f=cmd_approve)
    s.add_parser("queue").set_defaults(f=cmd_queue)
    x = s.add_parser("payload"); x.add_argument("id"); x.add_argument("--when", required=True)
    x.add_argument("--brand-label", required=True); x.add_argument("--networks", default="instagram"); x.set_defaults(f=cmd_payload)
    x = s.add_parser("add-lead"); x.add_argument("--content"); x.add_argument("--channel", default="instagram_dm")
    x.add_argument("--keyword"); x.add_argument("--handle"); x.add_argument("--industry"); x.add_argument("--revenue")
    x.add_argument("--qualified", choices=["yes", "no"]); x.set_defaults(f=cmd_add_lead)
    x = s.add_parser("report"); x.add_argument("--out", default="reports/dashboard.html"); x.add_argument("--since", default="")
    x.set_defaults(f=cmd_report)
    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main()
