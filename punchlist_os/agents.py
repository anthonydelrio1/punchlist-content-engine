import json, re, yaml
from .db import ROOT, now, log
REQUIRED = ["id","role","system_instructions","allowed_tools","forbidden_actions","input_requirements","output_schema","kpis","escalation_rules","reports_to","memory_scope"]
def register(c, spec, actor="system"):
    miss = [k for k in REQUIRED if k not in spec]
    if miss: raise ValueError(f"agent spec missing fields: {miss}")
    row = c.execute("SELECT version,spec FROM agents WHERE id=?", (spec["id"],)).fetchone()
    if row and json.loads(row["spec"]) == {**spec, "version": row["version"]}: return row["version"]
    v = (row["version"] + 1) if row else 1
    spec = {**spec, "version": v}
    c.execute("INSERT OR REPLACE INTO agents(id,version,spec,active,updated_at) VALUES(?,?,?,1,?)", (spec["id"], v, json.dumps(spec), now()))
    c.execute("INSERT INTO agent_versions VALUES(?,?,?,?)", (spec["id"], v, json.dumps(spec), now()))
    log(c, actor, "agent.registered", spec["id"], {"version": v})
    return v
def get(c, aid):
    r = c.execute("SELECT spec FROM agents WHERE id=? AND active=1", (aid,)).fetchone()
    return json.loads(r["spec"]) if r else None
def import_dir(c):
    """Load agents_registry/*.yaml (leadership + imported existing agents). Idempotent."""
    n = 0
    for p in sorted((ROOT / "agents_registry").glob("*.yaml")):
        for spec in yaml.safe_load(open(p)): register(c, spec); n += 1
    return n
def route(c, text):
    """Keyword intent routing to a registered agent id. Returns (agent_id, matched_keyword) or (None, None) -> ask for clarification."""
    t = text.lower(); best = (None, None, 0)
    for r in c.execute("SELECT spec FROM agents WHERE active=1"):
        s = json.loads(r["spec"])
        for kw in s.get("routing_keywords", []):
            if re.search(r"\b" + re.escape(kw.lower()) + r"\b", t) and len(kw) > best[2]: best = (s["id"], kw, len(kw))
    return best[0], best[1]
