# Phase 0 — AI Operating System: Audit and Architecture
Date: 2026-12-18 · Status: AUDIT COMPLETE (read-only) · Architecture PROPOSED, awaiting owner approval
Nothing was changed, deployed, connected or written to any external system during this audit.

## 1. What exists today (evidence: repo inspection, `bash tests/run_tests.sh`, tool list)

| Area | Finding | Status |
|---|---|---|
| Repo | `punchlist-content-engine`: 4 commits, branch `claude/sweet-mendel-1mzm6h`. A content/organic-acquisition system (strategy, research, Campaign 01, captions, carousels, dashboard). | Exists |
| Engine | `engine/pl.py` (257 lines): CSV-backed tracker, state machine, approval gate (approver allowlist, sha256 of final file + caption), launch gates, brand guard. `video.py`, `render.py`, `report.py`. | Exists |
| Tests | `tests/run_tests.sh`: **26 pass, 1 fail** — `graphics render` fails because `playwright` is not importable in the test sandbox. Environment problem, not verified as a code bug. README claims 27/27. | **FAIL (1)** — README claim is stale in this environment |
| Agents | 6 in `.claude/agents/`: strategist, researcher, scriptwriter, editor, analyst, qa-auditor. Prompt files only: no IDs, versioning, tool allowlists, output schemas, KPIs or escalation fields. | Partial |
| Memory | Flat markdown/CSV. No source/confidence/expiry metadata, no conflict detection. Claude Code memory for this repo is empty. | Gap |
| Backend / DB / queue / audit log | None. CSV files are the system of record; no idempotency keys; no append-only audit trail. | Gap |
| Voice | None built. | Gap |
| Grok / xAI | No code. No `XAI`/`GROK` credential in this environment. Consumer-subscription vs API access is unknown. | Gap / unverified |
| Dashboard | Static report from sample data (`report.py`). Not a live command center. | Partial |
| Standing rules (CLAUDE.md) | No price/term/guarantee/results in public content; approvals only by owner in chat; Metricool brand must read exactly "Punchlist Media"; no credentials in repo. | Binding — carried into the OS |
| Open launch gates | site-reviews, site-month-to-month, funnel-guarantee, metricool-brand, delivery-scope (see `data/launch-gates.csv`). | Open |

## 2. Integration audit (what is *listed* ≠ what is *verified*)
Evidence is the connector list in this session. No connector was called, so every row is NOT TESTED for write paths.

| Spec item | Available here? | Notes |
|---|---|---|
| Metricool | Connector present | Prior test (2026-12-03): only brand was "Sugar Stoop Bakery"; no Punchlist brand. Posting untested. |
| HubSpot | Connector present | Candidate CRM. **Spec names GoHighLevel — no GHL connector exists here.** Which CRM is the system of record is an open question. |
| Gmail, Calendar, Drive, Sheets, Slack | Connectors present | Auth/scopes unverified. Gmail has send tools: must be gated at Level 2. |
| Meta Ads | **No connector** | Needs Marketing API + app review/token; not assumed. |
| YouTube, Instagram (direct) | **No connector** | Instagram only indirectly via Metricool. |
| Payments | **No connector** (Shopify only) | Level 3 by definition; read-only at most. |
| xAI / Grok API | No key, no connector | Requires an API account separate from any consumer subscription. Model IDs and pricing must be read from current xAI docs at Phase 3 and recorded with date — not hardcoded. |
| Voice | No audio device in this cloud container | Capture must run on the CEO's own machine. |

## 3. Constraint that shapes the design
This session runs in an ephemeral cloud container: no microphone, no persistent process, reclaimed when idle. Per spec §2A, it cannot be the production server. The always-on backend and the voice client must run somewhere durable (the CEO's computer or a small server). **That location is the one decision I need from you (section 7).**

## 4. Proposed architecture (simplest thing that meets the spec)
Extend the existing repo; do not replace it. Existing `pl.py` flows keep working and are migrated, not overwritten.

```
Voice client (CEO machine)  ─┐
Dashboard (web, local)      ─┼─►  Orchestrator API (single Python service)
CLI / Claude Code           ─┘        │
                                      ├─ SQLite (WAL): agents, tasks, deps, events(audit, append-only),
                                      │   approvals, facts(memory), idempotency_keys, model_usage
                                      ├─ Permission engine (L1 auto / L2 approval / L3 explicit; action+recipient+amount+content-hash bound)
                                      ├─ Model router ─► Claude, xAI Grok (registry file, no hardcoded IDs)
                                      └─ Tool registry ─► integrations (read-only first), each behind the permission engine
```
- **One service + SQLite**, stdlib-first. No microservices, no queue broker; a DB-backed task queue is enough at this scale.
- **Task state machine:** `CREATED → ASSIGNED → RUNNING → AWAITING_APPROVAL → COMPLETED | FAILED | CANCELLED`, plus `INTERRUPTED`. Transitions enforced in code, every transition written to the audit log. Reuses the approval-hash approach already proven in `pl.py`.
- **Idempotency:** each external action gets a key (hash of action+target+content); the executor refuses a second send of the same key.
- **Memory:** `facts` table with source, date, confidence, verified flag, review date; agents write *proposals*; a conflict creates a review item instead of overwriting. No secrets stored.
- **Security:** secrets only in environment/OS keychain, never in repo or DB; external text (web, email, docs) is wrapped as untrusted data and cannot change permissions; per-agent tool allowlists; rate limits.
- **Agent registry:** YAML per agent with the 12 required fields; the 6 existing agents are imported as the Marketing content team (no duplicates). Missing roles from the spec (Chief of Staff/COO, AI Ops Director, CFO, Exec Assistant, Fulfillment, Media Buyer, Sales/Funnel/Email/Webinar/VSL, Podcast, YouTube, Lead-magnet, Competitive intel) get defined in Phase 2/4, starting with a **small first cohort** rather than ~25 prompts that nothing exercises.
- **Voice (Phase 5, to evaluate not assume):** push-to-talk first (OS speech/Whisper-class local transcription + OS TTS); wake word ("Hey Punchlist") only if a maintained local detector tests well; visible mic indicator + hard mute. Skydive is treated as a separate desktop operator; no integration assumed.

## 5. Phase plan and gates
| Phase | Deliverable | Exit evidence |
|---|---|---|
| 0 | This document | Owner approval |
| 1 | Secure foundation: config, secrets handling, backup/restore of current repo + CSVs, CI test fix | Backup restored in a test; tests green |
| 2 | SQLite core: registry, tasks, state machine, audit log, approvals, memory, permission engine; migrate CSV tracker with data preserved | Acceptance tests 3, 6–9, 12, 13 |
| 3 | xAI integration + model router | Needs API key + verified docs; tests 10 |
| 4 | Chief of Staff delegation, consolidation | Tests 4–5 |
| 5 | Voice | Tests 1–2 on CEO hardware |
| 6 | Integrations, read-only first | Test 14 per account |
| 7 | Live dashboard | |
| 8 | Hardening, end-to-end report | |

## 6. Acceptance tests — current status
| # | Test | Status | Evidence |
|---|---|---|---|
| 1 | Voice captured/transcribed | NOT TESTED | No voice code, no mic here |
| 2 | Routed to correct agent | NOT TESTED | No router |
| 3 | Agent creates/completes task | NOT TESTED | Only CSV tracker for content items |
| 4–5 | Delegation / consolidation | NOT TESTED | |
| 6–7 | Interrupt / cancel | NOT TESTED | |
| 8 | Approval blocks action | PASS (content scope only) | `pl.py` approval + payload gate, in test suite |
| 9 | Duplicate execution prevented | NOT TESTED | No idempotency keys |
| 10 | Errors logged, recoverable | NOT TESTED | No audit log |
| 11 | Secrets not exposed | PASS (scan only partially) | CLAUDE.md rule; no credential found in files reviewed; full secret scan not yet run |
| 12 | Existing data preserved | NOT TESTED | Nothing migrated yet |
| 13 | Restart keeps history | NOT TESTED | |
| 14 | Integrations verified on real accounts | NOT TESTED | |

## 7. Risks, open items, and what I need from the owner
1. **Question (blocking Phase 1):** where should the always-on backend and voice client run — your own computer (Mac/Windows/Linux?) or a small cloud server? This determines deployment, mic access, and where secrets live.
2. Non-blocking, needed later: xAI API access (an API key created in the xAI console — not pasted into chat; I will request it through the secure credential flow), and which CRM is the system of record (HubSpot is connected; spec says GoHighLevel).
3. Fix the sandbox test failure (install Playwright or skip-with-notice) before relying on "27/27".
4. Existing owner decisions and open launch gates remain in force; the OS inherits them.
5. Documentation URLs and verification dates for xAI, Metricool, HubSpot, Gmail, Calendar, Drive, Sheets, Slack are **not yet collected**; they will be recorded per integration in Phases 3 and 6.

## 8. Approval requested
Approve (a) the architecture above and (b) Phase 1 scope: backup, config/secrets scaffolding, test fix — all inside this repo, no external connections.
