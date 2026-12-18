import json, os, re, sqlite3, hashlib, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = """
CREATE TABLE IF NOT EXISTS agents(id TEXT PRIMARY KEY, version INTEGER NOT NULL, spec TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agent_versions(agent_id TEXT, version INTEGER, spec TEXT, changed_at TEXT, PRIMARY KEY(agent_id,version));
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, parent_id TEXT, requester TEXT NOT NULL, objective TEXT NOT NULL, agent_id TEXT,
  priority INTEGER NOT NULL DEFAULT 3, status TEXT NOT NULL, deadline TEXT, required_inputs TEXT, deliverables TEXT, approval_required INTEGER NOT NULL DEFAULT 0,
  result TEXT, verification TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS task_deps(task_id TEXT, depends_on TEXT, PRIMARY KEY(task_id,depends_on));
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, actor TEXT NOT NULL, kind TEXT NOT NULL, subject TEXT, detail TEXT, prev_hash TEXT, hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, recipient TEXT, amount_cents INTEGER, content_sha256 TEXT NOT NULL,
  level INTEGER NOT NULL, status TEXT NOT NULL, task_id TEXT, requested_at TEXT NOT NULL, decided_by TEXT, decided_at TEXT, used_at TEXT);
CREATE TABLE IF NOT EXISTS idempotency(key TEXT PRIMARY KEY, action TEXT, status TEXT NOT NULL, result TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, source TEXT NOT NULL,
  acquired TEXT NOT NULL, confidence REAL NOT NULL, verified INTEGER NOT NULL DEFAULT 0, review_by TEXT, status TEXT NOT NULL DEFAULT 'ACTIVE', proposed_by TEXT);
CREATE TABLE IF NOT EXISTS model_usage(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, provider TEXT, model TEXT, agent_id TEXT, task_id TEXT, in_tokens INTEGER, out_tokens INTEGER, cost_usd REAL, ok INTEGER, error TEXT);
CREATE TABLE IF NOT EXISTS legacy_content(id TEXT PRIMARY KEY, row TEXT NOT NULL, imported_at TEXT NOT NULL);
"""
SECRET_RE = re.compile(r"(xai-[A-Za-z0-9_\-]{10,}|sk-[A-Za-z0-9_\-]{10,}|Bearer\s+[A-Za-z0-9._\-]{10,}|(?i:api[_-]?key|token|password|secret)\"?\s*[:=]\s*\"?[^\s\",}]{6,})")

def now(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
def redact(s): return SECRET_RE.sub("[REDACTED]", s if isinstance(s, str) else json.dumps(s, default=str))
def sha256(s): return hashlib.sha256(s.encode() if isinstance(s, str) else s).hexdigest()

def connect(path=None):
    path = path or os.environ.get("OS_DB_PATH") or str(ROOT / "data" / "os.db")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, isolation_level=None, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA foreign_keys=ON")
    c.executescript(SCHEMA)
    return c

def log(c, actor, kind, subject=None, detail=None):
    """Append-only, hash-chained audit event. Secrets are redacted before storage."""
    d = redact(detail) if detail is not None else None
    prev = c.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    prev = prev["hash"] if prev else ""
    ts = now()
    h = sha256(f"{prev}|{ts}|{actor}|{kind}|{subject}|{d}")
    c.execute("INSERT INTO events(ts,actor,kind,subject,detail,prev_hash,hash) VALUES(?,?,?,?,?,?,?)", (ts, actor, kind, subject, d, prev, h))

def verify_chain(c):
    prev = ""
    for r in c.execute("SELECT * FROM events ORDER BY seq"):
        if r["prev_hash"] != prev or r["hash"] != sha256(f"{prev}|{r['ts']}|{r['actor']}|{r['kind']}|{r['subject']}|{r['detail']}"): return False
        prev = r["hash"]
    return True

def backup(c, dest):
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    b = sqlite3.connect(dest); c.backup(b); b.close()
