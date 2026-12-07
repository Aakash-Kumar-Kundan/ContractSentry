"""Build the labelling sheets. Usage (from Phase3_M6/code):
  python make_label_sheets.py --prefill ../../Phase3_M5/runs/<RUN>/answers.json [--test-annotators A1,A2] [--dev-annotators A1] [--out ../sheets]
The pre-fill must come from a model OTHER than the one that will be evaluated, and one run is enough (see ANNOTATION_GUIDE.md).
Each annotator gets a separate folder of per-letter JSON sheets. Six test letters (one per test template) are 'blind': no pre-fill is shown, and the model's
hidden answers for them go to sheets/_blind_key/ (do NOT give that folder to annotators). Masked unit text for reference goes to reference/units_text/."""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

# Index the model's pre-filled answers by (letter, question) so sheets can look them up; no file means no pre-fill.
def prefill_index(path):
    if not path: return {}
    idx = {}
    for a in json.load(open(path)):
        idx[(a["letter"], a["qid"])] = {"option": a.get("option"), "values": a.get("values", {}), "evidence_units": sorted({e["unit_id"] for e in a.get("evidence", [])}),
                                       "quotes": [e["quote"] for e in a.get("evidence", [])], "reason": a.get("reason"), "model_agreement": a.get("agreement"), "flagged_for_review": a.get("review")}
    return idx

# Keyword-match hints: up to 8 unit ids that might contain the clause, to help the labeller find it.
def hints_for(q, units):
    pats = C.question_patterns(q)
    return [u["id"] for u in units if any(C.pattern_hit(p, u["text"]) for p in pats)][:8]

# Build one sheet row for a question: the question text, an empty label, and the pre-fill unless the letter is blind.
def row(q, pre, blind, hints=None):
    r = {"qid": q["id"], "party": q["party"], "title": q["title"], "instructions": q["instructions"], "options": [{"key": o["key"], "text": o["text"]} for o in q["options"]],
         "values_to_record": [{"name": e["name"], "type": e["type"], "unit": e.get("unit"), "description": e.get("description")} for e in q["extract"]],
         "prefill": None if blind else pre, "label": {"option": None, "values": {e["name"]: None for e in q["extract"]}, "evidence_units": [], "comment": "", "status": None}}
    if not blind and pre is None: r["prefill_note"] = "no pre-fill for this question: label from scratch"
    if hints is not None: r["hint_units"] = hints; r["hint_note"] = "keyword matches only: a hint to find the clause, not an answer; no hit does NOT mean the letter is silent"
    return r

# Write one JSON sheet per (annotator, letter), plus the hidden blind key and readable unit text.
def main(argv=None):
    # Options: pre-fill file, annotator names for each set, output folder, seed and filters.
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prefill"); ap.add_argument("--test-annotators", default="A1,A2"); ap.add_argument("--dev-annotators", default="A1")
    ap.add_argument("--out", default=str(C.HERE / "sheets")); ap.add_argument("--seed", type=int, default=2026); ap.add_argument("--root", default=str(C.ROOT))
    ap.add_argument("--only", help="comma list of letters: build sheets only for these"); ap.add_argument("--hints", action="store_true", help="add keyword hint units to each row")
    a = ap.parse_args(argv); ctx = C.load(Path(a.root)); pre = prefill_index(a.prefill); out = Path(a.out)
    only = set(a.only.split(",")) if a.only else None
    # Pick the blind test letters (fixed seed) and start the index that summarises what was written.
    blind = C.blind_letters(ctx, a.seed); index = {"blind_test_letters": blind, "annotators": {}, "prefill_source": a.prefill, "rows_per_letter": len(ctx["qids"])}
    (C.HERE / "reference/units_text").mkdir(parents=True, exist_ok=True)
    # Loop over both sets and their annotators, building a sheet for every letter.
    for s, ann in (("development", a.dev_annotators.split(",")), ("test", a.test_annotators.split(","))):
        for tmpl, letter in ctx["sets"][s]:
            if only and letter not in only: continue
            m = ctx["manifest"][letter]; is_blind = letter in blind and s == "test"
            for who in ann:
                units = C.load_units(ctx["root"], letter) if a.hints else None
                rows = [row(ctx["Q"][q], pre.get((letter, q)), is_blind, hints_for(ctx["Q"][q], units) if a.hints else None) for q in ctx["qids"]]
                sheet = {"letter": letter, "set": s, "template": tmpl, "employer": m["employer"], "read_mode": C.read_mode(m), "pdf_file": m["file"], "annotator": who,
                         "blind": is_blind, "minutes_spent": None, "rows": rows}
                # Save the sheet in the annotator's own folder and update the counts in the index.
                p = out / who / f"{letter}.json"; p.parent.mkdir(parents=True, exist_ok=True); json.dump(sheet, open(p, "w"), indent=1, ensure_ascii=False)
                index["annotators"].setdefault(who, {"letters": 0, "rows": 0, "blind_letters": 0}); i = index["annotators"][who]; i["letters"] += 1; i["rows"] += len(rows); i["blind_letters"] += int(is_blind)
            # For blind letters, keep the model's answers in a separate key folder annotators never get.
            if is_blind and pre:
                kp = out / "_blind_key" / f"{letter}.json"; kp.parent.mkdir(parents=True, exist_ok=True)
                json.dump({"letter": letter, "note": "model answers hidden from annotators; keep this folder away from them", "answers": {q: pre.get((letter, q)) for q in ctx["qids"]}}, open(kp, "w"), indent=1, ensure_ascii=False)
            # Write a plain-text copy of the letter's masked units, with headings, for easy reading.
            ut = C.HERE / "reference/units_text" / f"{letter}.txt"; head = object(); lines = []
            for u in C.load_units(ctx["root"], letter):
                if u["heading"] != head: head = u["heading"]; lines += ([f"== {head} =="] if head else [])
                lines.append(f"[{u['id']}] {u['text']}")
            ut.write_text("\n".join(lines), encoding="utf-8")
    json.dump(index, open(out / "index.json", "w"), indent=1)
    print(json.dumps({"blind_test_letters": blind, "annotators": index["annotators"]}, indent=1))

if __name__ == "__main__": main()
