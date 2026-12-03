# System Manual — Punchlist Media Content Engine

## 1. Architecture
```
research/ ──► strategy/ ──► campaigns/ (scripts) ──► data/content.csv (tracker)
                                                     │
raw-footage/ ─► engine/video.py ─► final-videos/ ────┤  status flow + approval gate (engine/pl.py)
templates/specs ─► engine/render.py ─► thumbnails/ carousels/
                                                     ▼
                         pl.py payload ─► Metricool connector (Claude) ─► published
                                                     │
        Metricool analytics ─► data/metrics.csv ─┐   ▼
        DMs / calls ───────► data/leads.csv ─────┴► engine/report.py ─► reports/dashboard.html ─► next campaign
```
Plain files (CSV, Markdown, JSON) on purpose: open in Sheets/Excel, versioned in git, no server, no cost.

## 2. Agent team (.claude/agents/)
The directive's 11 roles are consolidated into 6, keeping QA independent:
| Agent | Covers directive roles | Owns |
|---|---|---|
| strategist | 1 Chief Strategy, 4 Customer Psychology | strategy/ |
| researcher | 2 Market Intelligence, 3 Competitor/Ads | research/ |
| scriptwriter | 5 Content Director, 6 Scriptwriter | campaigns/, captions/ |
| editor | 7 Video, 8 Brand/Design | final-videos/, thumbnails/, carousels/, brand/ |
| analyst | 10 Analytics, plus the reporting side of 9 | data/metrics.csv, reports/ |
| qa-auditor | 11 QA (independent) | reports/qa-*.md |
Automation (role 9) is the engine code itself plus the Claude session operating it.

## 3. Two-week production cycle
| Day | Who | What |
|---|---|---|
| −3 | scriptwriter + qa-auditor | Campaign written, audited, items set to OWNER_REVIEW_SCRIPT |
| −2 | **Owner** | Read scripts, fill [BRACKETS]; Claude runs `pl.py approve <id> --by <name>` for each approved script |
| −1 | **Owner** | Record ~10 videos (one ~3-hour session); upload to raw-footage/ named `<id>.mp4` |
| 0 | editor | `video.py` each file → review drafts → OWNER_REVIEW_FINAL; render covers/carousels |
| 0 | **Owner** | Watch finals; approve or send notes |
| 0 | Claude | Schedule approved posts in Metricool (after authorization) |
| 1–14 | Owner / DM setter | Log every keyword DM and call: `pl.py add-lead ...` |
| 14 | analyst | Pull metrics, `pl.py report`, write campaign report; strategist sets next theme |

## 4. Status flow and approval procedure
IDEA → SCRIPTED → OWNER_REVIEW_SCRIPT → APPROVED_SCRIPT → RECORDED → EDITING → OWNER_REVIEW_FINAL → **APPROVED** → SCHEDULED → PUBLISHED → ANALYZED. BLOCKED = waiting on owner input (reason in notes).
Gate rules enforced in code (tested): APPROVED can only be set by `approve --by`; SCHEDULED/PUBLISHED require a recorded approver; a publish payload is refused without approval, a final file and a caption file.
How the owner approves: reply "approve C01-V01, C01-V07" (or with notes) in Claude; Claude records it with the owner's name.

## 5. Commands
```
python3 engine/pl.py status
python3 engine/pl.py approve C01-V01 --by Anthony
python3 engine/pl.py set C01-V01 RECORDED
python3 engine/video.py raw-footage/C01-V01.mp4 --id C01-V01 --srt transcripts/C01-V01.input.srt
python3 engine/render.py templates/specs/C01-V01.json
python3 engine/pl.py add-lead --content C01-V01 --keyword LEDGER --industry "K&B" --revenue 1M-5M --qualified yes
python3 engine/pl.py report
bash tests/run_tests.sh
```

## 6. Lead qualification (log every DM)
Fields in data/leads.csv: industry, revenue_range (<500K / 500K-1M / 1M-5M / 5M-20M / 20M+), business_maturity, need, current_marketing, budget_fit, qualified, call_booked, showed, opportunity, closed.
Qualified = high-ticket home service AND ≥$1M revenue AND capacity for more estimates (owner to confirm thresholds).
DM script (3 questions): "What kind of work do you do?" · "Roughly what's annual revenue — under $1M, $1–5M, or over $5M?" · "Where do most of your jobs come from right now?" → qualified → booking link.

## 7. Troubleshooting
| Problem | Fix |
|---|---|
| `transcription unavailable (ProxyError)` | Model download is blocked in the cloud workspace. Export an SRT from CapCut/Descript/Instagram auto-captions and pass `--srt`; or run video.py on a computer where faster-whisper can download its model. |
| Captions out of sync | The SRT must be of the RAW file. Re-run; video.py re-times captions after cuts. |
| Words clipped at cuts | Raise `--pad` (default 0.12s) or lower `--noise` (default −35 dB); or `--no-cut`. |
| Too many cuts / choppy | Raise `--min-silence` (default 0.6s). |
| Face cropped in 9:16 | Record vertically, or centre yourself in landscape frame. |
| `has no owner approval` | Expected: approve first. |
| Metricool errors | See integrations/metricool.md; brand must exist and accounts be connected. |
| Graphics fonts look wrong | Install Inter locally, or set brand/tokens.json font. |
