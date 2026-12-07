# Template-based split for Phase 3 (decided 19 Nov 2026): templates, not letters, are assigned to development or test.
import json, itertools, random
from pathlib import Path
# Folder holding the manifest and clause screen (an absolute path from the original author's machine).
D = Path("/home/claude/p3/out/Phase3_M1_offer_letters")
# Load per-clause-type variability and the letter manifest.
cl = json.load(open(D/"clause_variability.json"))["clauses"]
man = json.load(open(D/"manifest.json"))["letters"]
# Keep only letters in the running example, grouped by template (letters of one employer share a template).
it = [m for m in man if m["in_running_example"]]
T = {}
for m in it: T.setdefault(m["template_id"], []).append(m["letter_id"])
temps = sorted(T)
# For each clause type found in some but not all templates, the set of templates that contain it.
need ={ck: set(e["it_templates"]["templates"]) for ck, e in cl.items() if 2 <= e["it_templates"]["templates_with"] < len(temps)}
SEED = 2026   # fixed so the random draw is reproducible
valid = []
# Try every way of choosing half the templates as the test set and keep the splits that meet both rules.
for test in itertools.combinations(temps, len(temps) // 2):
    test = set(test); dev = set(temps) - test
    if not all(s & test and s & dev for s in need.values()): continue   # every varying clause type is present in both sets
    n_test = sum(len(T[t]) for t in test)
    if not 12 <= n_test <= 19: continue                                    # letters roughly balanced
    valid.append(sorted(test))
# Draw one valid split at random (seeded), then look up each template's employer for the report.
# RESULT: 230 valid splits; the draw gave development 10 letters / 6 templates and test 17 letters / 6 templates (Phase3_M1_offer_letters/split.json, summary.json)
pick = random.Random(SEED).choice(valid)
test = set(pick); dev = set(temps) - test
emp = {m["template_id"]: m["employer"] for m in it}
# Build the split record: rule, seed, the two sets, clause coverage per set, and the letters left out.
split = {
 "decided": "2026-11-19",
 "rule": "split by template, never by letter: every letter of a template goes to the same set. Test holds half the templates (6 of 12). Among all such splits, only those where every clause type found in 2 to 11 templates (keyword screen) appears in both sets, and test holds 12 to 19 letters, were kept; one was drawn at random with the seed.",
 "seed": SEED, "valid_splits_considered": len(valid),
 "unit_of_analysis": "template (12 in the running example); intervals resample templates, not letters",
 "sets": {s: {"templates": [{"template_id": t, "employer": emp[t], "letters": T[t]} for t in sorted(ts)],
              "n_templates": len(ts), "n_letters": sum(len(T[t]) for t in ts)} for s, ts in (("development", dev), ("test", test))},
 "clause_coverage": {ck: {"development": sorted(s & dev), "test": sorted(s & test)} for ck, s in need.items()},
 "excluded_letters": [m["letter_id"] for m in man if not m["in_running_example"]],
}
# Save the split and print a one-line summary (how many candidate splits, size of each set).
json.dump(split, open(D/"split.json", "w"), indent=1)
print(len(valid), "valid;", {s: (v["n_templates"], v["n_letters"], [t["employer"] for t in v["templates"]]) for s, v in split["sets"].items()})
