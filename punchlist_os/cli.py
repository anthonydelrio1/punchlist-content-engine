import argparse, csv, json, sys
from . import db, agents, tasks, memory
def main(argv=None):
    p = argparse.ArgumentParser(prog="punchlist_os"); p.add_argument("cmd", choices=["init","route","status","backup","verify","import-legacy"]); p.add_argument("arg", nargs="?")
    a = p.parse_args(argv); c = db.connect()
    if a.cmd == "init": print("agents registered:", agents.import_dir(c)); print("stuck tasks recovered:", tasks.recover_stuck(c))
    elif a.cmd == "route":
        aid, kw = agents.route(c, a.arg or ""); print(f"{aid} (matched '{kw}')" if aid else "NO MATCH - ask the user to clarify")
    elif a.cmd == "status":
        print("tasks:", {r[0]: r[1] for r in c.execute("SELECT status,COUNT(*) FROM tasks GROUP BY status")}); print("pending approvals:", c.execute("SELECT COUNT(*) FROM approvals WHERE status='PENDING'").fetchone()[0])
        print("fact conflicts:", len(memory.conflicts(c))); print("audit chain intact:", db.verify_chain(c))
    elif a.cmd == "backup": db.backup(c, a.arg or str(db.ROOT / "backups" / "os-backup.db")); print("backup written")
    elif a.cmd == "verify": print("audit chain intact:", db.verify_chain(c)); sys.exit(0 if db.verify_chain(c) else 1)
    elif a.cmd == "import-legacy":  # copies CSV rows into DB; the CSV itself is never modified
        n = 0
        for r in csv.DictReader(open(db.ROOT / "data" / "content.csv", newline="", encoding="utf-8")):
            c.execute("INSERT OR IGNORE INTO legacy_content VALUES(?,?,?)", (r["id"], json.dumps(r), db.now())); n += 1
        db.log(c, "cli", "legacy.imported", "content.csv", {"rows": n}); print("rows copied:", n)
if __name__ == "__main__": main()
