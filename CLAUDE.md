# Punchlist Media content engine — standing rules
Read strategy/decisions-log.md before any strategy or copy work.
- Never publish or schedule anything without owner approval recorded via `python3 engine/pl.py approve`.
- Public content never states price, term length, guarantees, or client results. Every CTA = book a call.
- The website's 16 reviews are coaching/other-business clients: never use them as Punchlist proof.
- Never invent statistics, quotes, testimonials, founder story details or API features. Mark unverified items.
- No credentials in this repo. Metricool is reached only through the Metricool connector.
- Agents: .claude/agents/ (strategist, researcher, scriptwriter, editor, analyst, qa-auditor).
- Tests: `bash tests/run_tests.sh` must pass before committing engine changes.
