"""Which letters must be labelled from scratch and which can be propagated from a reference letter of the same template.
A letter is a SIBLING of a reference when at least 40% of its units are word-for-word identical to the reference's (the scanned Wipro letters reach about
46% because OCR garbles the rest); otherwise it becomes a new reference. References are labelled by hand (or by an agent); siblings by propagate_labels.py,
which checks every row and sends doubtful rows back for manual labelling. Writes labels/agent_plan.json."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

# Lower-case and collapse whitespace so unit texts compare fairly.
def norm(t): return re.sub(r"\s+", " ", t.lower()).strip()

# Decide, per template, which letters are hand-labelled references and which are siblings of one.
# RESULT: 13 reference letters (403 rows, labelled by a Claude agent, AGENT-A) and 14 siblings (434 rows) (Phase3_M6/labels/agent_plan.json)
def make_plan(ctx):
    units = {l: C.load_units(ctx["root"], l) for l in ctx["manifest"] if ctx["manifest"][l]["in_running_example"]}
    own, sib = [], []
    for s in ("development", "test"):
        by = {}
        for t, l in ctx["sets"][s]: by.setdefault(t, []).append(l)
        for t, ls in sorted(by.items()):
            # Digital letters go first so clean text becomes the reference rather than garbled OCR.
            ls = sorted(ls, key=lambda l: (C.read_mode(ctx["manifest"][l]) != "digital", l)); refs = []
            for l in ls:
                # Find the existing reference sharing the largest fraction of identical units with this letter.
                best, bref = 0.0, None
                for r in refs:
                    rset = {norm(u["text"]) for u in units[r]}; share = sum(norm(u["text"]) in rset for u in units[l]) / len(units[l])
                    if share > best: best, bref = share, r
                # 40% or more identical: sibling. Otherwise it needs its own labelling and becomes a reference.
                if bref and best >= 0.40: sib.append({"letter": l, "reference": bref, "exact_unit_share": round(best, 2), "set": s, "template": t, "read_mode": C.read_mode(ctx["manifest"][l])})
                else: refs.append(l); own.append({"letter": l, "set": s, "template": t, "read_mode": C.read_mode(ctx["manifest"][l])})
    return {"own": own, "siblings": sib, "rows_to_label_by_hand": len(own) * len(ctx["qids"]), "rows_propagated_then_checked": len(sib) * len(ctx["qids"])}

# Script entry: build the plan, save it, and print what must be labelled by hand vs propagated.
if __name__ == "__main__":
    ctx = C.load(); plan = make_plan(ctx); (C.HERE / "labels").mkdir(exist_ok=True); json.dump(plan, open(C.HERE / "labels/agent_plan.json", "w"), indent=1)
    print("label by hand:", [(o["letter"], o["set"][:3]) for o in plan["own"]]); print("propagate:", [(s["letter"], "<-", s["reference"], s["exact_unit_share"]) for s in plan["siblings"]])
    print(plan["rows_to_label_by_hand"], "rows by hand;", plan["rows_propagated_then_checked"], "rows propagated and checked")
