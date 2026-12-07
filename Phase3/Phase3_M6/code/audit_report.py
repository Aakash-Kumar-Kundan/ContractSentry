"""Agreement between the human audit and the provisional labels, with a 95% Wilson interval. Usage: python audit_report.py [--dir ../audit]
This is the only figure that says how far the agent labels can be trusted. It is a sample, and the intervals are wide for a small n."""
import argparse, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
from label_agreement import cohen_kappa

# 95% Wilson score interval for k successes in n trials; behaves better than a plain +/- on small samples.
# RESULT: agent audit (a Claude subagent, not a person): 58 of 60 agree, Wilson 95% [0.886, 0.991], kappa 0.946 (Phase3_M6/reports/agent_audit/audit_report.json)
def wilson(k, n, z=1.96):
    if n == 0: return None  # no rows, no interval
    # Standard Wilson formula: centre c, half-width h, shared denominator d.
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]

# Compare the auditor's answers with the agents' hidden answers and write the audit report.
def main(argv=None):
    # Options: folder with the audit files, and folder for the report.
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", default=str(C.HERE / "audit")); ap.add_argument("--out", default=str(C.HERE / "reports")); a = ap.parse_args(argv)
    # The sheet holds the auditor's answers; the key holds the agents' answers, joined by row_id.
    sheet = json.load(open(Path(a.dir) / "audit_sheet.json"))["rows"]; key = json.load(open(Path(a.dir) / "audit_key.json"))["key"]
    # Only rows the auditor has actually filled in can be scored.
    done = [r for r in sheet if r["label"]["option"] is not None]
    if len(done) < len(sheet): print(f"{len(sheet) - len(done)} rows are not filled in yet")
    agree = [r for r in done if r["label"]["option"] == key[r["row_id"]]["agent_option"]]
    # Helper: agreement count, rate and Wilson interval for any subset of rows.
    def part(rows): n = len(rows); k = sum(r["label"]["option"] == key[r["row_id"]]["agent_option"] for r in rows); return {"rows": n, "agree": k, "rate": None if not n else round(k / n, 3), "wilson_95": wilson(k, n)}
    # Report: overall agreement, split by real answers vs 'not addressed', plus kappa and every disagreement.
    rep = {"audited_rows": len(done), "overall": part(done), "where_agents_chose_a_real_answer": part([r for r in done if not key[r["row_id"]]["is_none"]]),
           "where_agents_chose_not_addressed": part([r for r in done if key[r["row_id"]]["is_none"]]),
           "kappa": (lambda k: None if k is None else round(k, 3))(cohen_kappa([key[r["row_id"]]["agent_option"] for r in done], [r["label"]["option"] for r in done])),
           "disagreements": [{"row_id": r["row_id"], "letter": key[r["row_id"]]["letter"], "qid": key[r["row_id"]]["qid"], "agent": key[r["row_id"]]["agent_option"], "auditor": r["label"]["option"], "comment": r["label"]["comment"]} for r in done if r not in agree],
           "reading": "Rate of the agents' labels matching one person's labels on a random sample, not a proof of accuracy: one auditor, small n, and the sample is spread over only 6 test templates."}
    # Save the report and print the headline numbers.
    Path(a.out).mkdir(exist_ok=True); json.dump(rep, open(Path(a.out) / "audit_report.json", "w"), indent=1); print(json.dumps({k: rep[k] for k in ("audited_rows", "overall", "kappa")}, indent=1)); return rep

if __name__ == "__main__": main()
