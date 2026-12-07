"""RQ4 supplement (user's choice, 2026-11-21): recompute the RQ4 scores from the SAME scored test answers with the enforceability factors L
corrected by the human legal review (Phase3_M4/legal_check/human_review_sheet.json, rows with a corrected_factor). Bank 0.1 and
reports/m7_results_test_FINAL.json are not changed and no model is called; this is a sensitivity result beside the official one.
Self-check: with no corrections applied it must reproduce the official RQ4 numbers exactly, or it stops.
Usage (from Phase3_M7/code): python rq4_human_factors.py --answers <test run>/answers.json --expert <ranking sheet>"""
import argparse, copy, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, scoring as S
from evaluate import join, load_expert, by_key

# Compute the RQ4 numbers (scores, expert Spearman, sensitivity) for a given bank Q; same recipe as evaluate.py.
def rq4_block(Q, mr, main_arm, tmpl, expert):
    # Model and gold answers as risky flags (+ agreement across runs for the model).
    am = {(r["letter"], r["qid"]): {"risky": r["risky_pred"], "agreement": (main_arm.get((r["letter"], r["qid"])) or {}).get("agreement", 1.0)} for r in mr if r["risky_pred"] is not None}
    ag = {(r["letter"], r["qid"]): {"risky": r["risky_gold"], "agreement": 1.0} for r in mr if r["risky_gold"] is not None}
    # Four score variants, then roll letters up to templates.
    sc = {"model_weighted": S.letter_scores(am, Q), "model_unweighted": S.letter_scores(am, Q, weighted=False), "gold_weighted": S.letter_scores(ag, Q), "gold_unweighted": S.letter_scores(ag, Q, weighted=False)}
    tsc = {k: S.template_scores(v, tmpl) for k, v in sc.items()}
    return {"template_scores": tsc, "expert_spearman": {k: {p: S.rq4(tsc[k], expert, p) for p in ("employee", "employer")} for k in tsc} if expert else None,
            "sensitivity_one_step_weight_changes": {p: S.sensitivity(am, Q, tmpl, p) for p in ("employee", "employer")}}

# Recompute RQ4 twice (bank factors, then human-corrected factors) from the same already-scored answers.
# RESULT: "official RQ4 reproduced exactly"; K.V.'s factors lower employee scores slightly (T03 62.41 to 59.30), no Spearman value changes (Phase3_M7/reports/rq4_human_factors_supplement.json)
def main(argv=None):
    # Command-line options.
    ap =argparse.ArgumentParser(); ap.add_argument("--answers", required=True); ap.add_argument("--expert"); ap.add_argument("--root", default=str(C.ROOT))
    ap.add_argument("--official", default=str(C.HERE / "reports/m7_results_test_FINAL.json")); ap.add_argument("--out", default=str(C.HERE / "reports/rq4_human_factors_supplement.json")); a = ap.parse_args(argv)
    # Load the bank and the human legal-review sheet.
    root = Path(a.root); ctx = C.load(root); Q = ctx["Q"]
    review =json.load(open(root / "Phase3_M4/legal_check/human_review_sheet.json", encoding="utf-8"))["rows"]
    # Only rows the reviewer marked "changed" with a new factor become corrections {qid: new L}.
    corr = {r["qid"]: float(r["corrected_factor"]) for r in review if r.get("decision") == "changed" and r.get("corrected_factor") not in (None, "")}
    # Read test gold labels and the saved answers (no model call, no re-scoring), then join them.
    gold, _ = C.load_gold(root / "Phase3_M6/labels/gold_labels.json", "test"); main_arm = by_key(json.load(open(a.answers, encoding="utf-8")))
    mr = join(main_arm, gold, ctx); tmpl = {g["letter"]: g["template"] for g in gold}; expert = load_expert(a.expert)
    # Self-check: with the original factors we must reproduce the official scores exactly, else stop.
    base = rq4_block(Q, mr, main_arm, tmpl, expert); off = json.load(open(a.official, encoding="utf-8"))["rq4"]
    if base["template_scores"] != {k: off["template_scores"][k] for k in base["template_scores"]}: sys.exit("self-check failed: cannot reproduce the official RQ4 scores")
    # Copy the bank (so the original is untouched), apply the human factors, and recompute.
    Qh = copy.deepcopy(Q)
    for q, f in corr.items(): Qh[q]["legal"]["factor"] = f
    hum = rq4_block(Qh, mr, main_arm, tmpl, expert)
    # Write the supplement file: factor changes plus both result blocks side by side.
    out = {"what":"RQ4 recomputed with the human-reviewed enforceability factors; official results unchanged (bank 0.1, scored once)", "answers": a.answers, "expert_sheet": a.expert,
           "factor_changes": {q: {"bank_0.1": Q[q]["legal"]["factor"], "human": f} for q, f in sorted(corr.items())},
           "reviewed_rows": len([r for r in review if r.get("decision")]), "self_check": "official RQ4 reproduced exactly", "official": base, "with_human_factors": hum}
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1); print(json.dumps({"factor_changes": out["factor_changes"], "official_spearman": base["expert_spearman"], "human_factor_spearman": hum["expert_spearman"]}, indent=1))
    return out

if __name__ == "__main__": main()
