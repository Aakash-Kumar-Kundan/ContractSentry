"""Model backends. GeminiBackend calls the Gemini API (needs GEMINI_API_KEY; it was NOT run in the environment where this was written, so test it with
--smoke-test first). MockBackend is an offline stand-in used only to test the pipeline; its answers are not model results."""
import hashlib, json, os, random, re, time
from pathlib import Path

# Does a rule pattern match the text (case-insensitive)? Used by the mock backend only.
def _hit(p, text):
    """A rule pattern is a regex, or a LIST of regexes that must all match (bank question R05)."""
    return all(re.search(x, text, re.I) for x in p) if isinstance(p, list) else bool(re.search(p, text, re.I))

# Offline fake model for testing the pipeline: answers from the bank's keyword rules, with optional random flips
# (flip_rate, mimics run-to-run variation) and injected faults (fault_rate). Seeded, so results repeat.
class MockBackend:
    name = "mock"
    def __init__(self, model="mock", fault_rate=0.0, flip_rate=0.15, seed=0):
        self.model, self.fault_rate, self.flip_rate, self.seed = model, fault_rate, flip_rate, seed
    def generate(self, system, user, temperature, context=None, schema=None):
        if context.get("questions"):     # combined mode: one reply holding every question's answer
            # Answer each question with a single-question call to ourselves, then bundle the results.
            parts = {}
            for q in context["questions"]:
                t = self.generate(system, user, temperature, dict(context, question=q, questions=None))["text"]
                try: parts[q["id"]] = json.loads(t)
                except ValueError: parts[q["id"]] = t     # an injected fault: kept as a broken answer
            if context.get("ablation") == "no_bank":     # one item per (clause type, party); the fake answer comes from the group's first question
                import prompts
                Q = {q["id"]: q for q in context["questions"]}; out = {}
                for k, _, _, ids in prompts.nobank_groups(context["questions"]):
                    p, q = parts[ids[0]], Q[ids[0]]
                    if not isinstance(p, dict): out[k] = p; continue
                    o = next((o for o in q["options"] if o["key"] == p.get("option")), None)
                    out[k] = {"answer": "not addressed" if p.get("option") == q["none_key"] else "risky" if o and o["risky"] else "not risky", "evidence": p["evidence"], "reason": p["reason"]}
                parts = out
            text = json.dumps(parts); return {"text": text, "usage": {"input_tokens": len(user) // 4, "output_tokens": len(text) // 4}, "model": self.model}
        # Single-question mode. The random generator is seeded from (seed, letter, question, run tag) via SHA-256,
        # so the same call always gives the same fake answer.
        q, units, letter, tag = context["question"], context["units"], context["letter"], context["tag"]
        rng = random.Random(int(hashlib.sha256(f"{self.seed}|{letter}|{q['id']}|{tag}".encode()).hexdigest()[:12], 16))
        # Default to the "none" option; pick the first option whose rule patterns match some unit, and cite that unit.
        option, ev_unit = q["none_key"], None
        for key, pats in q["rules"].items():
            for u in units:
                if any(_hit(p, u["text"]) for p in pats): option, ev_unit = key, u; break
            if ev_unit: break
        # No rule matched but a keyword appears: guess the second option, citing the keyword's unit.
        if ev_unit is None and any(re.search(k, u["text"], re.I) for u in units for k in q["keywords"][:3]) and len(q["options"]) > 2:
            ev_unit = next(u for u in units if any(re.search(k, u["text"], re.I) for k in q["keywords"][:3])); option = q["options"][1]["key"]
        # Only at temperature > 0, sometimes answer randomly (simulates sampling noise); t0 runs stay deterministic.
        if temperature > 0 and rng.random() < self.flip_rate: option = rng.choice([o["key"] for o in q["options"]])
        # Evidence is the first 25 words of the chosen unit (a real quote, so it passes the quote check).
        ev = []
        if option != q["none_key"]:
            u = ev_unit or units[0]; quote = " ".join(u["text"].split()[:25]); ev = [{"unit_id": u["id"], "quote": quote}]
        # Fake value extraction: regex for a rupee amount (Rs / rupee sign / backtick, commas, "/-") or "N days|months|years".
        values = []
        for e in q["extract"]:
            src = ev[0]["quote"] if ev else ""
            m = re.search(r"(?:Rs\.?|₹|`)\s*[\d,]+(?:/-)?", src) if e["type"] == "money" else re.search(r"\d+\s*(?:days?|months?|years?)", src) if e["type"] == "duration" else None
            values.append({"name": e["name"], "text": m.group(0) if m else None})
        out = {"option": option, "values": values, "evidence": ev, "reason": "mock answer from keyword rules"}
        text = json.dumps(out)
        # Optionally break the reply on purpose, to test that the checks catch each kind of failure.
        if self.fault_rate and rng.random() < self.fault_rate:
            kind = rng.choice(["bad_json", "bad_unit", "altered_quote", "bad_option"])
            if kind == "bad_json": text = "Sure! Here is the answer: " + text[:20]
            elif kind == "bad_unit" and ev: out["evidence"][0]["unit_id"] = "U999"; text = json.dumps(out)
            elif kind == "altered_quote" and ev: out["evidence"][0]["quote"] = out["evidence"][0]["quote"] + " and more words that are not in the letter"; text = json.dumps(out)
            elif kind == "bad_option": out["option"] = "Z"; text = json.dumps(out)
        return {"text": text, "usage": {"input_tokens": len(user) // 4, "output_tokens": len(text) // 4}, "model": self.model}

# Real backend: calls the Gemini API with retries and backoff. Costs quota, so only the runner should use it.
# RESULT: evaluated model gemini-3.5-flash-lite, temperature 0.0, k = 1, thinking LOW, combined mode, prompt 5.1 (Phase3_M5/runs/test_k1_lite/run_record.json)
class GeminiBackend:
    name = "gemini"
    def __init__(self, model, max_output_tokens=1024, max_retries=6, thinking_level=None):
        key = os.environ.get("GEMINI_API_KEY")
        env = Path(__file__).resolve().parents[2] / ".env"     # project-root .env (git-ignored); the shell variable wins
        # Key lookup order: environment variable, then a GEMINI_API_KEY= line in .env (quotes stripped). Never printed.
        if not key and env.exists():
            key = next((l.split("=", 1)[1].strip().strip('"\'') for l in env.read_text(encoding="utf-8").splitlines() if l.strip().startswith("GEMINI_API_KEY=")), None)
        if not key: raise SystemExit("Set GEMINI_API_KEY in your shell, or copy .env.example to .env in the project root and paste the key there.")
        # Imported here so the mock backend works without the Google library; timeout 600_000 ms = 10 minutes per call.
        from google import genai
        from google.genai import types
        self.client, self.types, self.model, self.max_out, self.retries = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=600_000)), types, model, max_output_tokens, max_retries
        self.thinking = thinking_level     # e.g. "LOW": caps the model's hidden reasoning for speed (user's choice 2026-11-21)
    # Build the request settings: JSON output, temperature, token cap, optional thinking level.
    def _config(self, system, temperature, schema):
        T = self.types; base = dict(system_instruction=system, temperature=temperature, max_output_tokens=self.max_out, response_mime_type="application/json")
        if self.thinking: base["thinking_config"] = T.ThinkingConfig(thinking_level=self.thinking)
        # Different library versions name the schema option differently: try each spelling, then none.
        for extra in ({"response_json_schema": schema}, {"response_schema": schema}, {}):
            if not schema and extra: continue
            try: return T.GenerateContentConfig(**base, **extra)
            except Exception: continue
        return T.GenerateContentConfig(**base)
    # One model call with retries. Returns the text plus token usage (incl. hidden "thinking" tokens).
    def generate(self, system, user, temperature, context=None, schema=None):
        cfg = self._config(system, temperature, schema); last = None
        for attempt in range(self.retries):
            try:
                r = self.client.models.generate_content(model=self.model, contents=user, config=cfg)
                um = getattr(r, "usage_metadata", None)
                return {"text": r.text or "", "usage": {"input_tokens": getattr(um, "prompt_token_count", None), "output_tokens": getattr(um, "candidates_token_count", None),
                        "thinking_tokens": getattr(um, "thoughts_token_count", None)}, "model": self.model, "model_version": getattr(r, "model_version", None)}
            except Exception as e:
                # a DAILY quota will not recover by retrying (the free tier allows 20 requests per model per day): stop the run; it resumes from raw_calls/ with the same --run-id
                if "400 INVALID_ARGUMENT" in str(e)[:40]: raise     # a bad request fails the same way every time: do not spend quota retrying it
                if "PerDay" in str(e) or "per day" in str(e): raise SystemExit("STOPPED: the daily Gemini quota is used up (429 RESOURCE_EXHAUSTED, requests per day). Finished calls are saved; re-run with the same --run-id after the reset.")
                # Backoff: if the error names a retryDelay, wait that long +2s (max 120s); otherwise wait
                # 2^attempt seconds plus random jitter (max 60s). Retry up to self.retries times, then give up below.
                d = re.search(r"retryDelay.{0,6}?(\d+(?:\.\d+)?)s", str(e))     # per-minute limits: wait as long as the API asks (free tier)
                last = e; time.sleep(min(120, float(d.group(1)) + 2) if d else min(60, 2 ** attempt + random.random()))
        raise RuntimeError(f"Gemini call failed after {self.retries} tries: {type(last).__name__}: {str(last)[:200]}")
    # Names of the models the API offers (used to pick one stable model).
    def list_models(self):
        return sorted(m.name for m in self.client.models.list())
