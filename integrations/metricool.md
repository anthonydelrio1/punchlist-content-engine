# Metricool — capability assessment (tested 2026-12-03)

Access path: the Metricool connector in Claude (no API key stored anywhere in this repo).

| Capability | Exposed by connector | Tested | Result |
|---|---|---|---|
| Authenticate / list brands | getBrandSettings | YES | Works. Only brand: "Sugar Stoop Bakery". **No Punchlist Media brand.** |
| Reel analytics fields | getAnalyticsAvailableMetrics (instagram/reels) | YES | reach, views, saved, shares, comments, likes, interactions, engagement, retention, averageWatchTime, reelsViewRate, reelsSkipRate, reposts, paid metrics. |
| Pull analytics values | getAnalyticsDataByMetrics | NO | Needs a Punchlist brand with connected accounts. |
| Best time to post | getBestTimeToPostByNetwork | NO | Same. |
| Schedule post | createScheduledPost | NO | Not tested — would create a real post. Requires owner approval + Punchlist brand. |
| Post into approval flow | createScheduledPostForReview / sendScheduledPostForReview | NO | Requires a Metricool plan with team management. |
| Edit / list scheduled | updateScheduledPost / getScheduledPosts | NO | Same. |
| Media upload | Not exposed as a file upload; posts reference media by URL | — | Final videos must be hosted at a reachable URL (e.g. Google Drive public link or Metricool web upload). **Untested.** |
| Custom thumbnail/cover | Unknown via connector | — | Verify on first test post. |
| DMs / profile visits per reel | Not in reel metrics | — | Log DMs in data/leads.csv; profile visits from account-level metrics (to verify). |

## Status
Integration: **AWAITING AUTHORIZATION**.

## To unlock (owner)
1. In Metricool, create brand "Punchlist Media" and connect Instagram (and TikTok/YouTube/LinkedIn/Facebook if used).
2. Tell Claude "Metricool brand is ready."
3. Claude then runs, in order: brand lookup → analytics read test → one test post scheduled **for review** (or as a draft far in the future) that the owner approves or deletes in Metricool → records results here.

## Publishing workflow (after authorization)
`pl.py approve <id> --by <owner>` → `pl.py payload <id> --when <ISO> --networks instagram` → Claude calls createScheduledPost (or ForReview) with that payload → writes metricool_post_id into data/content.csv → `pl.py set <id> SCHEDULED`.
Routine publishing may be automated only after the owner explicitly authorizes it in strategy/decisions-log.md.
