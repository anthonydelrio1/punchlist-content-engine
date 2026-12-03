# Milestone 1 — Environment + Business Audit
Date: 2026-12-02 · Status: Phase 1 COMPLETE AND TESTED · Phase 2 IN PROGRESS (blocked on proof question)

## Phase 1 — Environment report
| Capability | Status | Evidence |
|---|---|---|
| Workspace | Cloud Linux, 2 CPU, 7.8 GB RAM, ~31 GB free. Empty — no existing repo. | `ls`, `free`, `df` |
| FFmpeg 6.1.1 / ffprobe | Available | `ffmpeg -version` |
| ImageMagick (convert) | Available | `which convert` |
| Python: PIL, OpenCV, pandas, openpyxl, Playwright | Available | `find_spec` |
| Transcription (faster-whisper) | Not installed; installable via pip (wheel downloaded OK) | `pip download faster-whisper` |
| Metricool connector | Authenticates. Only brand on account: **Sugar Stoop Bakery**. No Punchlist Media brand exists. | `getBrandSettings` |
| Metricool capabilities exposed | Create scheduled post, create post for review (approval flow, needs team plan), update, list scheduled, analytics, best time to post | tool list |
| Canva, Adobe | Connected (templates, design, video resize/quick-cut available) | tool list |
| HubSpot | Connected — candidate for lead/attribution tracking | tool list |
| Google Drive/Sheets, Slack | Connected | tool list |
| Artifact types | Data (dashboards), Design, Design System, Docs, Slides, Whiteboard | `list_types` |
| Raw footage access | None yet — footage must be uploaded or a computer folder connected | — |

## Phase 2 — Website audit (punchlistmedia.io, fetched 2026-12-02)
**What the site actually sells:** "Demand Capture Engineering" — Find, Show, Generate, Qualify, Book, Track. Managed, **month-to-month**. Trades listed: Kitchen & Bath, Roofing, Windows & Doors, HVAC, Solar, Siding, Flooring, Outdoor Living.
**Price:** not stated anywhere. **Guarantee (site + terms):** only for qualifying businesses, defined in the written agreement; site explicitly says results depend on market, offer, capacity, work quality.
**Funnel (go.punchlistmedia.io):** headline promises big-ticket kitchen inquiries "Every Day, Guaranteed" — inconsistent with site/terms. 7-step quiz.

### Discrepancies vs. the directive (need owner decisions)
1. **Proof:** 16 reviews, no names. ~12 are labeled as *lead-gen companies / agencies serving contractors*; only #5 (cabinet contractor) and #6 (contractor) read as home-service owners. On a page selling to contractors, this reads as contractor results. Compliance + credibility risk (FTC endorsement guidance: testimonials must reflect typical experience of the service being sold). → CRITICAL
2. **Price/term:** directive says ~$18K; site says month-to-month, no price. → HIGH
3. **Guarantee:** directive says "if it doesn't work, you don't pay"; site/terms don't say that; funnel says "Guaranteed" with no terms. → HIGH
4. **Booking step:** "Book a consultation" has no link; no visible tracking pixels on funnel page (text fetch only — needs browser verification). → MEDIUM

## Owner decision (2026-12-02)
Reviewers are **coaching / other-business clients, not Punchlist Media done-for-you clients.**
Consequences:
- Proof library: all 16 site reviews = NOT USABLE as Punchlist proof (permission status irrelevant; source mismatch).
- Recommendation (CRITICAL): remove or clearly relabel the reviews on punchlistmedia.io and /reviews. As written they imply contractor results from this service.
- Content: Engine D (proof) is replaced at launch by founder-expertise + live system demonstrations; first-client case-study capture plan to be built.

## Next
Phase 3 market research proceeds in parallel; Engine D (proof) and all guarantee/price claims are frozen until items 1–3 are resolved.
