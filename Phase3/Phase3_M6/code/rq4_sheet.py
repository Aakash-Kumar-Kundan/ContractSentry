"""Writes rq4/expert_ranking_sheet.json: the expert ranks the 6 TEST templates by overall risk, separately for each party (1 = most risky for that party).
The expert reads one representative letter per template in the original PDF (PRIVATE package) and must NOT see the model's answers, the bank's hierarchy or any score."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
# Pick one representative letter per test template, preferring a clean digital letter over scanned OCR.
ctx = C.load(); reps = []
for t in ctx["split"]["sets"]["test"]["templates"]:
    ls = sorted(t["letters"]); dig = [l for l in ls if C.read_mode(ctx["manifest"][l]) == "digital"]; rep = (dig or ls)[0]
    reps.append({"template_id": t["template_id"], "employer": t["employer"], "representative_letter": rep, "pdf_file": ctx["manifest"][rep]["file"], "letters_in_template": ls})
# Blank ranking sheet: one rank slot per template for each party (employee, employer).
sheet = {"about": "Rank the six templates from 1 (most risky for that party) to 6 (least risky), using the whole letter. Do this once for the employee and once for the employer. Ties are not allowed. Give a one-line reason for each rank. Do not look at any model output or score.",
         "expert": None, "templates": reps, "rankings": {p: [{"template_id": r["template_id"], "rank": None, "reason": ""} for r in reps] for p in ("employee", "employer")},
         "note": "The Wipro template has nine letters; the digital representative is used so the expert is not reading garbled OCR text."}
# Write the sheet to disk and print which letters were chosen.
Path(C.HERE / "rq4").mkdir(exist_ok=True); json.dump(sheet, open(C.HERE / "rq4/expert_ranking_sheet.json", "w"), indent=1)
print([(r["template_id"], r["employer"], r["representative_letter"]) for r in reps])
