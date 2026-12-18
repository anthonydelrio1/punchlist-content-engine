from .db import now, log
def propose(c, agent, scope, key, value, source, confidence, verified=False, review_by=None):
    """Agents propose facts. A different value for an existing ACTIVE key is a CONFLICT for owner review; nothing is overwritten."""
    cur = c.execute("SELECT id,value FROM facts WHERE scope=? AND key=? AND status='ACTIVE'", (scope, key)).fetchone()
    status = "ACTIVE"
    if cur and cur["value"] != value: status = "CONFLICT"
    elif cur: return cur["id"]
    r = c.execute("INSERT INTO facts(scope,key,value,source,acquired,confidence,verified,review_by,status,proposed_by) VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (scope, key, value, source, now(), confidence, int(verified), review_by, status, agent))
    log(c, agent, "fact." + status.lower(), f"{scope}/{key}", {"source": source})
    return r.lastrowid
def resolve(c, owner, fact_id, accept):
    f = c.execute("SELECT * FROM facts WHERE id=? AND status='CONFLICT'", (fact_id,)).fetchone()
    if not f: raise KeyError(fact_id)
    if accept: c.execute("UPDATE facts SET status='SUPERSEDED' WHERE scope=? AND key=? AND status='ACTIVE'", (f["scope"], f["key"]))
    c.execute("UPDATE facts SET status=? WHERE id=?", ("ACTIVE" if accept else "REJECTED", fact_id)); log(c, owner, "fact.resolved", str(fact_id), {"accepted": accept})
def conflicts(c): return c.execute("SELECT * FROM facts WHERE status='CONFLICT'").fetchall()
