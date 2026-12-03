# Punchlist Media content engine — standing rules
Read strategy/decisions-log.md before any strategy or copy work.
- Never publish or schedule anything without owner approval recorded via `python3 engine/pl.py approve`.
- Public content never states price, term length, guarantees, or client results. Every CTA = book a call.
- The website's 16 reviews are coaching/other-business clients: never use them as Punchlist proof.
- Never invent statistics, quotes, testimonials, founder story details or API features. Mark unverified items.
- No credentials in this repo. Metricool is reached only through the Metricool connector.
- Metricool account also holds "Sugar Stoop Bakery" (brand id 7910697). Before ANY Metricool write, call getBrandSettings and use only the brand labeled exactly "Punchlist Media". Build posts with `pl.py payload --brand-label <label>` and send them with createScheduledPostForReview unless the owner has authorized auto-publishing in strategy/decisions-log.md.
- Approvals are recorded only when the owner explicitly approves in chat. Never approve on his behalf.
- Agents: .claude/agents/ (strategist, researcher, scriptwriter, editor, analyst, qa-auditor).
- Tests: `bash tests/run_tests.sh` must pass before committing engine changes.
