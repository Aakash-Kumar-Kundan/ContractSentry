"""Human audit of provisional (agent-made) labels. A person labels a random sample of rows WITHOUT seeing the agents' answers; the agreement says how
often the agents were right on that sample. Usage (from Phase3_M6/code): python audit_sample.py [--n 60] [--seed 2026] [--set test]
Writes audit/audit_sheet.json (give this to the person) and audit/audit_key.json (the agents' labels: keep away from the person).
The sample is half rows where the agents chose a real answer and half where they chose 'not addressed', spread over the templates, because 'not addressed'
rows are easy and would otherwise make the labels look better than they are."""
import argparse, json, random, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

# Draw a balanced random sample of labelled rows for a human to re-label blind.
def main(argv=None):
    # Options: sample size, random seed, which letter set, and input/output paths.
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=60); ap.add_argument("--seed", type=int, default=2026); ap.add_argument("--set", default="test")
    ap.add_argument("--gold", default=str(C.HERE / "labels/gold_labels.json")); ap.add_argument("--out", default=str(C.HERE / "audit")); ap.add_argument("--root", default=str(C.ROOT)); a = ap.parse_args(argv)
    # Load project data, keep only gold rows from the chosen set, and seed the RNG so the sample is repeatable.
    ctx = C.load(Path(a.root)); gold = [g for g in json.load(open(a.gold)) if g["set"] == a.set]; rng = random.Random(a.seed)
    # Split rows into two pools, 'real answer' and 'not addressed', each grouped by template.
    pools = {"real": defaultdict(list), "none": defaultdict(list)}
    for g in gold: pools["none" if g["option"] == ctx["Q"][g["qid"]]["none_key"] else "real"][g["template"]].append(g)
    # Take half from each pool, cycling through templates in turn so no template dominates.
    pick = []
    for kind, share in (("real", a.n - a.n // 2), ("none", a.n // 2)):
        t = sorted(pools[kind]); lists = {k: rng.sample(v, len(v)) for k, v in pools[kind].items()}; got = 0
        while got < share and any(lists.values()):
            for k in t:
                if lists[k] and got < share: pick.append(lists[k].pop()); got += 1
    # Shuffle so the pools are mixed, then build the sheet (what the auditor sees) and the key (what they must not).
    rng.shuffle(pick); rows, key = [], {}
    for i, g in enumerate(pick, 1):
        q = ctx["Q"][g["qid"]]; rid = f"R{i:03d}"
        rows.append({"row_id": rid, "letter": g["letter"], "pdf_file": ctx["manifest"][g["letter"]]["file"], "qid": g["qid"], "title": q["title"], "instructions": q["instructions"],
                     "options": [{"key": o["key"], "text": o["text"]} for o in q["options"]], "label": {"option": None, "comment": ""}})
        key[rid] = {"letter": g["letter"], "qid": g["qid"], "template": g["template"], "agent_option": g["option"], "is_none": g["option"] == q["none_key"]}
    # Write the two files separately so the key can be kept away from the auditor.
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    json.dump({"about": "Label each row yourself from the original PDF, as in ANNOTATION_GUIDE.md. You are NOT shown any model or agent answer. Fill label.option only.", "auditor": None, "rows": rows}, open(out / "audit_sheet.json", "w"), indent=1, ensure_ascii=False)
    json.dump({"about": "Agents' labels for the audited rows. Keep away from the auditor.", "key": key}, open(out / "audit_key.json", "w"), indent=1)
    print(f"{len(rows)} rows: {sum(not k['is_none'] for k in key.values())} real answers, {sum(k['is_none'] for k in key.values())} 'not addressed'; templates {sorted({k['template'] for k in key.values()})}")

if __name__ == "__main__": main()
