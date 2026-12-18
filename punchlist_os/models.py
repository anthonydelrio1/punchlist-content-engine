"""Model router + xAI client. Model IDs come only from config/models.yaml. Key from env XAI_API_KEY (never logged)."""
import json, os, time, urllib.request, urllib.error, yaml
from .db import ROOT, now, log, redact
def registry(): return yaml.safe_load(open(ROOT / "config" / "models.yaml"))
def cost(model_cfg, tin, tout):
    p = model_cfg.get("price_per_1m_tokens_usd")
    return round((tin * p["input"] + tout * p["output"]) / 1e6, 6) if p else None
class XAI:
    def __init__(self, c, transport=None, sleep=time.sleep, max_retries=4):
        self.c, self.sleep, self.max_retries = c, sleep, max_retries
        self.cfg = registry()["providers"]["xai"]; self.transport = transport or self._http
    def _http(self, url, body, key):
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r: return r.status, json.loads(r.read()), dict(r.headers)
        except urllib.error.HTTPError as e: return e.code, {"error": e.read().decode()[:300]}, dict(e.headers)
    def respond(self, model, prompt, agent_id=None, task_id=None):
        mc = self.cfg["models"].get(model)
        if not mc: raise KeyError(f"model {model!r} not in config/models.yaml")
        key = os.environ.get("XAI_API_KEY")
        if not key: raise RuntimeError("XAI_API_KEY not set")
        err = None
        for attempt in range(self.max_retries + 1):
            st, body, hdr = self.transport(self.cfg["base_url"] + "/responses", {"model": model, "input": prompt}, key)
            if st == 200:
                u = body.get("usage", {}); tin, tout = u.get("input_tokens", 0), u.get("output_tokens", 0)
                self.c.execute("INSERT INTO model_usage(ts,provider,model,agent_id,task_id,in_tokens,out_tokens,cost_usd,ok) VALUES(?,?,?,?,?,?,?,?,1)", (now(), "xai", model, agent_id, task_id, tin, tout, cost(mc, tin, tout)))
                return body
            err = f"HTTP {st}: {body.get('error')}"
            if st == 429 or st >= 500:
                ra = hdr.get("Retry-After"); self.sleep(float(ra) if ra else min(2 ** attempt, 30)); continue
            break
        self.c.execute("INSERT INTO model_usage(ts,provider,model,agent_id,task_id,ok,error) VALUES(?,?,?,?,?,0,?)", (now(), "xai", model, agent_id, task_id, redact(err)))
        log(self.c, "model-router", "model.error", model, redact(err)); raise RuntimeError(redact(err))
