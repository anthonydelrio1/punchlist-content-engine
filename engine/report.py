"""Builds a self-contained HTML dashboard from data/*.csv.
Attention metrics come from metrics.csv (Metricool export or connector pull).
Commercial metrics come from leads.csv (logged per DM/call). Nothing is estimated:
empty data shows as 0 / '—'."""
import csv, html
from pathlib import Path


def _rows(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _n(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _yes(v):
    return str(v).strip().lower() in ("yes", "y", "true", "1")


def build(root: Path, out: Path, since: str = ""):
    content = _rows(root / "data/content.csv")
    leads = [l for l in _rows(root / "data/leads.csv") if l["date"] >= since]
    metrics = [m for m in _rows(root / "data/metrics.csv") if m["date_pulled"] >= since]

    # latest metrics row per content item+platform
    latest = {}
    for m in metrics:
        k = (m["content_id"], m["platform"])
        if k not in latest or m["date_pulled"] > latest[k]["date_pulled"]:
            latest[k] = m

    funnel = [
        ("DMs / inquiries", len(leads)),
        ("Qualified", sum(_yes(l["qualified"]) for l in leads)),
        ("Calls booked", sum(_yes(l["call_booked"]) for l in leads)),
        ("Calls held", sum(_yes(l["showed"]) for l in leads)),
        ("Opportunities", sum(_yes(l["opportunity"]) for l in leads)),
        ("Closed", sum(_yes(l["closed"]) for l in leads)),
        ("Closed revenue $", f'{sum(_n(l.get("deal_value")) for l in leads if _yes(l["closed"])):,.0f}'),
    ]
    unattributed = sum(1 for l in leads if not l["source_content_id"])
    plat_dms = sum(_n(m.get("dms")) for m in latest.values())
    platforms = {}
    for m in latest.values():
        d = platforms.setdefault(m["platform"], {"reach": 0, "saves": 0, "shares": 0, "views": 0})
        for k in d: d[k] += _n(m.get(k))
    reach_total = sum(_n(m["reach"]) for m in latest.values())
    q = funnel[1][1]
    q_per_k = f"{q / reach_total * 1000:.2f}" if reach_total else "—"

    body = []
    for c in sorted(content, key=lambda r: int(r["day"] or 0)):
        ms = [m for (cid, _), m in latest.items() if cid == c["id"]]
        reach = sum(_n(m["reach"]) for m in ms)
        saves = sum(_n(m["saves"]) for m in ms)
        shares = sum(_n(m["shares"]) for m in ms)
        cl = [l for l in leads if l["source_content_id"] == c["id"]]
        cq = sum(_yes(l["qualified"]) for l in cl)
        cb = sum(_yes(l["call_booked"]) for l in cl)
        rate = lambda x: f"{x / reach * 100:.1f}%" if reach else "—"
        body.append(
            f"<tr><td>{c['day']}</td><td>{html.escape(c['id'])}</td><td>{html.escape(c['title'])}</td>"
            f"<td>{html.escape(c['pillar'])}</td><td>{html.escape(c['status'])}</td><td>{int(reach) or '—'}</td>"
            f"<td>{rate(saves)}</td><td>{rate(shares)}</td><td>{len(cl)}</td><td>{cq}</td><td>{cb}</td></tr>")

    by_ind = {}
    for l in leads:
        by_ind[l["industry"] or "unknown"] = by_ind.get(l["industry"] or "unknown", 0) + 1
    ind_rows = "".join(f"<tr><td>{html.escape(k)}</td><td>{v}</td></tr>" for k, v in sorted(by_ind.items(), key=lambda x: -x[1])) \
        or "<tr><td colspan=2>No leads logged yet</td></tr>"
    tiles = "".join(f"<div class=tile><div class=v>{v}</div><div class=k>{k}</div></div>" for k, v in funnel)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Punchlist Content Dashboard</title><style>
body{{font:14px/1.45 Inter,system-ui,sans-serif;margin:24px;color:#0F1B2D;background:#F6F3EE}}
h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:16px;margin:28px 0 8px}} .sub{{color:#5b6577}}
.tiles{{display:flex;flex-wrap:wrap;gap:10px}} .tile{{background:#fff;border-radius:10px;padding:12px 16px;min-width:110px}}
.v{{font-size:24px;font-weight:700}} .k{{color:#5b6577;font-size:12px}}
table{{border-collapse:collapse;width:100%;background:#fff;border-radius:10px;overflow:hidden}}
th,td{{padding:7px 9px;border-bottom:1px solid #eee;text-align:left;font-size:13px}} th{{background:#0F1B2D;color:#fff}}
</style></head><body>
<h1>Punchlist Content Dashboard</h1><div class=sub>Commercial outcomes first. Qualified leads per 1K reach: <b>{q_per_k}</b> · sum of reach across platforms (not unique people): {int(reach_total)} · window: {since or "all time"}<br>
DMs logged in leads.csv (authoritative): {len(leads)} · platform-reported DMs: {int(plat_dms)} · unattributed leads: {unattributed}</div>
<h2>Commercial funnel</h2><div class=tiles>{tiles}</div>
<h2>Content performance</h2><table><tr><th>Day</th><th>ID</th><th>Title</th><th>Pillar</th><th>Status</th><th>Reach</th><th>Save rate</th><th>Share rate</th><th>DMs</th><th>Qualified</th><th>Booked</th></tr>{''.join(body)}</table>
<h2>By platform</h2><table><tr><th>Platform</th><th>Reach</th><th>Views</th><th>Saves</th><th>Shares</th></tr>{"".join(f"<tr><td>{html.escape(k)}</td><td>{int(v['reach'])}</td><td>{int(v['views'])}</td><td>{int(v['saves'])}</td><td>{int(v['shares'])}</td></tr>" for k,v in platforms.items()) or "<tr><td colspan=5>No metrics pulled yet</td></tr>"}</table>
<h2>Leads by industry (audience quality)</h2><table><tr><th>Industry</th><th>Leads</th></tr>{ind_rows}</table>
<p class=sub>Sources: data/metrics.csv (platform analytics), data/leads.csv (logged DMs and calls). Empty values are shown as — and never estimated.</p>
</body></html>""", encoding="utf-8")
