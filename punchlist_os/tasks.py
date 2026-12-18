import json, uuid
from .db import now, log
T = {"CREATED":{"ASSIGNED","CANCELLED"},"ASSIGNED":{"RUNNING","CANCELLED","FAILED"},"RUNNING":{"AWAITING_APPROVAL","COMPLETED","FAILED","INTERRUPTED","CANCELLED"},
     "AWAITING_APPROVAL":{"RUNNING","CANCELLED","FAILED"},"INTERRUPTED":{"RUNNING","CANCELLED"},"FAILED":{"ASSIGNED","CANCELLED"},"COMPLETED":set(),"CANCELLED":set()}
TERMINAL = {"COMPLETED","CANCELLED"}
def create(c, requester, objective, agent_id=None, priority=3, parent_id=None, depends_on=(), deadline=None, required_inputs=None, deliverables=None, approval_required=False):
    tid = "T-" + uuid.uuid4().hex[:10]; ts = now()
    c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL,NULL,?,?)", (tid, parent_id, requester, objective, agent_id, priority, "CREATED", deadline,
              json.dumps(required_inputs), json.dumps(deliverables), int(approval_required), ts, ts))
    for d in depends_on: c.execute("INSERT INTO task_deps VALUES(?,?)", (tid, d))
    log(c, requester, "task.created", tid, {"objective": objective, "agent": agent_id})
    if agent_id: move(c, tid, "ASSIGNED", requester)
    return tid
def get(c, tid): return c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
def move(c, tid, to, actor, note=None):
    t = get(c, tid)
    if not t: raise KeyError(tid)
    if to not in T[t["status"]]: raise ValueError(f"illegal transition {t['status']} -> {to}")
    if to == "RUNNING":
        pend = c.execute("SELECT d.depends_on FROM task_deps d JOIN tasks x ON x.id=d.depends_on WHERE d.task_id=? AND x.status!='COMPLETED'", (tid,)).fetchall()
        if pend: raise ValueError(f"unmet dependencies: {[p[0] for p in pend]}")
    if to == "COMPLETED" and t["approval_required"] and not c.execute("SELECT 1 FROM approvals WHERE task_id=? AND status='APPROVED'", (tid,)).fetchone():
        raise PermissionError("task requires an approval before completion")
    c.execute("UPDATE tasks SET status=?, updated_at=? WHERE id=?", (to, now(), tid))
    log(c, actor, "task." + to.lower(), tid, note)
def assign(c, tid, agent_id, actor): c.execute("UPDATE tasks SET agent_id=? WHERE id=?", (agent_id, tid)); move(c, tid, "ASSIGNED", actor)
def complete(c, tid, actor, result, verification):
    if not verification: raise ValueError("final verification required")
    c.execute("UPDATE tasks SET result=?, verification=? WHERE id=?", (json.dumps(result), verification, tid)); move(c, tid, "COMPLETED", actor)
def cancel(c, tid, actor):
    """Cancel a task and all non-terminal subtasks."""
    for r in c.execute("SELECT id FROM tasks WHERE parent_id=? AND status NOT IN ('COMPLETED','CANCELLED')", (tid,)).fetchall(): cancel(c, r["id"], actor)
    if get(c, tid)["status"] not in TERMINAL: move(c, tid, "CANCELLED", actor)
def interrupt(c, tid, actor): move(c, tid, "INTERRUPTED", actor)
def delegate(c, parent_id, requester, subtasks):
    """Chief-of-staff style fan-out: subtasks = [(objective, agent_id)]. Parent waits on children."""
    return [create(c, requester, o, a, parent_id=parent_id) for o, a in subtasks]
def consolidate(c, parent_id, actor):
    kids = c.execute("SELECT id,objective,agent_id,status,result FROM tasks WHERE parent_id=?", (parent_id,)).fetchall()
    open_ = [k["id"] for k in kids if k["status"] not in TERMINAL]
    if open_: raise ValueError(f"children not finished: {open_}")
    done = [{"task": k["id"], "agent": k["agent_id"], "objective": k["objective"], "result": json.loads(k["result"]) if k["result"] else None} for k in kids if k["status"] == "COMPLETED"]
    skipped = [k["id"] for k in kids if k["status"] == "CANCELLED"]
    return {"parent": parent_id, "results": done, "cancelled": skipped}
def recover_stuck(c, actor="system"):
    """After a crash/restart: RUNNING tasks become INTERRUPTED (never silently re-executed)."""
    ids = [r["id"] for r in c.execute("SELECT id FROM tasks WHERE status='RUNNING'")]
    for i in ids: move(c, i, "INTERRUPTED", actor, "recovered after restart")
    return ids
