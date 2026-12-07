"""Milestone 7 evaluation. Usage (from Phase3_M7/code):
  python evaluate.py --set development --answers <M5 run>/answers.json            # free to run, for tuning on the development letters
  python evaluate.py --set test --final --answers <M5 test run>/answers.json      # ONE-SHOT: the test set is scored once
Optional: --arm NAME=<answers.json> (repeat) adds an ablation arm (rows may carry 'risky' instead of 'option', for the no-bank prompt); --expert <filled rq4 sheet>.
The test set refuses to run without --final, refuses a second --final unless --force "reason" (logged), and refuses if the test run's pipeline differs from reports/freeze_record.json.
Every figure is computed on the joined rows of gold labels and answers; questions whose answer never varies across templates are reported as not evaluable, never as perfect."""
import argparse, hashlib, json, sys, time
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, metrics as M, bootstrap as B, scoring as S, baselines as BL

# Pipeline settings that must match freeze.py's record (same list as in freeze.py).
KEYS = ("model", "bank_hash", "prompt_hash", "prompt_version", "code_hash", "temperature", "k", "unfilled_template_policy", "thinking_level", "combined", "temperature0_run", "max_output_tokens")
# Short fingerprint of a file, stored in results so we can tell later which inputs were scored.
def sha_file(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
# Index answer rows by (letter, question) for quick lookup.
def by_key(rows): return {(r["letter"], r["qid"]): r for r in rows}

# Pair every gold label with the model's (or baseline's) answer for the same letter and question.
def join(arm, gold, ctx, flagged=None):
    out = []
    for g in gold:
        # rp = predicted risky flag: derived from the option, or taken directly for the no-bank arm.
        q = ctx["Q"][g["qid"]]; r = arm.get((g["letter"], g["qid"])); opt = r.get("option") if r else None
        rp = C.risky(q, opt) if opt is not None else (r.get("risky") if r else None)
        out.append({"letter": g["letter"], "qid": g["qid"], "template": g["template"], "read_mode": C.read_mode(ctx["manifest"][g["letter"]]), "party": q["party"],
                    "gold": g["option"], "pred": opt, "gold_values": g.get("values") or {}, "pred_values": (r.get("values") if r else None) or {}, "gold_ev": g.get("evidence_units") or [],
                    "pred_ev": ([e["unit_id"] for e in r.get("evidence", [])] if r and r.get("evidence") is not None else None),
                    "risky_gold": C.risky(q, g["option"]), "risky_pred": rp})
    return out

# Metric functions (rows -> number) in the form the bootstrap expects; all restricted to evaluable questions.
def make_metrics(Q, ev):
    # Exact-match accuracy of the chosen option.
    def accuracy(rs): rs = [r for r in rs if r["qid"] in ev]; return None if not rs else sum(r["gold"] == r["pred"] for r in rs) / len(rs)
    # Mean over questions of the per-question macro F1.
    def macro(rs):
        v = [M.macro_f1([r["gold"] for r in rs if r["qid"] == q], [r["pred"] for r in rs if r["qid"] == q]) for q in ev if any(r["qid"] == q for r in rs)]
        return None if not v else sum(v) / len(v)
    # Accuracy of the binary risky / not-risky call only.
    def risky_acc(rs): rs = [r for r in rs if r["qid"] in ev and r["risky_gold"] is not None]; return None if not rs else sum(r["risky_gold"] == r["risky_pred"] for r in rs) / len(rs)
    # Share of gold-extracted values (money, durations, text) that the prediction reproduced.
    def value_acc(rs):
        n = k = 0
        for r in rs:
            for name, g in r["gold_values"].items():
                if g is None: continue
                n += 1; ft = next((e["type"] for e in Q[r["qid"]]["extract"] if e["name"] == name), "text"); k += int(M.value_match(ft, g, r["pred_values"].get(name)))
        return None if not n else k / n
    return {"accuracy_evaluable": accuracy, "macro_f1_mean": macro, "risky_accuracy_evaluable": risky_acc, "value_accuracy": value_acc}

# Read the expert's template ranking sheet; return None if missing or not fully filled in.
def load_expert(path):
    if not path: return None
    s = json.load(open(path)); out = {}
    for party, rows in s["rankings"].items():
        if any(r["rank"] is None for r in rows): return None
        out[party] = {r["template_id"]: r["rank"] for r in rows}
    return out

# Run the whole evaluation: guards first, then metrics, bootstrap, RQ3/RQ4, then write the results file.
def main(argv=None):
    # Command-line options (defaults: development set, B=1000 bootstrap draws).
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=["development", "test"], default="development"); ap.add_argument("--answers", required=True); ap.add_argument("--arm", action="append", default=[])
    ap.add_argument("--gold"); ap.add_argument("--variability"); ap.add_argument("--expert"); ap.add_argument("--final", action="store_true"); ap.add_argument("--force"); ap.add_argument("--allow-changed-pipeline", action="store_true")
    ap.add_argument("--B", type=int, default=1000); ap.add_argument("--out", default=str(C.HERE / "reports")); ap.add_argument("--root", default=str(C.ROOT)); a = ap.parse_args(argv)
    # Load the bank, split and manifest, and make sure the reports folder exists.
    ctx = C.load(Path(a.root)); Q = ctx["Q"]; out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    gold_path = a.gold or str(Path(a.root) / "Phase3_M6/labels/gold_labels.json"); var_path = a.variability or str(Path(a.root) / "Phase3_M6/labels/variability.json")
    # RESULT: test set scored once, 2026-11-21 19:25; freeze check "matches": true, no mismatches; --force never used (m7_results_test_FINAL.json; PHASE3_DETAILED_REPORT.md 3.7)
    # Guard 1: the test set can only be scored with --final, so nobody peeks at it while tuning.
    if a.set == "test" and not a.final: sys.exit("The test set is scored once. Tune on --set development; run the test with --final when the pipeline is frozen.")
    freeze = {"recorded": False}
    if a.final:
        # Guard 2: the .scored_once marker means the test set was already scored; re-scoring needs --force and is logged.
        marker = out / ".scored_once"
        if marker.exists() and not a.force: sys.exit(f"REFUSED: the test set was already scored ({marker.read_text()[:120]}). Use --force \"reason\" only for a documented re-score.")
        if a.force: open(out / "rescoring.log", "a").write(f"{time.strftime('%Y-%m-%d %H:%M')} {a.force}\n")
        # Guard 3: compare the test run's settings with the frozen ones; any difference means the pipeline changed.
        fp, rp = out / "freeze_record.json",Path(a.answers).parent / "run_record.json"
        if fp.exists() and rp.exists():
            f, r = json.load(open(fp)), json.load(open(rp)); mm = {k: [f[k], r.get(k)] for k in KEYS if k in f and k in r and f[k] != r[k]}
            freeze = {"recorded": True, "matches": not mm, "mismatches": mm}
            if mm and not a.allow_changed_pipeline: sys.exit(f"REFUSED: the test run's pipeline differs from the frozen one: {mm}")
        else: freeze = {"recorded": fp.exists(), "note": "no freeze record or no run_record.json next to the answers: pipeline identity not verified"}
    # Load gold labels, the evaluable-question set and the numbered text units of each letter.
    gold, prov = C.load_gold(gold_path, a.set); ev = C.evaluable_questions(var_path, a.set); letters = sorted({g["letter"] for g in gold})
    units = {l: json.load(open(Path(a.root) / f"Phase3_M2/units/{l}.json"))["units"] for l in letters}
    # The model's answers, plus which of them the checks flagged for review.
    main_rows = json.load(open(a.answers)); main_arm = by_key(main_rows); flagged = {(r["letter"], r["qid"]): r.get("review") for r in main_rows}
    # The arms to compare: the model, its single-run variant and the keyword-rules baseline.
    arms = {"main": main_arm, "main_single_run": {k: {**v, "option": v.get("single_run_option")} for k, v in main_arm.items() if v.get("single_run_option")},
            "keyword_rules": BL.rules_baseline(Q, units, letters)}
    notes = []
    # TF-IDF is trained on development letters, so it is only scored on test (scoring it on dev would leak).
    if a.set == "test":
        dev_gold, _ = C.load_gold(gold_path, "development"); dev_units = {l: json.load(open(Path(a.root) / f"Phase3_M2/units/{l}.json"))["units"] for l in {g["letter"] for g in dev_gold}}
        arms["tfidf_trained_on_development_labels"] = BL.tfidf_baseline(Q, {**units, **dev_units}, dev_gold, letters)
    else: notes.append("the TF-IDF baseline is only computed for the test set: it trains on the development letters, so scoring it on them would leak")
    # Extra ablation arms given as NAME=path; drop any arm with no answers and say so in the notes.
    for spec in a.arm:
        name, path = spec.split("=", 1); arms[name] = by_key(json.load(open(path)))
    for n in [n for n, arm in arms.items() if not arm]: notes.append(f"arm {n} has no answers: not measured (main_single_run needs a temperature-0 run)"); del arms[n]
    # Join every arm with the gold labels so all metrics use the same row format.
    joined = {n: join(arm, gold, ctx) for n, arm in arms.items()}
    risky_only = [n for n, rs in joined.items() if all(r["pred"] is None for r in rs)]     # the no_bank ablation answers risky / not risky only
    if risky_only: notes.append(f"{risky_only} give only a risky / not-risky call: option and value metrics are not measured for them, only risky accuracy")
    # Assemble the results dictionary: inputs' fingerprints, freeze status, caveats and per-arm metrics.
    metrics = make_metrics(Q, ev); res ={"set": a.set, "final": bool(a.final), "generated": time.strftime("%Y-%m-%d %H:%M"), "inputs": {"answers": a.answers, "answers_sha": sha_file(a.answers), "gold_sha": sha_file(gold_path), "bank_hash": ctx["bank"]["bank_hash"]},
           "PROVISIONAL_LABELS": (prov or {}).get("reason") if prov else None, "pipeline_freeze": freeze, "letters": len(letters), "rows_per_arm": len(gold), "templates": len({g["template"] for g in gold}),
           "questions_evaluable": sorted(ev), "questions_not_evaluable": sorted(set(ctx["qids"]) - ev), "notes": notes,
           "metrics_by_arm": {n: M.evaluate(rows, Q, ev) for n, rows in joined.items()}}
    # Blank out option-based metrics for risky-only arms so they are not shown as zero.
    for n in risky_only: res["metrics_by_arm"][n] = {k: (None if k != "risky_accuracy_evaluable" and any(w in k for w in ("accuracy", "macro_f1", "value")) else v) for k, v in res["metrics_by_arm"][n].items()}
    # Template-level bootstrap intervals (B draws) for each headline metric, with paired differences vs. "main".
    res["bootstrap_over_templates"] ={m: B.bootstrap(joined if m == "risky_accuracy_evaluable" else {n: rs for n, rs in joined.items() if n not in risky_only}, fn, a.B) for m, fn in metrics.items()}
    # Where does the model do well or badly? Accuracy split by template, scan vs. digital letter, and party.
    mr = joined["main"]
    # RESULT: by template T05 38.7% (18 malformed answers) up to T12 90.3%; employee 72.0%, employer 87.1%; digital 77.7%, ocr 78.0%
    # (m7_results_test_FINAL.json main_breakdown; PHASE3_DETAILED_REPORT.md 4.3)
    res["main_breakdown"] = {"by_template": {t: M.evaluate([r for r in mr if r["template"] == t], Q, ev)["accuracy_evaluable"] for t in sorted({r["template"] for r in mr})},
                             "by_read_mode": {m: M.evaluate([r for r in mr if r["read_mode"] == m], Q, ev)["accuracy_evaluable"] for m in sorted({r["read_mode"] for r in mr})},
                             "by_party": {p: M.evaluate([r for r in mr if r["party"] == p], Q, ev)["accuracy_evaluable"] for p in sorted({r["party"] for r in mr})}}
    # RQ3 (are citations trustworthy?): reuse the M5 report's quote-check rates if it sits next to the answers.
    rep_path = Path(a.answers).parent / "m5_dev_report.json"; rq3 = {}
    if rep_path.exists():
        rr = json.load(open(rep_path)); rq3 = {k: rr.get(k) for k in ("json_valid_rate", "quote_verbatim_rate", "quote_exact_rate", "quote_in_other_unit", "quote_fuzzy", "quote_not_found", "review_rate", "tokens")}
    res["rq3"] = {**rq3, "evidence_overlap_with_gold": M.evidence_overlap(mr), "accepted_vs_sent_to_review": M.review_split([r for r in mr if r["pred"] is not None], flagged),
                  "note": "'supports the answer' needs a person; the overlap with the gold evidence units is only a proxy"}
    # RQ4: turn risky calls (model and gold) into party risk scores, per letter then per template.
    tmpl = {g["letter"]: g["template"] for g in gold}
    ans_model = {(r["letter"], r["qid"]): {"risky": r["risky_pred"], "agreement": (main_arm.get((r["letter"], r["qid"])) or {}).get("agreement", 1.0)} for r in mr if r["risky_pred"] is not None}
    ans_gold = {(r["letter"], r["qid"]): {"risky": r["risky_gold"], "agreement": 1.0} for r in mr if r["risky_gold"] is not None}
    # Weighted (w=(S+E)/4) vs unweighted scores; "soft" multiplies risk by agreement across runs.
    sc = {"model_weighted": S.letter_scores(ans_model, Q), "model_unweighted": S.letter_scores(ans_model, Q, weighted=False), "gold_weighted": S.letter_scores(ans_gold, Q), "gold_unweighted": S.letter_scores(ans_gold, Q, weighted=False),
          "model_weighted_soft": S.letter_scores(ans_model, Q, soft=True)}
    # Template-level scores, and the expert ranking if a filled sheet was given.
    tsc = {k: S.template_scores(v, tmpl) for k, v in sc.items()}; expert = load_expert(a.expert)
    # Rankings, model-vs-gold Spearman over letters, and the weight-sensitivity check.
    rq4 = {"template_scores": tsc, "template_rank_model_weighted": {p: S.rank_desc({t: d[p] for t, d in tsc["model_weighted"].items() if p in d}) for p in ("employee", "employer")},
           "letter_score_agreement_model_vs_gold_spearman": {p: S.spearman([sc["model_weighted"][l][p] for l in sorted(sc["model_weighted"]) if p in sc["model_weighted"][l] and p in sc["gold_weighted"].get(l, {})],
                                                                          [sc["gold_weighted"][l][p] for l in sorted(sc["model_weighted"]) if p in sc["model_weighted"][l] and p in sc["gold_weighted"].get(l, {})]) for p in ("employee", "employer")},
           "sensitivity_one_step_weight_changes": {p: S.sensitivity(ans_model, Q, tmpl, p) for p in ("employee", "employer")}}
    # Compare with the expert only on the test set; with 6 templates the result is indicative only.
    if expert and a.set == "test":
        rq4["expert_spearman"] = {k: {p: S.rq4(tsc[k], expert, p) for p in ("employee", "employer")} for k in ("model_weighted", "model_unweighted", "gold_weighted", "gold_unweighted")}
        rq4["note"] = "n = number of test templates (6): indicative only, not a significance test"
    else: rq4["expert_spearman"] = None; rq4["note"] = "no filled expert ranking sheet was given (or this is the development set): RQ4 is not computed, only the scores"
    res["rq4"] = rq4
    # Be explicit about what this run cannot tell us.
    res["not_measured"] = ["RQ1 (needs people: assisted versus manual drafting, blind rated)", "whether quoted text supports the answer, beyond the overlap proxy (needs a person)", "accuracy against human labels unless PROVISIONAL_LABELS is null"]
    # Save results; a final run also drops the .scored_once marker that blocks any second scoring.
    name = f"m7_results_{a.set}{'_FINAL' if a.final else ''}.json"; json.dump(res, open(out / name, "w"), indent=1, ensure_ascii=False)
    if a.final: open(out / ".scored_once", "w").write(json.dumps({"scored": res["generated"], "answers_sha": res["inputs"]["answers_sha"], "gold_sha": res["inputs"]["gold_sha"]}))
    # Print a one-line summary per arm.
    m = res["metrics_by_arm"]; print(f"wrote {out / name}\n" + ("PROVISIONAL LABELS: " + res["PROVISIONAL_LABELS"] + "\n" if prov else "") +
          "\n".join(f"  {n:38s} acc(evaluable) {v['accuracy_evaluable']}  macroF1 {v['macro_f1_mean_over_evaluable_questions']}  risky-acc {v['risky_accuracy_evaluable']}  values {v['value_accuracy']}" for n, v in m.items()))
    return res

if __name__ == "__main__": main()
