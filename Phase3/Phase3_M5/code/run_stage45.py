"""Stages 4 and 5 runner. Examples (from the Phase3_M5 folder):
  python code/run_stage45.py --backend mock --letters OL14,OL36 --questions E03,E04,E11 --dry-run      # prompts and token counts, no model call
  python code/run_stage45.py --backend gemini --smoke-test                                              # one tiny call to prove the key and model work
  python code/run_stage45.py --backend gemini --letters OL14,OL17 --questions E03,E04,E07,E11 --pilot  # the small pilot
  python code/run_stage45.py --backend gemini --letters dev                                             # full development pass (asks nothing: check cost first)
  python code/run_stage45.py --aggregate-only RUN_ID                                                    # re-run the checks on saved responses, no API calls
Test letters are refused unless --allow-test AND the environment variable ALLOW_TEST=1; every use is logged."""
import argparse, datetime, hashlib, json, os, platform, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
# Make sibling modules importable when the script is run from another folder.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompts, check, backends, report

# HERE = the Phase3_M5 folder. ts() = timestamp string; sha() = short 12-char SHA-256 fingerprint of a string.
HERE = Path(__file__).resolve().parent.parent
def ts(): return datetime.datetime.now().isoformat(timespec="seconds")
def sha(s): return hashlib.sha256(s.encode()).hexdigest()[:12]

# Load everything a run needs: the bank, the development/test split, per-letter info, and which units come from
# unfilled templates (these are excluded as evidence). split_hash ties the run to one version of the split.
def load_ctx(root):
    bank = json.load(open(root / "Phase3_M4/bank/bank_0.1.json"))
    split = json.load(open(root / "Phase3_M1_offer_letters/split.json"))
    manifest = {m["letter_id"]: m for m in json.load(open(root / "Phase3_M1_offer_letters/manifest.json"))["letters"]}
    sets = {s: [l for t in split["sets"][s]["templates"] for l in t["letters"]] for s in ("development", "test")}
    names = json.load(open(root / "Phase3_M3/cluster_names.json"))["clusters"]
    # Clusters named "unfilled..." are blank forms; collect their units per letter in excluded[letter].
    unfilled = {c for c, v in names.items() if v[0].startswith("unfilled")}
    excluded = {}
    for uid, a in json.load(open(root / "Phase3_M3/unit_assignments.json")).items():
        if a["cluster"] in unfilled:
            for o in a["occurs"]: excluded.setdefault(o["letter"], set()).add(o["unit"])
    return {"bank": bank, "Q": {q["id"]: q for q in bank["questions"]}, "manifest": manifest, "sets": sets, "excluded": excluded, "split_hash": sha(json.dumps(split, sort_keys=True))}

# A letter is "ocr" (scanned, garbled text) if at least half its pages needed OCR, else "digital"; load its numbered units.
def read_mode(m): return "ocr" if m["ocr_pages"] >= max(1, m["n_pages"]) / 2 else "digital"
def load_units(root, letter): return json.load(open(root / f"Phase3_M2/units/{letter}.json"))["units"]

# Turn --letters into a list: dev / test / all, or a comma list of ids (must exist and be in the running example).
def select_letters(arg, ctx):
    if arg in ("dev", "development"): return ctx["sets"]["development"], "development"
    if arg == "test": return ctx["sets"]["test"], "test"
    if arg == "all": return ctx["sets"]["development"] + ctx["sets"]["test"], "all"
    ls = [x.strip() for x in arg.split(",") if x.strip()]
    bad = [l for l in ls if l not in ctx["manifest"] or not ctx["manifest"][l]["in_running_example"]]
    if bad: sys.exit(f"unknown or out-of-scope letters: {bad}")
    return ls, "custom"

# Safety guard: test letters are scored once at milestone 7, so refuse unless both --allow-test and ALLOW_TEST=1
# are set, and log every deliberate use.
# RESULT: every test-letter use is logged; the scored run test_k1_lite started 2026-11-21 19:24 (Phase3_M5/runs/test_access.log, runs/test_k1_lite/run_record.json)
def guard_test(letters, ctx, args, run_id):
    hit = [l for l in letters if l in ctx["sets"]["test"]]
    if not hit: return
    if not (args.allow_test and os.environ.get("ALLOW_TEST") == "1"):
        sys.exit(f"REFUSED: {hit} are TEST letters. They are scored once, at milestone 7. To override deliberately: --allow-test and ALLOW_TEST=1.")
    (HERE / "runs").mkdir(exist_ok=True)
    with open(HERE / "runs/test_access.log", "a") as f: f.write(f"{ts()} run={run_id} letters={hit}\n")
    print("WARNING: running on test letters; logged in runs/test_access.log")

# List the calls to make as (letter, question, run tag, temperature). Tags r0..r(k-1) are the repeated runs at
# temperature T; t0 is an optional extra run at temperature 0. Combined mode has one task per letter (question None).
def tasks_for(letters, qids, k, T, combined=False, t0_run=True):
    if combined: return [(l, None, f"r{i}", T) for l in letters for i in range(k)] + ([(l, None, "t0", 0.0) for l in letters] if t0_run else [])
    return [(l, q, f"r{i}", T) for l in letters for q in qids for i in range(k)] + ([(l, q, "t0", 0.0) for l in letters for q in qids] if t0_run else [])

# Pick the prompt for a combined call: normal, no_headings ablation (headings left out), or no_bank ablation.
def combined_prompt(letter, units, qs, excl, cfg):
    """(system, user, schema) for one combined call; cfg['ablation'] picks the milestone 7 ablation prompts."""
    abl = cfg.get("ablation")
    if abl == "no_bank": return (*prompts.build_nobank_prompt(letter, units, qs, excl), prompts.nobank_schema(qs))
    return (*prompts.build_combined_prompt(letter, units, qs, excl, headings=abl != "no_headings"), prompts.combined_schema(qs))

# Shape check for one no_bank item: answer is one of the three allowed words and evidence is a list of unit_id/quote.
def parse_nobank(part):
    ok = isinstance(part, dict) and part.get("answer") in prompts.NO_BANK_ANSWERS and isinstance(part.get("evidence"), list) \
        and all(isinstance(e, dict) and isinstance(e.get("unit_id"), str) and isinstance(e.get("quote"), str) for e in part["evidence"])
    return (part, []) if ok else (None, ["answer is not risky / not risky / not addressed with an evidence list"])

def run_combined_task(t, ctx, root, backend, cfg, run_dir, units_cache, qids):
    """One call answers every question for one letter. The full reply is saved first (raw_calls/), then split into the same
    per-question files the per-question mode writes (raw/<letter>/<qid>/<tag>.json), so the checks and report are unchanged."""
    letter, _, tag, temp = t; call_out = run_dir / "raw_calls" / letter / f"{tag}.json"
    # Resume support: if this call's outputs are all on disk already, do nothing (a rerun with the same run id is free).
    if call_out.exists() and all((run_dir / "raw" / letter / q / f"{tag}.json").exists() for q in qids): return
    # Build the prompt; units from unfilled templates are marked only under the "exclude_evidence" policy.
    qs = [ctx["Q"][q] for q in qids]; units = units_cache[letter]; excl = ctx["excluded"].get(letter, set()) if cfg["unfilled_template_policy"] == "exclude_evidence" else set()
    system, user, schema = combined_prompt(letter, units, qs, excl, cfg)
    # Reuse a saved reply if there is one (no new API call); otherwise call the model and save the raw reply at once,
    # with model, prompt version and prompt hash, so a response is never lost.
    if call_out.exists(): call = json.load(open(call_out))
    else:
        t0 = time.time(); r = backend.generate(system, user, temp, context={"letter": letter, "questions": qs, "units": units, "tag": tag, "ablation": cfg.get("ablation")}, schema=schema if cfg.get("combined_response_schema", True) else None)
        call = {"letter": letter, "questions": qids, "tag": tag, "temperature": temp, "backend": backend.name, "model": r.get("model"), "model_version": r.get("model_version"), "prompt_version": prompts.PROMPT_VERSION,
                "prompt_sha": sha(system + user), "usage": r["usage"], "latency_s": round(time.time() - t0, 2), "raw_text": r["text"], "ts": ts()}
        call_out.parent.mkdir(parents=True, exist_ok=True); json.dump(call, open(call_out, "w"), indent=1, ensure_ascii=False)
    # Parse the whole reply (strip a code fence first); remember an error message if it is not a JSON object.
    t_ = re.sub(r"^```(?:json)?\s*|\s*```$", "", (call["raw_text"] or "").strip())
    try: whole = json.loads(t_)
    except ValueError as e: whole, whole_err = None, f"reply is not valid JSON: {str(e)[:60]}"
    else: whole_err = None if isinstance(whole, dict) else "reply is not a JSON object"
    # Which key of the reply belongs to each question (no_bank: questions in the same group share one item).
    key = {q: k for k, _, _, ids in prompts.nobank_groups(qs) for q in ids} if cfg.get("ablation") == "no_bank" else {q: q for q in qids}
    # Split the reply into one per-question file, with parse errors recorded rather than raised.
    for q in qids:
        part = whole.get(key[q]) if isinstance(whole, dict) else None
        if whole_err: parsed, errs = None, [whole_err]
        elif part is None: parsed, errs = None, [f"no answer for {key[q]} in the reply"]
        elif cfg.get("ablation") == "no_bank": parsed, errs = parse_nobank(part)
        else: parsed, errs = check.parse_response(json.dumps(part) if isinstance(part, dict) else str(part))
        rec = {"letter": letter, "qid": q, "tag": tag, "temperature": temp, "backend": call["backend"], "model": call["model"], "prompt_version": call["prompt_version"], "prompt_sha": call["prompt_sha"],
               "combined_call": f"raw_calls/{letter}/{tag}.json", "usage": None, "latency_s": 0, "raw_text": json.dumps(part, ensure_ascii=False) if part is not None else None, "parsed": parsed, "parse_errors": errs, "ts": call["ts"]}
        out = run_dir / "raw" / letter / q / f"{tag}.json"; out.parent.mkdir(parents=True, exist_ok=True); json.dump(rec, open(out, "w"), indent=1, ensure_ascii=False)

# Per-question mode: one call for one (letter, question, run). Skips work already saved on disk (resumable).
def run_task(t, ctx, root, backend, cfg, run_dir, units_cache):
    letter, qid, tag, temp = t; out = run_dir / "raw" / letter / qid / f"{tag}.json"
    if out.exists(): return json.load(open(out))
    q = ctx["Q"][qid]; units = units_cache[letter]; excl = ctx["excluded"].get(letter, set()) if cfg["unfilled_template_policy"] == "exclude_evidence" else set()
    system, user = prompts.build_prompt(letter, units, q, excl)
    # Call the model, check the reply's shape, and save the full record (prompt hash, usage, latency, raw text).
    t0 = time.time(); r = backend.generate(system, user, temp, context={"letter": letter, "question": q, "units": units, "tag": tag}, schema=prompts.response_schema(q))
    parsed, errs = check.parse_response(r["text"])
    rec = {"letter": letter, "qid": qid, "tag": tag, "temperature": temp, "backend": backend.name, "model": r.get("model"), "prompt_version": prompts.PROMPT_VERSION, "prompt_sha": sha(system + user),
           "usage": r["usage"], "latency_s": round(time.time() - t0, 2), "raw_text": r["text"], "parsed": parsed, "parse_errors": errs, "ts": ts()}
    out.parent.mkdir(parents=True, exist_ok=True); json.dump(rec, open(out, "w"), indent=1, ensure_ascii=False)
    return rec

def finalize_nobank(run_dir, ctx, root, record):
    """no_bank ablation: one row per letter and question with a boolean 'risky' (true only for 'risky') and option null; quotes are checked, nothing else."""
    # Count quotes found verbatim (exact or normalised) across all items; nothing else is checked in this ablation.
    rows, units_cache, n_quotes, n_ok = [], {}, 0, 0
    for f in sorted((run_dir / "raw").glob("*/*/*.json")):
        r = json.load(open(f, encoding="utf-8")); l = r["letter"]; p = r["parsed"]
        if l not in units_cache: units_cache[l] = {u["id"]: u["text"] for u in load_units(root, l)}
        ev = []
        for e in (p or {}).get("evidence", []):
            st, uid, _ = check.find_quote(e["quote"], units_cache[l], e["unit_id"]); n_quotes += 1; n_ok += st in ("exact", "normalised")
            ev.append({**e, "quote_status": st, "found_in": uid})
        # One answer row per letter and question; "risky" is true only when the model said "risky" (None if unparsed).
        m = ctx["manifest"][l]
        rows.append({"letter": l, "qid": r["qid"], "option": None, "risky": (p["answer"] == "risky") if p else None, "answer": p["answer"] if p else None, "evidence": ev,
                     "reason": p.get("reason") if p else None, "review": p is None, "review_reasons": r["parse_errors"], "template": m["template_id"], "employer": m["employer"],
                     "read_mode": read_mode(m), "set": "test" if l in ctx["sets"]["test"] else "development"})
    json.dump(rows, open(run_dir / "answers.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    # Token totals come from the real API calls (raw_calls), not from the per-question copies.
    calls = [json.load(open(f, encoding="utf-8")) for f in sorted((run_dir / "raw_calls").glob("*/*.json"))]
    tok = lambda k_: sum((c["usage"] or {}).get(k_) or 0 for c in calls)
    return {"ablation": "no_bank", "run_id": record["run_id"], "model": record["model"], "calls": len(calls), "answers": len(rows),
            "json_valid_rate": round(sum(x["review"] is False for x in rows) / max(1, len(rows)), 4), "quote_verbatim_rate": round(n_ok / n_quotes, 4) if n_quotes else None,
            "answer_counts": {str(a): sum(x["answer"] == a for x in rows) for a in prompts.NO_BANK_ANSWERS + [None]},
            "tokens": {k_: tok(k_) for k_ in ("input_tokens", "output_tokens", "thinking_tokens")}, "cost_usd": None}

# Turn the saved raw answers of a run into answers.json, review_queue.json and a report. No API calls, so it can be
# re-run on saved data (--aggregate-only).
def finalize(run_dir, ctx, root, cfg):
    record = json.load(open(run_dir / "run_record.json")); k = record["k"]; excl_policy = cfg["unfilled_template_policy"]
    if record.get("ablation") == "no_bank":
        rep = finalize_nobank(run_dir, ctx, root, record); name = ("m5_MOCK_" if record["backend"] == "mock" else "m5_") + "no_bank_report.json"
        (HERE / "reports").mkdir(exist_ok=True); json.dump(rep, open(HERE / "reports" / name, "w"), indent=1); json.dump(rep, open(run_dir / name, "w"), indent=1)
        return rep, name
    # Run the checks on every saved answer, group them by (letter, question), and add up usage stats.
    units_cache, by = {}, {}; stats = {"calls": 0, "json_valid": 0, "input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0, "latency": 0.0}
    for f in sorted((run_dir / "raw").glob("*/*/*.json")):
        r = json.load(open(f)); l, qid = r["letter"], r["qid"]
        if l not in units_cache: units_cache[l] = load_units(root, l)
        q = ctx["Q"][qid]; excl = ctx["excluded"].get(l, set()) if excl_policy == "exclude_evidence" else set()
        r["check"] = check.check_answer(r["parsed"], q, units_cache[l], excl, cfg) if r["parsed"] else {"option_ok": False, "failures": ["invalid_json"], "flags": [], "evidence": [], "values": {}}
        by.setdefault((l, qid), []).append(r)
        u = r["usage"] or {}; stats["calls"] += 1; stats["json_valid"] += int(r["parsed"] is not None); stats["latency"] += r.get("latency_s", 0) or 0
        stats["input_tokens"] += u.get("input_tokens") or 0; stats["output_tokens"] += u.get("output_tokens") or 0; stats["thinking_tokens"] += u.get("thinking_tokens") or 0
    calls = sorted((run_dir / "raw_calls").glob("*/*.json"))
    if calls:     # combined mode: tokens, time and call count come from the real API calls; json_valid stays per answer
        stats.update({"answers": stats["calls"], "calls": len(calls), "input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0, "latency": 0.0})
        for f in calls:
            c = json.load(open(f)); u = c["usage"] or {}; stats["latency"] += c.get("latency_s", 0) or 0
            stats["input_tokens"] += u.get("input_tokens") or 0; stats["output_tokens"] += u.get("output_tokens") or 0; stats["thinking_tokens"] += u.get("thinking_tokens") or 0
    # Combine the k runs of each question into one answer (modal option, agreement, review flag) and add letter info.
    answers = []
    for (l, qid), runs in sorted(by.items()):
        a = check.aggregate(runs, ctx["Q"][qid], k, cfg["agreement_threshold"])
        rep_tags = {r["tag"]: r for r in runs}
        main = next((r for r in runs if r.get("parsed") and r["parsed"]["option"] == a["option"] and r["tag"].startswith("r")), None)
        a.update({"letter": l, "qid": qid, "template": ctx["manifest"][l]["template_id"], "employer": ctx["manifest"][l]["employer"], "read_mode": read_mode(ctx["manifest"][l]),
                  "set": "test" if l in ctx["sets"]["test"] else "development", "_evidence_checks": main["check"]["evidence"] if main else [], "_value_checks": main["check"]["values"] if main else {}})
        answers.append(a)
    # Save all answers, and the subset needing review; keys starting with "_" are internal and left out.
    json.dump([{k_: v for k_, v in a.items() if not k_.startswith("_")} for a in answers], open(run_dir / "answers.json", "w"), indent=1, ensure_ascii=False)
    json.dump([{k_: v for k_, v in a.items() if not k_.startswith("_")} for a in answers if a["review"]], open(run_dir / "review_queue.json", "w"), indent=1, ensure_ascii=False)
    rep = report.build(answers, stats, record, cfg)
    name = "m5_MOCK_pipeline_test_report.json" if record["backend"] == "mock" else "m5_dev_report.json"
    # the copy in the run folder keeps the name evaluate.py reads; the shared copy in reports/ is named by set or ablation, so a test or ablation run never overwrites the dev report
    tag = record.get("ablation") or ("" if record.get("split_label") == "development" else record.get("split_label") if record.get("split_label") != "custom" else record["run_id"])
    shared = name.replace("dev_report", f"{tag}_report") if tag and record["backend"] != "mock" else name
    (HERE / "reports").mkdir(exist_ok=True); json.dump(rep, open(HERE / "reports" / shared, "w"), indent=1)
    json.dump(rep, open(run_dir / name, "w"), indent=1); name = shared
    return rep, name

# Command-line entry point: parse options, guard test letters, build the task list, run (or dry-run), then finalize.
def main():
    if not sys.flags.utf8_mode: sys.exit("Set PYTHONUTF8=1 first (Windows reads and writes these files as cp1252 otherwise; see CLAUDE.md section 3).")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=["mock", "gemini"], default="mock"); ap.add_argument("--model"); ap.add_argument("--letters", default="dev"); ap.add_argument("--questions", default="all")
    ap.add_argument("--k", type=int); ap.add_argument("--temperature", type=float); ap.add_argument("--workers", type=int); ap.add_argument("--run-id")
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--pilot", action="store_true", help="refuses more than 2 letters and 6 questions"); ap.add_argument("--smoke-test", action="store_true")
    ap.add_argument("--list-models", action="store_true"); ap.add_argument("--aggregate-only"); ap.add_argument("--allow-test", action="store_true")
    ap.add_argument("--root", default=str(HERE.parent)); ap.add_argument("--mock-fault-rate", type=float, default=0.0)
    ap.add_argument("--record-only", action="store_true", help="write the run record for these settings and stop (no calls); for freezing")
    ap.add_argument("--ablation", choices=["no_headings", "no_bank"], help="milestone 7 ablation: forces k=1, temperature 0, combined, no t0 run")
    a = ap.parse_args(); root = Path(a.root); cfg = json.load(open(HERE / "config/m5_config.json"))
    # Command-line options override the config file; an ablation forces its fixed settings.
    for k_, v in (("k", a.k), ("temperature", a.temperature), ("workers", a.workers), ("model", a.model)):
        if v is not None: cfg[k_] = v
    if a.ablation: cfg.update(k=1, temperature=0.0, combined=True, temperature0_run=False, ablation=a.ablation)
    # Utility modes: list available models, or send one tiny call to prove the key and model work.
    if a.list_models or a.smoke_test:
        b = backends.GeminiBackend(cfg["model"] or "unset", cfg["max_output_tokens"], thinking_level=cfg.get("thinking_level"))
        if a.list_models: print("\n".join(b.list_models())); return
        if not cfg["model"]: sys.exit("set 'model' in config/m5_config.json or pass --model")
        r = b.generate("Reply with JSON only.", 'Return {"ok": true}', 0.0); print("model replied:", r["text"][:200], "| usage:", r["usage"]); return
    # Re-check a finished run from its saved files, without any API call.
    ctx = load_ctx(root)
    if a.aggregate_only:
        rep, name = finalize(HERE / "runs" / a.aggregate_only, ctx, root, cfg); print("re-checked; wrote reports/" + name); print(json.dumps({k_: rep[k_] for k_ in ("answers", "review_rate", "quote_verbatim_rate", "json_valid_rate")})); return
    # Choose letters and questions, and check them; the pilot size limit protects the free quota.
    letters, label = select_letters(a.letters, ctx)
    qids = sorted(ctx["Q"]) if a.questions == "all" else [x.strip() for x in a.questions.split(",")]
    bad = [q for q in qids if q not in ctx["Q"]]
    if bad: sys.exit(f"unknown questions {bad}")
    if a.pilot and (len(letters) > 2 or len(qids) > 6): sys.exit("--pilot allows at most 2 letters and 6 questions")
    # Run id: given by the user (to resume) or made from a timestamp, with prefixes for mock and ablation runs.
    run_id = a.run_id or (("mock_" if a.backend == "mock" else "") + (f"{a.ablation}_" if a.ablation else "") + datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
    guard_test(letters, ctx, a, run_id)
    combined, t0_run = cfg.get("combined", False), cfg.get("temperature0_run", True)
    tasks = tasks_for(letters, qids, cfg["k"], cfg["temperature"], combined, t0_run); units_cache = {l: load_units(root, l) for l in letters}
    # Dry run: build every prompt and estimate size (about 4 characters per token) and cost; no model call is made.
    if a.dry_run:
        tot = 0
        for (l, q, tag, T) in tasks:
            excl = ctx["excluded"].get(l, set())
            s, u, _ = combined_prompt(l, units_cache[l], [ctx["Q"][x] for x in qids], excl, cfg) if combined else (* prompts.build_prompt(l, units_cache[l], ctx["Q"][q], excl), None); tot += (len(s) + len(u)) // 4
        out_est = len(tasks) * 300 * (len(qids) if combined else 1); pr = cfg["prices_per_million_tokens_usd"]
        runs = f"{cfg['k']} runs" + (" + 1 temperature-0 run" if t0_run else "")
        print(f"DRY RUN: {len(letters)} letters x ({runs}) x {'1 call answering ' + str(len(qids)) + ' questions' if combined else str(len(qids)) + ' questions'} = {len(tasks)} calls; each letter is sent {len(tasks) // len(letters)} times")
        print(f"estimated input tokens {tot:,} (4 characters per token) and about {out_est:,} output tokens; count with the model's own tokenizer before relying on it")
        print("estimated cost: " + (f"{tot / 1e6 * pr['input'] + out_est / 1e6 * pr['output']:.2f} USD" if pr["input"] is not None else "prices not set in config/m5_config.json (check the provider's current price page)"))
        print("prefix caching: the letter comes first in every prompt, so check whether the provider's context caching applies; it can cut the input cost a lot")
        return
    # Pick the backend: real Gemini (needs a model name) or the offline mock.
    if a.backend == "gemini":
        if not cfg["model"]: sys.exit("set 'model' in config/m5_config.json or pass --model (see --list-models); use one stable, non-preview model")
        backend = backends.GeminiBackend(cfg["model"], cfg["max_output_tokens"], thinking_level=cfg.get("thinking_level"))
    else:
        backend = backends.MockBackend(fault_rate=a.mock_fault_rate); print("*** MOCK BACKEND: a fake model for testing the pipeline. Results are NOT model results. ***")
    run_dir = HERE / "runs" / run_id; run_dir.mkdir(parents=True, exist_ok=True)
    # Run record: every setting and fingerprint (bank, split, prompt, code) so a result can be tied to what produced it.
    # code_hash covers these four source files; freeze.py uses it to detect changes after the freeze.
    src = "".join(open(HERE / "code" / f).read() for f in ("prompts.py", "check.py", "parsers.py", "run_stage45.py"))
    record = {"run_id": run_id, "started": ts(), "backend": a.backend, "model": cfg["model"] if a.backend == "gemini" else "mock", "temperature": cfg["temperature"], "k": cfg["k"], "split_label": label,
              "letters": letters, "questions": qids, "bank_version": ctx["bank"]["version"], "bank_hash": ctx["bank"]["bank_hash"], "split_hash": ctx["split_hash"], "prompt_version": prompts.PROMPT_VERSION,
              "prompt_hash": prompts.prompt_hash(), "code_hash": sha(src), "unfilled_template_policy": cfg["unfilled_template_policy"], "python": platform.python_version(), "calls_planned": len(tasks),
              "combined": combined, "temperature0_run": t0_run, "max_output_tokens": cfg["max_output_tokens"], "thinking_level": cfg.get("thinking_level"), "ablation": cfg.get("ablation"), "combined_response_schema": cfg.get("combined_response_schema", True)}
    json.dump(record, open(run_dir / "run_record.json", "w"), indent=1)
    # --record-only stops here: the record is what freezing needs, and no calls are made.
    if a.record_only: print(f"wrote runs/{run_id}/run_record.json only (no calls): use it with Phase3_M7/code/freeze.py"); return
    # Run all tasks on a thread pool; f.result() re-raises any error (e.g. quota stop), and finished work stays saved.
    done = 0; t0 = time.time()
    with ThreadPoolExecutor(max_workers=max(1, cfg["workers"])) as ex:
        futs = [ex.submit(run_combined_task, t, ctx, root, backend, cfg, run_dir, units_cache, qids) if combined else ex.submit(run_task, t, ctx, root, backend, cfg, run_dir, units_cache) for t in tasks]
        for f in futs:
            f.result(); done += 1
            if combined or done % 25 == 0 or done == len(tasks): print(f"  {done}/{len(tasks)} calls  ({time.time() - t0:.0f}s)", flush=True)
    # Stamp the finish time, then run the checks and write the answers and report.
    record["finished"] = ts(); json.dump(record, open(run_dir / "run_record.json", "w"), indent=1)
    rep, name = finalize(run_dir, ctx, root, cfg)
    print(f"\nwrote reports/{name}  and  runs/{run_id}/answers.json, review_queue.json")
    print(json.dumps({k_: rep[k_] for k_ in ("calls", "json_valid_rate", "quote_verbatim_rate", "value_parse_rate", "review_rate", "agreement_distribution", "answer_counts", "tokens", "cost_usd") if k_ in rep}, indent=1))

if __name__ == "__main__": main()
