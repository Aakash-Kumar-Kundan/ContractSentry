"""Copy a reference letter's labels to its siblings (same template), with a check on every row. Usage (from Phase3_M6/code):
  python propagate_labels.py --annotator AGENT-A            # reads labels/agent_plan.json and sheets/<annotator>/<reference>.json
A row is propagated only if the evidence is still there word for word. It is sent back for manual labelling (label left empty, status 'needs_manual') when:
  - a cited unit has no word-for-word or near (90%) match in the sibling, or only a near match and the row carries values (the numbers may differ);
  - the reference answer was 'not addressed' but the sibling has a unit with no counterpart in the reference that matches the question's keywords.
Rows that pass get status 'propagated'. Propagation assumes siblings share their template's wording; every flagged row is the exception to that assumption."""
import argparse, json, re, sys
from pathlib import Path
from rapidfuzz import fuzz
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

# Two text normalisers: 'loose' keeps only letters and digits (for fuzzy match); 'exact_key' only tidies whitespace/case.
def loose(s): return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
def exact_key(s): return re.sub(r"\s+", " ", s).strip().lower()

def align(ref_units, sib_units, thr=90):
    """Returns ({ref id: (sibling id, 'exact'|'near')}, set of sibling ids that matched some reference unit)."""
    # Pass 1: pair units whose text is identical (after tidying); 'used' stops one sibling unit matching twice.
    pool = {}
    for u in sib_units: pool.setdefault(exact_key(u["text"]), []).append(u["id"])
    mapping, used = {}, set()
    for u in ref_units:
        ids = [i for i in pool.get(exact_key(u["text"]), []) if i not in used]
        if ids: mapping[u["id"]] = (ids[0], "exact"); used.add(ids[0])
    # Pass 2: for leftover reference units, take the most similar unused sibling unit if similarity reaches thr.
    texts = {u["id"]: loose(u["text"]) for u in sib_units}
    for u in ref_units:
        if u["id"] in mapping: continue
        lr = loose(u["text"]); best, bid = 0, None
        for i, t in texts.items():
            if i in used: continue
            sc = fuzz.ratio(lr, t)
            if sc > best: best, bid = sc, i
        if bid and best >= thr: mapping[u["id"]] = (bid, "near"); used.add(bid)
    return mapping, used

# Does this text match any of the question's keyword or rule patterns?
def hits(q, text):
    return any(C.pattern_hit(p, text) for p in C.question_patterns(q))

# Build the sibling's sheet from the reference's labels; rows that fail the checks are emptied and flagged.
# RESULT: 331 rows propagated, 103 sent back; 90 of the 103 from the 4 scanned Wipro letters (Phase3_M6/reports/propagation_report.json; PHASE3_DETAILED_REPORT.md 3.6)
def propagate_sheet(ref_sheet, ref_units, sib_units, ctx, who, sib_letter):
    # Align units; 'unmatched' are sibling units with no counterpart in the reference (possible new clauses).
    mapping, used = align(ref_units, sib_units); unmatched = [u for u in sib_units if u["id"] not in used]
    m = ctx["manifest"][sib_letter]; rows, flagged = [], []
    for r in ref_sheet["rows"]:
        # Deep-copy the row (via JSON) so the reference sheet is not altered; clear any pre-fill.
        q = ctx["Q"][r["qid"]]; lab = r["label"]; new = json.loads(json.dumps(r)); new["prefill"] = None; reasons = []
        if lab["option"] is None: raise SystemExit(f"reference row {ref_sheet['letter']} {r['qid']} is not labelled")
        # Case 1: the reference cited evidence. Every cited unit must exist in the sibling, else flag the row.
        if lab["evidence_units"]:
            ev = []
            for e in lab["evidence_units"]:
                mp = mapping.get(e)
                if not mp: reasons.append(f"evidence {e} not found in sibling")
                else:
                    ev.append(mp[0])
                    if mp[1] == "near" and q["extract"]: reasons.append(f"evidence {e} only nearly matches: values may differ")
            if not reasons: new["label"] = {"option": lab["option"], "values": lab["values"], "evidence_units": ev, "comment": f"propagated from {ref_sheet['letter']}", "status": "propagated"}
        # Case 2: no evidence ('not addressed'). Flag it if the sibling has a new unit that matches the question.
        else:
            new_hits = [u["id"] for u in unmatched if hits(q, u["text"])]
            if new_hits: reasons.append("sibling has units absent from the reference that match the question: " + ",".join(new_hits[:5]))
            else: new["label"] = {"option": lab["option"], "values": lab["values"], "evidence_units": [], "comment": f"propagated from {ref_sheet['letter']}", "status": "propagated"}
        # Any flag: blank the label and mark it 'needs_manual' so someone labels it by hand.
        if reasons:
            new["label"] = {"option": None, "values": {k: None for k in lab["values"]}, "evidence_units": [], "comment": "", "status": "needs_manual"}; new["propagation_flags"] = reasons
            flagged.append({"qid": r["qid"], "reasons": reasons})
        rows.append(new)
    # Wrap the rows in a sheet carrying the sibling's own metadata and where it was propagated from.
    sheet = {"letter": sib_letter, "set": ctx["set_of"][sib_letter], "template": ctx["template"][sib_letter], "employer": m["employer"], "read_mode": C.read_mode(m), "pdf_file": m["file"], "annotator": who,
             "blind": False, "minutes_spent": None, "rows": rows, "propagated_from": ref_sheet["letter"], "unmatched_units_in_sibling": len(unmatched), "units_in_sibling": len(sib_units)}
    return sheet, flagged

# Propagate every planned sibling from its reference sheet and write a summary report.
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--annotator", default="AGENT-A"); ap.add_argument("--sheets", default=str(C.HERE / "sheets")); ap.add_argument("--plan", default=str(C.HERE / "labels/agent_plan.json"))
    ap.add_argument("--root", default=str(C.ROOT)); ap.add_argument("--out-report", default=str(C.HERE / "reports/propagation_report.json")); a = ap.parse_args(argv)
    ctx = C.load(Path(a.root)); plan = json.load(open(a.plan)); report = {}
    # Skip siblings whose reference has not been labelled yet.
    for s in plan["siblings"]:
        ref_path = Path(a.sheets) / a.annotator / f"{s['reference']}.json"
        if not ref_path.exists(): print(f"skip {s['letter']}: reference sheet {ref_path.name} missing"); continue
        ref = json.load(open(ref_path)); sheet, flagged = propagate_sheet(ref, C.load_units(ctx["root"], s["reference"]), C.load_units(ctx["root"], s["letter"]), ctx, a.annotator, s["letter"])
        # Save the sibling sheet and record how many rows passed vs need manual work.
        json.dump(sheet, open(Path(a.sheets) / a.annotator / f"{s['letter']}.json", "w"), indent=1, ensure_ascii=False)
        report[s["letter"]] = {"reference": s["reference"], "rows": len(sheet["rows"]), "propagated": len(sheet["rows"]) - len(flagged), "needs_manual": len(flagged), "flagged": flagged, "unmatched_units": sheet["unmatched_units_in_sibling"], "units": sheet["units_in_sibling"]}
    Path(a.out_report).parent.mkdir(parents=True, exist_ok=True); json.dump(report, open(a.out_report, "w"), indent=1)
    print({l: (r["propagated"], r["needs_manual"]) for l, r in report.items()}); return report

if __name__ == "__main__": main()
