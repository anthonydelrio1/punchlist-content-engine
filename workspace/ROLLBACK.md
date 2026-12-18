# Rollback — how to return to exactly how things were (2026-12-18)

Three independent safety nets exist. Any one is enough.

1. **Git tag** `pre-restructure-2026-12-18` marks the repo exactly as it was.
   - Undo everything: `git checkout pre-restructure-2026-12-18 -- .` then delete the new `workspace/` folder.
   - Or compare: `git diff pre-restructure-2026-12-18`
2. **Full backup** `/home/user/pre-restructure-backup-2026-12-18.tar.gz` (whole folder + git history, restore-tested).
   - Restore: `tar -xzf <that file> -C <empty folder>`
   - NOTE: this lives in the cloud container, which is temporary. Push the tag and branch, or download the archive, to keep it.
3. **Hash manifest** `workspace/manifest-before-2026-12-18.sha256` lists all 85 original files.
   - Verify nothing changed: `sha256sum -c workspace/manifest-before-2026-12-18.sha256 --quiet`

Everything outside this repo (Claude web projects, pins, chats, Mac folders) is changed by hand only. Each manual step in MANUAL-CHECKLIST.md says how to undo it.
