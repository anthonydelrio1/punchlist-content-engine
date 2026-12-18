from .db import ROOT, now, log, sha256
from . import permissions
def approvers(): return {l.strip().lower() for l in open(ROOT/"data"/"approvers.txt").read().replace("approvers:", "").replace(",", "\n").splitlines() if l.strip()}
def request(c, actor, action, content, recipient=None, amount_cents=None, task_id=None):
    lvl = permissions.level(action)
    cur = c.execute("INSERT INTO approvals(action,recipient,amount_cents,content_sha256,level,status,task_id,requested_at) VALUES(?,?,?,?,?,'PENDING',?,?)",
                    (action, recipient, amount_cents, sha256(content), lvl, task_id, now()))
    log(c, actor, "approval.requested", str(cur.lastrowid), {"action": action, "recipient": recipient, "amount_cents": amount_cents, "level": lvl})
    return cur.lastrowid
def decide(c, aid, by, approve, owner_confirmed_in_chat=False):
    """Only a named owner, and only when the owner said so in chat. Agents can never approve."""
    if by.lower() not in approvers(): raise PermissionError(f"{by} is not an approver")
    if not owner_confirmed_in_chat: raise PermissionError("approval must be explicitly given by the owner in chat")
    c.execute("UPDATE approvals SET status=?, decided_by=?, decided_at=? WHERE id=? AND status='PENDING'", ("APPROVED" if approve else "REJECTED", by, now(), aid))
    log(c, by, "approval.decided", str(aid), {"approved": approve})
def find_valid(c, action, content, recipient=None, amount_cents=None):
    return c.execute("SELECT id FROM approvals WHERE action=? AND content_sha256=? AND IFNULL(recipient,'')=IFNULL(?,'') AND IFNULL(amount_cents,-1)=IFNULL(?,-1) AND status='APPROVED' AND used_at IS NULL",
                     (action, sha256(content), recipient, amount_cents)).fetchone()
