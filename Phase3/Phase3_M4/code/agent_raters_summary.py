"""Agreement, consensus, tier and weight for the 2026-11-21 blind MODEL raters, compared with the milestone 4 consensus.
Not a human rating. Usage (from Phase3_M4/code): python agent_raters_summary.py"""
import json
from pathlib import Path
import hierarchy as H
# Folder with one JSON file of ratings per model rater.
ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "ratings/agent_raters_2026-11-21"
# raters[name][qid] = {"S": severity, "E": binds after exit}; a previous summary.json is skipped.
raters = {p.stem: {r["qid"]: {"S": r["severity_S"], "E": r["binds_after_exit_E"]} for r in json.load(open(p, encoding="utf-8"))["rows"]}
          for p in sorted(D.glob("*.json")) if p.stem != "summary"}
# The earlier M4 consensus, to compare against.
old = json.load(open(ROOT / "ratings/hierarchy_ratings.json", encoding="utf-8"))["consensus"]
# For each question: consensus S and E across raters, derived tier and weight, and whether raters disagreed.
# Record any question where the new consensus differs from the M4 one.
cons, diffs = {}, []
for q in sorted(old):
    S = H.consensus([raters[r][q]["S"] for r in raters]); E = H.consensus([raters[r][q]["E"] for r in raters])
    cons[q] = {"S": S, "E": E, "tier": H.tier(S, E), "weight": H.weight(S, E), "raters_disagree": len({(raters[r][q]["S"], raters[r][q]["E"]) for r in raters}) > 1}
    o = old[q]
    if (S, E) != (o["S"], o["E"]):
        diffs.append({"qid": q, "m4": {"S": o["S"], "E": o["E"], "weight": o["weight"], "tier": o["tier"]}, "agents_2026_11_21": {"S": S, "E": E, "weight": cons[q]["weight"], "tier": cons[q]["tier"]}})
# Kappa: quadratic-weighted for the ordered severity scale, plain Cohen for the yes/no binds-after-exit.
out = {"about": "Three blind MODEL raters (Claude Sonnet, Opus, Haiku; one model family). Not human ratings; agreement is not evidence of reliability. Consensus and weights computed with hierarchy.py.",
       "agreement": {"severity_quadratic_weighted_kappa": H.rater_agreement(raters, "S", [1, 2, 3], "quadratic"),
                     "binds_after_exit_cohen_kappa": H.rater_agreement(raters, "E", [0, 1], "none")},
       "consensus": cons, "questions_with_a_disagreement": sum(c["raters_disagree"] for c in cons.values()),
       "differences_from_m4_consensus": diffs}
# Save the summary and print the agreement figures and the list of differences.
json.dump(out, open(D / "summary.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({k: out[k] for k in ("agreement", "questions_with_a_disagreement")}, indent=1)); print(len(diffs), "differ from M4:"); [print(d) for d in diffs]
