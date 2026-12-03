#!/usr/bin/env bash
# End-to-end tests on a throwaway copy of the repo, so real data is never touched.
set -u
SRC="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"; cp -r "$SRC"/. "$T"; cd "$T"
pass=0; fail=0
ok(){ echo "PASS  $1"; pass=$((pass+1)); }
no(){ echo "FAIL  $1"; fail=$((fail+1)); }
expect_ok(){ if eval "$2" >/tmp/out 2>&1; then ok "$1"; else no "$1"; cat /tmp/out; fi; }
expect_fail(){ if eval "$2" >/tmp/out 2>&1; then no "$1 (should have been refused)"; else ok "$1"; fi; }

expect_ok   "status board renders"                 "python3 engine/pl.py status"
expect_fail "cannot set APPROVED directly"         "python3 engine/pl.py set C01-V01 APPROVED"
expect_fail "cannot schedule without approval"     "python3 engine/pl.py set C01-V01 SCHEDULED"
expect_fail "cannot approve a BLOCKED item"        "python3 engine/pl.py approve C01-V08 --by Owner"
expect_ok   "script approval works"                "python3 engine/pl.py approve C01-V01 --by Owner && grep -q 'C01-V01.*APPROVED_SCRIPT' data/content.csv"
expect_fail "payload refused before final approval" "python3 engine/pl.py payload C01-V01 --when 2026-12-10T09:31:00-06:00"
expect_ok   "move to final review"                 "python3 engine/pl.py set C01-V01 OWNER_REVIEW_FINAL"
expect_ok   "final approval records approver"      "python3 engine/pl.py approve C01-V01 --by Owner && grep -q 'C01-V01.*,APPROVED,Owner,' data/content.csv"
expect_fail "payload refused without final file"   "python3 engine/pl.py payload C01-V01 --when 2026-12-10T09:31:00-06:00"
python3 - <<'PY'
import csv; p='data/content.csv'; r=list(csv.DictReader(open(p))); f=r[0].keys()
for x in r:
    if x['id']=='C01-V01': x['final_file']='final-videos/C01-V01.mp4'
w=csv.DictWriter(open(p,'w',newline=''),fieldnames=f); w.writeheader(); w.writerows(r)
PY
mkdir -p captions; echo "Test caption. DM me LEDGER." > captions/C01-V01.txt
expect_ok   "payload built after approval"         "python3 engine/pl.py payload C01-V01 --when 2026-12-10T09:31:00-06:00 | grep -q 'DM me LEDGER'"
expect_ok   "queue lists approved item"            "python3 engine/pl.py queue | grep -q C01-V01"
expect_ok   "lead logging"                         "python3 engine/pl.py add-lead --content C01-V01 --keyword LEDGER --industry 'K&B' --revenue 1M-5M --qualified yes"
expect_fail "lead with unknown content refused"    "python3 engine/pl.py add-lead --content NOPE"
expect_ok   "dashboard builds"                     "python3 engine/pl.py report && grep -q 'Qualified' reports/dashboard.html"
expect_ok   "video pipeline 9:16 + captions"       "python3 engine/video.py tests/fixtures/sample.mp4 --id T1 --srt tests/fixtures/sample.srt | grep -q '1080x1920'"
expect_ok   "silence cut shortens video"           "python3 -c \"import json;d=json.load(open('editing/T1/log.json'));assert d['duration_out']<d['duration_in']-1\""
expect_ok   "captions re-timed after cut"          "grep -q '00:00:02,343' transcripts/T1.srt"
expect_ok   "graphics render"                      "python3 engine/render.py templates/specs/C01-C1.json | grep -q C01-C1-06.png"
echo; echo "$pass passed, $fail failed"; rm -rf "$T"; [ "$fail" -eq 0 ]
