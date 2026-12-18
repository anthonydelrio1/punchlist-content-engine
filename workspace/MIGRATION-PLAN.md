# Migration plan (DRY RUN — nothing has been moved)

## Decision: no existing file is moved or renamed
`engine/*.py`, `tests/run_tests.sh`, `CLAUDE.md` and `.claude/agents/` reference paths such as `data/`, `strategy/`, `campaigns/`. Moving them would break the engine. The repo is already organised by function, so the cleanup is additive.

## Planned changes (all new files, none destructive)
| # | Action | Status |
|---|---|---|
| 1 | Add `workspace/WORKSPACE-HQ.md` (master index, draft) | done, awaiting your review |
| 2 | Add `workspace/ROLLBACK.md` and hash manifest | done |
| 3 | Add `workspace/MANUAL-CHECKLIST.md` (web/Mac steps you do by hand) | done |
| 4 | Link HQ from `README.md` (one line) | PROPOSED, needs approval |
| 5 | Split `documentation/master-directive-v3.md` (1,536 lines) into a short summary; keep the original in place | PROPOSED, needs approval |
| 6 | Standardised project instructions, one per Claude Project | PROPOSED, after you send your project list |

## Verification after any approved step
Run `sha256sum -c workspace/manifest-before-2026-12-18.sha256 --quiet` (only intended files may differ) and `bash tests/run_tests.sh`.
