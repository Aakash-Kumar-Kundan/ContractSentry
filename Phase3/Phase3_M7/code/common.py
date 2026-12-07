"""Shared loading for milestone 7. Reads the bank (M4), split and manifest (M1), gold labels and variability (M6), and model answers (M5 answers.json)."""
import json
from pathlib import Path
# HERE = the Phase3_M7 folder; ROOT = the project folder that holds all the other milestone folders.
HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parent

# Label a letter "ocr" if at least half its pages needed OCR (scanned), else "digital" (real text layer).
def read_mode(m): return "ocr" if m["ocr_pages"] >= max(1, m["n_pages"]) / 2 else "digital"

# Load everything evaluation needs from earlier milestones into one context dict.
def load(root=ROOT):
    # The question bank (M4) and the development/test split of templates (M1).
    bank = json.load(open(root / "Phase3_M4/bank/bank_0.1.json"))
    split = json.load(open(root / "Phase3_M1_offer_letters/split.json"))
    # Letter metadata keyed by letter id.
    manifest = {m["letter_id"]: m for m in json.load(open(root / "Phase3_M1_offer_letters/manifest.json"))["letters"]}
    # sets[split_name][letter_id] -> template_id, so each letter can be grouped by its template later.
    sets = {s: {l: t["template_id"] for t in split["sets"][s]["templates"] for l in t["letters"]} for s in ("development", "test")}
    return {"root": root, "bank": bank, "Q": {q["id"]: q for q in bank["questions"]}, "qids": sorted(q["id"] for q in bank["questions"]), "manifest": manifest, "sets": sets,
            "split_hash": None}

# Map an answer option to risky / not risky / unknown (None) for the protected party.
def risky(q, option):
    """True if the option is the risky one for the party the question protects. Questions in 'absent' mode are risky when the letter is silent."""
    if option is None: return None
    if q["risk_mode"] == "absent": return option == q["none_key"]
    return any(o["key"] == option and o["risky"] for o in q["options"])

# Read gold labels for one split; also return the PROVISIONAL.json note if the labels are still unconfirmed.
def load_gold(path, set_name):
    gold =[g for g in json.load(open(path)) if g["set"] == set_name]
    prov = Path(path).parent / "PROVISIONAL.json"
    return gold, (json.load(open(prov)) if prov.exists() else None)

# A question is only evaluable if templates give at least 2 distinct answers; a constant answer proves nothing.
def evaluable_questions(variability_path, set_name):
    v =json.load(open(variability_path))["per_question"]
    return {q for q, r in v.items() if r[set_name]["distinct_template_answers"] >= 2}
