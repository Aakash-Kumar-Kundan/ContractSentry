"""Turn the labelling sheets and the adjudicated disagreements into gold labels, and compute each question's variability.
Usage (from Phase3_M6/code): python finalize_labels.py [--dev A1] [--a A1 --b A2] [--allow-incomplete]
Development letters: the single annotator's labels. Test letters: agreed labels, plus the 'final' of each adjudicated disagreement (all must be filled).
Writes labels/gold_labels.json and labels/variability.json. Variability V = share of TEMPLATES whose answer differs from the most common template answer;
a question is 'evaluable' on the test set only if the test templates give at least two distinct answers."""
import argparse, json, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
from label_agreement import load_sheets

# For one question, give each template its most common (majority) answer across that template's letters.
def template_answers(gold, qid, set_name):
    by = defaultdict(list)
    for g in gold:
        if g["qid"] == qid and g["set"] == set_name: by[g["template"]].append(g["option"])
    return {t: Counter(v).most_common(1)[0][0] for t, v in by.items()}

# Build gold_labels.json and variability.json from the annotators' sheets and the adjudication queue.
def main(argv=None):
    # Options: which annotator labelled which part, where the sheets/queue live, and the provisional/single switches.
    ap = argparse.ArgumentParser(); ap.add_argument("--dev", default="A1"); ap.add_argument("--a", default="A1"); ap.add_argument("--b", default="A2"); ap.add_argument("--sheets", default=str(C.HERE / "sheets"))
    ap.add_argument("--queue"); ap.add_argument("--allow-incomplete", action="store_true"); ap.add_argument("--single", action="store_true", help="test labels come from --a alone (no second annotator): only with --provisional"); ap.add_argument("--provisional", action="store_true", help="labels were made by model agents: mark every row and write labels/PROVISIONAL.json"); ap.add_argument("--root", default=str(C.ROOT)); ap.add_argument("--out", default=str(C.HERE))
    args = ap.parse_args(argv)
    # Guard: one annotator alone is never real gold, so --single must be marked provisional.
    if args.single and not args.provisional: sys.exit("--single is only allowed with --provisional: a single annotator is not gold")
    # Set up output folder and project data; gold collects final rows, problems collects gaps, excluded unreadable rows.
    OUT = Path(args.out); args.queue = args.queue or str(OUT / "labels/adjudication_queue.json"); ctx = C.load(Path(args.root)); gold, problems, excluded = [], [], []     # excluded: rows marked 'unreadable' (garbled text; no label is possible)
    # Load each annotator's rows (keyed by letter and question) and index the adjudicated disagreements.
    D = load_sheets(args.sheets, args.dev); A = load_sheets(args.sheets, args.a); B = load_sheets(args.sheets, args.b)
    queue = {(r["letter"], r["qid"]): r for r in (json.load(open(args.queue)) if Path(args.queue).exists() else [])}
    # Development letters: take the single development annotator's label; skip unreadable, flag unlabelled.
    for tmpl, letter in ctx["sets"]["development"]:
        for q in ctx["qids"]:
            r = D.get((letter, q))
            if r and r["label"].get("status") == "unreadable": excluded.append({"letter": letter, "qid": q, "set": "development", "comment": r["label"].get("comment")}); continue
            if not r or r["label"]["option"] is None: problems.append(f"development {letter} {q}: not labelled"); continue
            l = r["label"]; gold.append({"letter": letter, "qid": q, "set": "development", "template": tmpl, "option": l["option"], "values": l["values"], "evidence_units": l["evidence_units"], "status": l.get("status"), "source": "development_single_annotator"})
    # Test letters: need two annotators (A and B); agreed answers pass, disagreements use the adjudicated final.
    for tmpl, letter in ctx["sets"]["test"]:
        for q in ctx["qids"]:
            ra, rb = A.get((letter, q)), B.get((letter, q))
            # Single-annotator (provisional) mode: A's label is used directly, then move to the next question.
            if args.single:
                if ra and ra["label"].get("status") == "unreadable": excluded.append({"letter": letter, "qid": q, "set": "test", "comment": ra["label"].get("comment")}); continue
                if not ra or ra["label"]["option"] is None: problems.append(f"test {letter} {q}: not labelled"); continue
                l = ra["label"]; gold.append({"letter": letter, "qid": q, "set": "test", "template": tmpl, "option": l["option"], "values": l["values"], "evidence_units": l["evidence_units"], "status": l.get("status"), "source": "test_single_annotator"}); continue
            # Two-annotator mode: both labels must exist.
            if not ra or not rb or ra["label"]["option"] is None or rb["label"]["option"] is None: problems.append(f"test {letter} {q}: missing a label"); continue
            # A queued row was a disagreement: use its adjudicated final; otherwise the two agreed, so take A's.
            if (letter, q) in queue:
                f = queue[(letter, q)]["final"]
                if f["option"] is None: problems.append(f"test {letter} {q}: disagreement not adjudicated"); continue
                gold.append({"letter": letter, "qid": q, "set": "test", "template": tmpl, "option": f["option"], "values": f["values"], "evidence_units": f["evidence_units"], "source": "test_adjudicated"})
            else:
                l = ra["label"]; gold.append({"letter": letter, "qid": q, "set": "test", "template": tmpl, "option": l["option"], "values": l["values"], "evidence_units": l["evidence_units"], "source": "test_agreed"})
    # Stop with a short error list unless the user explicitly allows an incomplete run.
    if problems and not args.allow_incomplete:
        print(f"{len(problems)} problems; first 10:"); [print("  ", p) for p in problems[:10]]; sys.exit(1)
    # Variability per question: V = share of templates not giving the most common answer (0 means always the same).
    var = {}
    for q in ctx["qids"]:
        row = {}
        for s in ("development", "test"):
            ans = template_answers(gold, q, s); c = Counter(ans.values())
            row[s] = {"templates": len(ans), "distinct_template_answers": len(c), "V": None if not ans else round(1 - c.most_common(1)[0][1] / len(ans), 3), "answers": dict(c)}
        # A question can only be scored on test if its answer actually varies between templates.
        letters = Counter(g["option"] for g in gold if g["qid"] == q and g["set"] == "test")
        row["evaluable_on_test"] = row["test"]["distinct_template_answers"] >= 2
        row["test_letter_level_answers"] = dict(letters)
        var[q] = row
    # Provisional runs: mark every label as agent-made so nobody mistakes it for human gold.
    (OUT / "labels").mkdir(parents=True, exist_ok=True)
    if args.provisional:
        for g in gold: g["source"] = "agent_provisional:" + g["source"]
        json.dump({"provisional": True, "reason": "Every label was made by model agents (no human annotator). Scoring against these labels measures agreement with the agents, not accuracy, until a human audit says how often they are right.", "human_audit": "see reports/audit_report.json if one exists"}, open(OUT / "labels/PROVISIONAL.json", "w"), indent=1)
    # RESULT: 833 provisional agent labels (310 development, 523 test); 4 OL10 rows excluded as unreadable; all 31 questions evaluable on test
    # (Phase3_M6/labels/gold_labels.json, excluded_unreadable.json, variability.json)
    # Write gold labels, the unreadable-rows list and the variability table, then print a summary.
    (OUT / "labels").mkdir(parents=True, exist_ok=True); json.dump(gold, open(OUT / "labels/gold_labels.json", "w"), indent=1, ensure_ascii=False)
    json.dump({"about": "Rows whose text is unreadable (status 'unreadable'): no label, never scored.", "rows": excluded}, open(OUT / "labels/excluded_unreadable.json", "w"), indent=1, ensure_ascii=False)
    json.dump({"definition": "V = 1 - share of templates giving the most common template answer; evaluable_on_test needs at least 2 distinct answers across the test templates", "per_question": var,
               "not_evaluable_on_test": sorted(q for q, r in var.items() if not r["evaluable_on_test"])}, open(OUT / "labels/variability.json", "w"), indent=1)
    print(f"gold labels: {len(gold)} rows; not evaluable on test: {sorted(q for q, r in var.items() if not r['evaluable_on_test'])}; problems skipped: {len(problems)}; unreadable rows excluded: {len(excluded)}")
    return gold, var

if __name__ == "__main__": main()
