"""Agreement between the two test annotators, the correction and anchoring figures, and the adjudication queue.
Usage (from Phase3_M6/code): python label_agreement.py [--a A1 --b A2 --sheets ../sheets]
Outputs: reports/label_agreement.json and labels/adjudication_queue.json (disagreements, for a third person or a discussion to settle)."""
import argparse, glob, json, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

# RESULT: AGENT-A vs AGENT-B (two Claude agents, not people) on 217 test rows: 94.5% agreement, pooled kappa 0.898, 14 disagreements (Phase3_M6/reports/label_agreement.json)
def cohen_kappa(a, b):
    """Nominal Cohen's kappa. None when undefined (both raters used a single identical category throughout)."""
    n = len(a)
    if n == 0: return None
    # po = observed agreement; pe = agreement expected by chance from each rater's answer frequencies.
    po = sum(x == y for x, y in zip(a, b)) / n; ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    # pe == 1 would divide by zero: no variation at all, so kappa is undefined.
    return None if pe == 1 else (po - pe) / (1 - pe)

# Read every letter sheet of one annotator into a dict keyed by (letter, question id).
def load_sheets(sheets, who):
    out = {}
    for f in sorted(glob.glob(str(Path(sheets) / who / "*.json"))):
        s = json.load(open(f))
        # Attach the sheet-level facts (set, template, blind...) to each row so later code needs only the row.
        for r in s["rows"]: out[(s["letter"], r["qid"])] = {**r, "_sheet": {k: s[k] for k in ("letter", "set", "template", "blind", "read_mode")}}
    return out

def same_value(x, y, tol=0.5):
    """Numbers agree within tol; text values (e.g. governing_law, forum) agree when equal ignoring case and spacing."""
    # Try numeric comparison first; if conversion fails, fall back to normalised text comparison.
    try: return abs(float(x) - float(y)) <= tol
    except (TypeError, ValueError): return " ".join(str(x).lower().split()) == " ".join(str(y).lower().split())

# Count how many extracted values (notice days, amounts...) the two labels agree on, out of those either filled in.
def values_agree(la, lb, tol=0.5):
    names = set(la["values"]) & set(lb["values"]); ok = tot = 0
    for n in names:
        x, y = la["values"][n], lb["values"][n]
        if x is None and y is None: continue
        tot += 1; ok += int(x is not None and y is not None and same_value(x, y, tol))
    return ok, tot

# Overlap of two evidence-unit lists: shared / combined; two empty lists count as perfect overlap.
def jaccard(a, b):
    a, b = set(a), set(b)
    return 1.0 if not a and not b else len(a & b) / len(a | b)

# Compare annotators A and B on test letters, queue their disagreements, and write the agreement report.
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--a", default="A1"); ap.add_argument("--b", default="A2"); ap.add_argument("--sheets", default=str(C.HERE / "sheets")); ap.add_argument("--root", default=str(C.ROOT)); ap.add_argument("--out", default=str(C.HERE))
    args = ap.parse_args(argv); OUT = Path(args.out); ctx = C.load(Path(args.root))
    A, B = load_sheets(args.sheets, args.a), load_sheets(args.sheets, args.b)
    # Only rows both annotators filled in, on test letters, are compared.
    keys = sorted(k for k in set(A) & set(B) if A[k]["label"]["option"] is not None and B[k]["label"]["option"] is not None and A[k]["_sheet"]["set"] == "test")
    # perq: each question's answers from A and B; queue: rows to adjudicate; vok/vtot: value agreement; jac: overlaps.
    perq, queue = defaultdict(lambda: {"a": [], "b": []}), []
    vok = vtot = 0; jac = []
    # Row by row: record answers, value agreement and evidence overlap.
    for k in keys:
        la, lb = A[k]["label"], B[k]["label"]; perq[k[1]]["a"].append(la["option"]); perq[k[1]]["b"].append(lb["option"])
        o, t = values_agree(la, lb); vok += o; vtot += t; jac.append(jaccard(la["evidence_units"], lb["evidence_units"]))
        # A different option, or any differing value, goes to the adjudication queue with an empty 'final' slot.
        if la["option"] != lb["option"] or o != t:
            queue.append({"letter": k[0], "qid": k[1], "template": A[k]["_sheet"]["template"], "read_mode": A[k]["_sheet"]["read_mode"], args.a: la, args.b: lb,
                          "model_prefill_option": (A[k]["prefill"] or {}).get("option"), "reason_in_queue": "option differs" if la["option"] != lb["option"] else "values differ",
                          "final": {"option": None, "values": {}, "evidence_units": [], "note": ""}})
    # Per-question percent agreement and kappa.
    rows = []
    for q, d in sorted(perq.items()):
        n = len(d["a"]); agree = sum(x == y for x, y in zip(d["a"], d["b"])); kap = cohen_kappa(d["a"], d["b"])
        rows.append({"qid": q, "n": n, "percent_agreement": round(100 * agree / n, 1), "kappa": None if kap is None else round(kap, 3),
                     "kappa_note": "undefined: both annotators gave one identical answer throughout (no variation)" if kap is None else None,
                     "distinct_answers": sorted(set(d["a"]) | set(d["b"]))})
    # Pool all questions together for one overall agreement and kappa.
    allA = [x for d in perq.values() for x in d["a"]]; allB = [x for d in perq.values() for x in d["b"]]
    # correction and anchoring
    stats = {}
    for who, S in ((args.a, A), (args.b, B)):
        # nb: rows where the annotator saw the model's pre-fill; corrected = how often they changed it.
        nb = [(k, r) for k, r in S.items() if r["label"]["option"] is not None and not r["_sheet"]["blind"] and r["prefill"]]
        corrected = sum(r["label"]["option"] != r["prefill"]["option"] for k, r in nb)
        # Blind letters: load the model's hidden answers and measure agreement where no pre-fill was shown.
        blind_keys = {}
        for f in glob.glob(str(Path(args.sheets) / "_blind_key" / "*.json")):
            j = json.load(open(f)); blind_keys.update({(j["letter"], q): v for q, v in j["answers"].items() if v})
        bl = [(k, r) for k, r in S.items() if r["label"]["option"] is not None and r["_sheet"]["blind"] and k in blind_keys]
        bl_agree = sum(r["label"]["option"] == blind_keys[k]["option"] for k, r in bl)
        stats[who] = {"non_blind_rows": len(nb), "changed_from_prefill": corrected, "correction_rate": None if not nb else round(corrected / len(nb), 4),
                      "agree_with_model_non_blind": None if not nb else round(1 - corrected / len(nb), 4),
                      "blind_rows": len(bl), "agree_with_model_blind": None if not bl else round(bl_agree / len(bl), 4)}
        # Anchoring gap: how much more the annotator agrees with the model when they could see its answer.
        if stats[who]["agree_with_model_non_blind"] is not None and stats[who]["agree_with_model_blind"] is not None:
            stats[who]["anchoring_gap_points"] = round(100 * (stats[who]["agree_with_model_non_blind"] - stats[who]["agree_with_model_blind"]), 1)
    # Assemble the final report dictionary.
    rep = {"annotators": [args.a, args.b], "test_rows_compared": len(keys), "pooled_percent_agreement": None if not keys else round(100 * sum(x == y for x, y in zip(allA, allB)) / len(keys), 1),
           "pooled_kappa": None if not keys else (None if cohen_kappa(allA, allB) is None else round(cohen_kappa(allA, allB), 3)),
           "value_agreement": {"agree": vok, "compared": vtot}, "evidence_unit_overlap_mean_jaccard": None if not jac else round(sum(jac) / len(jac), 3),
           "per_question": rows, "disagreements": len(queue), "correction_and_anchoring": stats,
           "reading_the_anchoring_gap": "agreement with the model on rows where the annotator saw its answer, minus agreement on the blind letters where they did not; different letters, so read it as a rough guide, not a test",
           "note": "Kappa is computed per question over the test letters; letters of one template share clauses, so the effective sample is smaller than the row count."}
    # Save the report and the adjudication queue, and print the headline figures.
    (OUT / "reports").mkdir(parents=True, exist_ok=True); (OUT / "labels").mkdir(parents=True, exist_ok=True)
    json.dump(rep, open(OUT / "reports/label_agreement.json", "w"), indent=1); json.dump(queue, open(OUT / "labels/adjudication_queue.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: rep[k] for k in ("test_rows_compared", "pooled_percent_agreement", "pooled_kappa", "disagreements")}, indent=1)); return rep

if __name__ == "__main__": main()
