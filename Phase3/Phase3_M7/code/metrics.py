"""Metrics. Every number is computed on joined rows: {letter, qid, template, read_mode, party, gold, pred, gold_values, pred_values, gold_ev, pred_ev, risky_gold, risky_pred}.
Questions whose answer never varies across the templates are 'not evaluable': they are reported separately and never counted as perfect."""
from collections import Counter

# Macro F1: compute F1 for each answer label, then average them so rare labels count as much as common ones.
# RESULT: main macro-F1 0.5485 [0.5078, 0.7225]; lowest E12 0.107, E08 0.188, E15 0.224 (m7_results_test_FINAL.json)
def macro_f1(gold, pred):
    labels = sorted(set(gold) | set(pred), key=str); f = []   # a missing answer (None) counts as its own wrong label
    for l in labels:
        # tp/fp/fn = true positives, false positives, false negatives for label l.
        tp = sum(g == l and p == l for g, p in zip(gold, pred)); fp = sum(g != l and p == l for g, p in zip(gold, pred)); fn = sum(g == l and p != l for g, p in zip(gold, pred))
        # F1 = 2tp / (2tp + fp + fn); guard the 0/0 case.
        f.append(0.0 if (2 * tp + fp + fn) == 0 else 2 * tp / (2 * tp + fp + fn))
    return sum(f) / len(f) if f else None

# Does a predicted extracted value equal the gold one? Numbers get a small tolerance, text is compared loosely.
def value_match(ftype, g, p):
    if g is None or p is None: return False
    if ftype == "money": return abs(float(g) - float(p)) <= 0.5   # within half a rupee (rounding)
    if ftype == "duration": return abs(float(g) - float(p)) <= 0.01   # tiny float tolerance on durations
    return str(g).strip().lower() == str(p).strip().lower()

def evaluate(rows, Q, evaluable):
    """rows: joined rows of one arm. Returns the metrics dictionary (None where there is nothing to measure)."""
    out = {"rows": len(rows)}
    # Plain accuracy helper: share of rows where the two keys agree (None if there are no rows).
    def acc(rs, key_g="gold", key_p="pred"): return None if not rs else round(sum(r[key_g] == r[key_p] for r in rs) / len(rs), 4)
    # Split rows: evaluable questions count toward headline numbers, the rest are reported on their own.
    ev = [r for r in rows if r["qid"] in evaluable]; non = [r for r in rows if r["qid"] not in evaluable]
    out.update({"accuracy_evaluable": acc(ev), "rows_evaluable": len(ev), "accuracy_not_evaluable_questions": acc(non), "rows_not_evaluable": len(non),
                "risky_accuracy_evaluable": acc([r for r in ev if r["risky_gold"] is not None], "risky_gold", "risky_pred")})
    # Macro F1 per question, then the mean over questions.
    perq = {}
    for q in sorted({r["qid"] for r in ev}):
        rs = [r for r in ev if r["qid"] == q]; perq[q] = macro_f1([r["gold"] for r in rs], [r["pred"] for r in rs])
    out["macro_f1_mean_over_evaluable_questions"] = None if not perq else round(sum(v for v in perq.values() if v is not None) / len(perq), 4)
    out["macro_f1_per_question"] = {k: (None if v is None else round(v, 4)) for k, v in perq.items()}
    # Value extraction: vn = gold values, vm = matched, vfp = values given where gold has nothing.
    vm = vn = vfp = vpred = 0
    for r in rows:
        for name, g in (r["gold_values"] or {}).items():
            ftype = next((e["type"] for e in Q[r["qid"]]["extract"] if e["name"] == name), "text"); p = (r["pred_values"] or {}).get(name)
            if g is not None: vn += 1; vm += int(value_match(ftype, g, p))
            elif p is not None: vfp += 1
    out.update({"value_accuracy": None if not vn else round(vm / vn, 4), "values_in_gold": vn, "values_given_where_gold_has_none": vfp})
    return out

# Share of answers whose cited unit overlaps the gold evidence units.
def evidence_overlap(rows):
    """RQ3 proxy for 'the quoted text supports the answer': the cited unit is one of the gold evidence units (rows where gold has an answer other than 'not addressed')."""
    rs = [r for r in rows if r["gold_ev"] and r["pred_ev"] is not None]
    return {"rows": len(rs), "cited_unit_in_gold_evidence": None if not rs else round(sum(bool(set(r["pred_ev"]) & set(r["gold_ev"])) for r in rs) / len(rs), 4)}

# Compare accuracy on answers the checks accepted vs. those flagged for human review.
# RESULT: accepted 440 rows at 80.0%, sent to review 58 rows at 94.8%: the checks did not catch wrong answers (m7_results_test_FINAL.json rq3)
def review_split(rows, flagged):
    """Accuracy among answers the checks accepted versus answers they sent to review (the 'no answer checks' ablation reads this)."""
    acc = [r for r in rows if not flagged.get((r["letter"], r["qid"]))]; rev = [r for r in rows if flagged.get((r["letter"], r["qid"]))]
    f = lambda rs: None if not rs else round(sum(r["gold"] == r["pred"] for r in rs) / len(rs), 4)
    return {"accepted_rows": len(acc), "accepted_accuracy": f(acc), "sent_to_review_rows": len(rev), "sent_to_review_accuracy": f(rev)}
