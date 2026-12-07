"""Collect the 2026-11-21 MODEL legal second-pass (4 group files) into one summary and compare with the M4 pre-check.
Not a human legal review. Usage (from Phase3_M4/code): python agent_legal_summary.py"""
import json
from pathlib import Path
# Inputs: the group files from the model second-pass review, and the M4 review sheet (one row per question).
ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "legal_check/agent_review_2026-11-21"
sheet = {r["qid"]: r for r in json.load(open(ROOT / "legal_check/human_review_sheet.json", encoding="utf-8"))["rows"]}
rows = [r for p in sorted(D.glob("g*.json")) for r in json.load(open(p, encoding="utf-8"))["rows"]]
# Sanity check: the group files together must cover each question exactly once.
assert sorted(r["qid"] for r in rows) == sorted(sheet), "every question exactly once"
# One summary row per question: old (M4) verdict and factor next to the new decision and factor,
# plus how many cited legal provisions were actually fetched.
out = []
for r in sorted(rows, key=lambda r: r["qid"]):
    s = sheet[r["qid"]]; prov = r["provisions"]
    out.append({"qid": r["qid"], "m4_precheck": s["agent_verdict"], "decision": r["decision"], "factor_m4": s["claim_factor"],
                "factor_new": r["corrected_factor"] if r["corrected_factor"] is not None else s["claim_factor"],
                "source_checked": r["source_checked"], "provisions_fetched": f'{sum(p["fetched"] for p in prov)}/{len(prov)}'})
# Totals: how many confirmed/changed/rejected, which factors changed, which answers had no source checked.
# RESULT: agent second pass: 5 confirmed, 26 changed, 0 rejected (legal_check/agent_review_2026-11-21/summary.json). M4 pre-check: 7 of 31 bases backed by a
# retrieved source, 24 need a person (Phase3_M4/reports/m4_summary.json). One person, K.V., reviewed 8 bases (PHASE3_DETAILED_REPORT.md section 3.4).
summ = {"about": "MODEL second-pass legal check (Claude agents, 2026-11-21). NOT a human legal review; human_review_complete stays false.",
        "decisions": {d: sum(o["decision"] == d for o in out) for d in ("confirmed", "changed", "rejected")},
        "factor_changed": [o["qid"] for o in out if o["factor_new"] != o["factor_m4"]],
        "source_checked_false": [o["qid"] for o in out if not o["source_checked"]], "rows": out}
# Save the summary file and print the totals plus one line per question.
json.dump(summ, open(D / "summary.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in summ.items() if k != "rows"}, indent=1))
for o in out: print(o["qid"], o["decision"], o["factor_m4"], "->", o["factor_new"], o["source_checked"], o["provisions_fetched"])
