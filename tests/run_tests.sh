#!/usr/bin/env bash
# End-to-end tests on a throwaway copy of the repo, so real data is never touched. Works from a fresh clone.
set -u
SRC="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"; cp -r "$SRC"/. "$T"; cd "$T"
pass=0; fail=0; skip=0
ok(){ echo "PASS  $1"; pass=$((pass+1)); }
no(){ echo "FAIL  $1"; fail=$((fail+1)); }
expect_ok(){ if eval "$2" >/tmp/pl_out 2>&1; then ok "$1"; else no "$1"; tail -5 /tmp/pl_out; fi; }
expect_fail(){ if eval "$2" >/tmp/pl_out 2>&1; then no "$1 (should have been refused)"; else ok "$1"; fi; }
PL="python3 engine/pl.py"; WHEN="2026-12-10T09:31:00-06:00"

# fixture: 8s 16:9 clip, tone with a 2s and a 0.3s silence, plus SRT of the raw clip
mkdir -p tests/fixtures
ffmpeg -y -hide_banner -loglevel error -f lavfi -i testsrc2=size=1920x1080:rate=30:duration=8 \
  -f lavfi -i "sine=frequency=440:duration=8" -af "volume='if(between(t,2,4)+between(t,6,6.3),0,1)':eval=frame" \
  -c:v libx264 -preset veryfast -c:a aac -shortest tests/fixtures/sample.mp4
printf '1\n00:00:00,100 --> 00:00:01,900\nTwo lead sources.\n\n2\n00:00:04,100 --> 00:00:05,900\nOne is cheaper.\n\n3\n00:00:06,400 --> 00:00:07,900\nHere is why the expensive one wins.\n' > tests/fixtures/sample.srt

# --- approval gate ---
expect_ok   "status board renders"                    "$PL status"
expect_fail "illegal transition BLOCKED->FINAL"        "$PL set C01-V08 OWNER_REVIEW_FINAL"
expect_fail "cannot set APPROVED directly"            "$PL set C01-V01 APPROVED"
expect_fail "cannot schedule without approval"        "$PL set C01-V01 SCHEDULED"
expect_fail "non-approver cannot approve"             "$PL approve C01-V01 --by Owner"
expect_fail "cannot approve a BLOCKED item"           "$PL approve C01-V08 --by Anthony"
expect_ok   "script approval records approver"        "$PL approve C01-V01 --by Anthony && grep -q 'C01-V01.*APPROVED_SCRIPT,Anthony' data/content.csv"
expect_ok   "recorded -> editing -> final review"     "$PL set C01-V01 RECORDED && $PL set C01-V01 EDITING && $PL set C01-V01 OWNER_REVIEW_FINAL"
expect_fail "final approval refused without file"     "$PL approve C01-V01 --by Anthony"
mkdir -p final-videos; cp tests/fixtures/sample.mp4 final-videos/C01-V01.mp4
python3 - <<'PY'
import csv; p='data/content.csv'; r=list(csv.DictReader(open(p))); f=list(r[0].keys())
for x in r:
    if x['id']=='C01-V01': x['final_file']='final-videos/C01-V01.mp4'
w=csv.DictWriter(open(p,'w',newline=''),fieldnames=f); w.writeheader(); w.writerows(r)
PY
expect_ok   "final approval stores hash"              "$PL approve C01-V01 --by Anthony && grep -q 'C01-V01.*,APPROVED,.*Anthony,' data/content.csv"
expect_fail "payload refused for wrong brand"         "$PL payload C01-V01 --when $WHEN --brand-label 'Sugar Stoop Bakery'"
expect_fail "payload refused while gates open"        "$PL payload C01-V01 --when $WHEN --brand-label 'Punchlist Media'"
for g in site-reviews site-month-to-month funnel-guarantee metricool-brand delivery-scope; do $PL gate $g CLOSED --note test >/dev/null; done
expect_ok   "payload built when all checks pass"      "$PL payload C01-V01 --when $WHEN --brand-label 'Punchlist Media' | grep -q createScheduledPostForReview"
echo " edited" >> captions/C01-V01.txt
expect_fail "payload refused after caption edited"    "$PL payload C01-V01 --when $WHEN --brand-label 'Punchlist Media'"
expect_ok   "rollback to EDITING clears approval"     "$PL set C01-V01 EDITING && ! grep -q 'C01-V01.*Anthony,20' data/content.csv"
expect_ok   "queue empty after rollback"              "$PL queue | grep -q empty"

# --- leads + dashboard ---
expect_ok   "lead attributed by keyword"              "$PL add-lead --keyword sheet --industry 'K&B' --revenue 1M-5M --qualified yes | grep -q C01-V01"
expect_fail "bad revenue bucket refused"              "$PL add-lead --keyword SHEET --revenue '>5M'"
expect_ok   "dashboard builds"                        "$PL report && grep -q 'Qualified' reports/dashboard.html"

# --- video ---
expect_ok   "video crop mode 1080x1920 + captions"    "python3 engine/video.py tests/fixtures/sample.mp4 --id T1 --srt tests/fixtures/sample.srt --min-silence 0.6 | grep -q 1080x1920"
expect_ok   "silence cut shortens video"              "python3 -c \"import json;d=json.load(open('editing/T1/log.json'));assert d['duration_out']<d['duration_in']-1\""
expect_ok   "captions re-timed after cut"             "grep -q '00:00:02,343' transcripts/T1.srt"
expect_ok   "captions chunked to <=4 words"           "python3 -c \"import re;b=open('transcripts/T1.srt').read().strip().split('\n\n');assert all(len(x.splitlines()[2].split())<=4 for x in b) and len(b)>=4\""
expect_ok   "short pause kept (0.3s)"                 "python3 -c \"import json;d=json.load(open('editing/T1/log.json'));assert d['silences_removed']==1\""
expect_ok   "pad mode for screen/whiteboard"          "python3 engine/video.py tests/fixtures/sample.mp4 --id T2 --mode pad --no-cut | grep -q 1080x1920"
expect_ok   "blur mode"                               "python3 engine/video.py tests/fixtures/sample.mp4 --id T3 --mode blur --no-cut | grep -q 1080x1920"
if python3 -c "import playwright" 2>/dev/null; then
expect_ok   "graphics render"                         "python3 engine/render.py templates/specs/C01-C1.json | grep -q C01-C1-06.png"
else echo "SKIP  graphics render (playwright not installed; not counted as pass)"; skip=$((skip+1)); fi
expect_ok   "AI OS core (16 unit tests)"                "python3 -W ignore -m unittest tests.test_os"
echo; echo "$pass passed, $fail failed, ${skip} skipped"; rm -rf "$T"; [ "$fail" -eq 0 ]
