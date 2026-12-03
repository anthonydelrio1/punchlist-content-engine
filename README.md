# Punchlist Media — Content Engine

Content and organic acquisition system for Punch List Media (punchlistmedia.io). Mandate: `documentation/master-directive-v3.md`. Rules for Claude: `CLAUDE.md`. Owner decisions: `strategy/decisions-log.md`.

**Start here:** `python3 engine/pl.py status` · `python3 engine/pl.py gates` · `documentation/system-manual.md`

## Launch gates (content cannot be scheduled until all are CLOSED — enforced in code)
site-reviews · site-month-to-month · funnel-guarantee · metricool-brand · delivery-scope → see `data/launch-gates.csv`

## Definition of Done — status (2026-12-03)
| Deliverable | Status | Where |
|---|---|---|
| Business audit | COMPLETE AND TESTED (site fetched; findings confirmed by owner) | documentation/milestone-1-… |
| Market intelligence report | COMPLETE BUT NOT TESTED (Meta Ad Library and most of Reddit blocked) | research/*/summary.md |
| Competitor database | COMPLETE BUT NOT TESTED | research/competitors/competitors.csv |
| Meta Ad Library research | BLOCKED BY TECHNICAL LIMITATION (manual search list provided) | research/competitors/meta-ads.md |
| Voice-of-customer database | COMPLETE AND TESTED (5 quotes spot-checked word-for-word by QA) | research/voice-of-customer/voc.csv |
| Customer psychology map + messaging framework | COMPLETE BUT NOT TESTED | strategy/messaging-and-psychology.md |
| Industry prioritization | COMPLETE BUT NOT TESTED (several scores are labeled estimates) | research/industry-research/ |
| Positioning, content, account, conversion strategy | COMPLETE BUT NOT TESTED | strategy/strategy-v1.md (+ v1.1 corrections) |
| Alternative strategies (Audit Round 2) | COMPLETE | strategy/alternatives-round2.md |
| Campaign 01: 10 scripts, 5 hooks each, recording/editing, thumbnails, captions, CTAs, platforms, calendar | COMPLETE BUT NOT TESTED — awaiting owner review; 4 reels + 3 carousels blocked on owner input | campaigns/campaign-01-the-signed-job/ |
| Lead magnets promised in CTAs | COMPLETE BUT NOT TESTED | assets/lead-magnets/ |
| Instagram profile structure (bio, highlights, pinned) | COMPLETE BUT NOT TESTED | strategy/instagram-profile.md |
| Proof library | COMPLETE — intentionally empty (no verified client proof) + capture plan | proof-library/ |
| Production tracker + approval system | COMPLETE AND TESTED (27/27) | engine/pl.py, data/ |
| Video pipeline | COMPLETE AND TESTED on synthetic footage; NOT TESTED on real phone footage | engine/video.py |
| Automated transcription | BLOCKED BY TECHNICAL LIMITATION in the cloud workspace (model download blocked) — use `--srt` | engine/video.py |
| Templates (covers, carousels) | COMPLETE AND TESTED (rendered + visually checked); brand tokens PROVISIONAL | engine/render.py, brand/ |
| Analytics dashboard + reporting | COMPLETE AND TESTED on sample data | engine/report.py |
| Metricool capability assessment | COMPLETE AND TESTED (read-only) | integrations/metricool.md |
| Metricool integration / publishing test | AWAITING AUTHORIZATION (no Punchlist brand) | integrations/metricool.md |
| Agent team | COMPLETE (6 agents) | .claude/agents/ |
| Independent QA audit + corrections | COMPLETE — all Critical and High fixed or gated | reports/qa-2026-12-03.md |
| Final sign-off | COMPLETE | reports/final-signoff.md |

## Tests
`bash tests/run_tests.sh` — 27 end-to-end checks (approval gate, brand guard, launch gates, leads, dashboard, video modes, captions, graphics). Works from a fresh clone.
