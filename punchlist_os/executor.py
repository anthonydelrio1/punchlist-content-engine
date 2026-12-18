import json
from .db import now, log, sha256
from . import permissions, approvals
class Blocked(Exception): pass
def execute(c, actor, action, content, fn, recipient=None, amount_cents=None, task_id=None):
    """Run an external-effect action exactly once. Level 2/3 need a matching approval (action+recipient+amount+content hash).
    Same action+target+content never runs twice (idempotency key), even across retries/restarts."""
    key = sha256(f"{action}|{recipient}|{amount_cents}|{sha256(content)}")
    lvl = permissions.level(action)
    row = c.execute("SELECT status,result FROM idempotency WHERE key=?", (key,)).fetchone()
    if row and row["status"] == "DONE":
        log(c, actor, "action.duplicate_blocked", key[:12], {"action": action}); return json.loads(row["result"])
    if row and row["status"] == "IN_PROGRESS":
        raise Blocked("action already in progress or ended ambiguously; manual review required (not retried automatically)")
    ap = None
    if lvl >= 2:
        ap = approvals.find_valid(c, action, content, recipient, amount_cents)
        if not ap:
            log(c, actor, "action.blocked_no_approval", key[:12], {"action": action, "level": lvl}); raise Blocked(f"level {lvl} action '{action}' needs a matching approval")
    try: c.execute("INSERT INTO idempotency VALUES(?,?,?,NULL,?)", (key, action, "IN_PROGRESS", now()))
    except Exception: raise Blocked("concurrent execution of the same action")
    if ap: c.execute("UPDATE approvals SET used_at=? WHERE id=?", (now(), ap["id"]))
    try:
        res = fn()
    except Exception as e:
        c.execute("UPDATE idempotency SET status='FAILED', result=? WHERE key=?", (json.dumps(str(e)), key))  # FAILED = provably not completed -> retry allowed
        c.execute("DELETE FROM idempotency WHERE key=? AND status='FAILED'", (key,))
        if ap: c.execute("UPDATE approvals SET used_at=NULL WHERE id=?", (ap["id"],))
        log(c, actor, "action.failed", key[:12], {"action": action, "error": str(e)}); raise
    c.execute("UPDATE idempotency SET status='DONE', result=? WHERE key=?", (json.dumps(res, default=str), key))
    log(c, actor, "action.done", key[:12], {"action": action, "recipient": recipient}); return res
