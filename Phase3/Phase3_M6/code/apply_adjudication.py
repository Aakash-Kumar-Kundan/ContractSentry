"""Agent mode: write each settled disagreement ('final' in labels/adjudication_queue.json) into the reference sheet of --annotator,
then re-propagate that one row to the reference's siblings where the sibling row was itself propagated (rows labelled by hand are left alone).
Needed because AGENT-B labels only the 7 test reference letters, so the finalizer runs with --single on AGENT-A's sheets.
Usage (from Phase3_M6/code): python apply_adjudication.py --annotator AGENT-A"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, propagate_labels as PR

# Copy each adjudicated answer into the reference letter's sheet, then push it to its propagated siblings.
# RESULT: 14 disagreements settled by a third Claude agent; 8 marked ambiguous (Phase3_M6/labels/adjudication_queue.json; PHASE3_DETAILED_REPORT.md 3.6)
def main(argv=None):
    # Command-line options: which annotator's sheets to update, and where the queue/plan/root live.
    ap = argparse.ArgumentParser(); ap.add_argument("--annotator", default="AGENT-A"); ap.add_argument("--sheets", default=str(C.HERE / "sheets"))
    ap.add_argument("--queue", default=str(C.HERE / "labels/adjudication_queue.json")); ap.add_argument("--plan", default=str(C.HERE / "labels/agent_plan.json")); ap.add_argument("--root", default=str(C.ROOT))
    a = ap.parse_args(argv); ctx = C.load(Path(a.root)); D = Path(a.sheets) / a.annotator
    # Load the adjudication queue and the plan that says which letters are siblings of which reference letter.
    queue = json.load(open(a.queue, encoding="utf-8")); plan = json.load(open(a.plan, encoding="utf-8")); log = []
    # Refuse to run while any disagreement lacks a final answer (an UNREADABLE note counts as settled).
    if any(r["final"]["option"] is None and not (r["final"].get("note") or "").startswith("UNREADABLE") for r in queue): sys.exit("some disagreements are not settled")
    for r in queue:
        # Find this question's row in the reference letter's sheet.
        f = r["final"]; ref_path = D / f"{r['letter']}.json"; ref = json.load(open(ref_path, encoding="utf-8"))
        row = next(x for x in ref["rows"] if x["qid"] == r["qid"])
        # Overwrite the label with the adjudicated answer; a None option means the text was unreadable.
        row["label"] = {"option": f["option"], "values": f["values"], "evidence_units": f["evidence_units"], "comment": "adjudicated: " + (f.get("note") or ""),
                        "status": "unreadable" if f["option"] is None else "adjudicated"}
        # Save the sheet and note the change in the log.
        json.dump(ref, open(ref_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False); log.append({"letter": r["letter"], "qid": r["qid"], "final": f["option"]})
        # Visit every sibling letter that copies its labels from this reference letter.
        for s in (s for s in plan["siblings"] if s["reference"] == r["letter"]):
            sib_path = D / f"{s['letter']}.json"; sib = json.load(open(sib_path, encoding="utf-8")); i = next(k for k, x in enumerate(sib["rows"]) if x["qid"] == r["qid"])
            # Never overwrite a row a person labelled by hand; only auto-propagated rows get updated.
            if sib["rows"][i]["label"]["status"] != "propagated": log.append({"letter": s["letter"], "qid": r["qid"], "action": "kept (labelled by hand)"}); continue
            # Unreadable: copy the label as-is with no evidence. Otherwise re-map the evidence units onto the sibling's text.
            if f["option"] is None: new = dict(sib["rows"][i], label={**row["label"], "evidence_units": []})
            else:
                one, _ = PR.propagate_sheet(dict(ref, rows=[row]), C.load_units(ctx["root"], r["letter"]), C.load_units(ctx["root"], s["letter"]), ctx, a.annotator, s["letter"]); new = one["rows"][0]
            # Write the updated sibling row back to disk and log what happened.
            sib["rows"][i] = new; json.dump(sib, open(sib_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
            log.append({"letter": s["letter"], "qid": r["qid"], "action": new["label"]["status"], "final": new["label"]["option"]})
    # Print the log so the operator can see every row touched.
    for x in log: print(x)
    return log

if __name__ == "__main__": main()
