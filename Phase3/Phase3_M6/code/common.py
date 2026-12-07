"""Shared loading for milestone 6. Reads the bank (M4), split and manifest (M1), units (M2) from the sibling folders of this one."""
import json, random
from pathlib import Path
# HERE is the Phase3_M6 folder; ROOT is the project folder that holds all milestones.
HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parent

# Load the question bank, train/test split and letter manifest into one lookup dictionary.
def load(root=ROOT):
    bank = json.load(open(root / "Phase3_M4/bank/bank_0.1.json"))
    split = json.load(open(root / "Phase3_M1_offer_letters/split.json"))
    manifest = {m["letter_id"]: m for m in json.load(open(root / "Phase3_M1_offer_letters/manifest.json"))["letters"]}
    # sets: for each of development/test, a list of (template, letter) pairs.
    sets = {s: [(t["template_id"], l) for t in split["sets"][s]["templates"] for l in t["letters"]] for s in ("development", "test")}
    # Bundle everything, plus quick maps: question by id, template of a letter, and set of a letter.
    return {"root": root, "bank": bank, "Q": {q["id"]: q for q in bank["questions"]}, "qids": sorted(q["id"] for q in bank["questions"]),
            "split": split, "manifest": manifest, "sets": sets, "template": {l: t for s in sets.values() for t, l in s}, "set_of": {l: s for s, v in sets.items() for _, l in v}}

# A letter counts as 'ocr' if at least half its pages needed OCR, otherwise 'digital'.
def read_mode(m): return "ocr" if m["ocr_pages"] >= max(1, m["n_pages"]) / 2 else "digital"

def blind_letters(ctx, seed=2026):
    """One test letter per test template, drawn with a fixed seed. Annotators label these from scratch, without the model's answer,
    so the effect of seeing a pre-filled answer (anchoring) can be measured."""
    rng = random.Random(seed); out = []
    # Sorting before choosing keeps the pick reproducible whatever the file order.
    for t in ctx["split"]["sets"]["test"]["templates"]:
        out.append(rng.choice(sorted(t["letters"])))
    return sorted(out)

# Read the numbered text units of one masked letter (from milestone 2).
def load_units(root, letter):
    return json.load(open(root / f"Phase3_M2/units/{letter}.json"))["units"]

import re
# Case-insensitive regex test; a list of patterns means all of them must match.
def pattern_hit(p, text):
    """A rule pattern is a regex string, or (Phase 2 convention) a list of regexes that must ALL match."""
    return all(re.search(x, text, re.I) for x in p) if isinstance(p, list) else bool(re.search(p, text, re.I))

# All regexes a question uses to spot its clause: its keywords plus every rule pattern.
def question_patterns(q):
    return list(q["keywords"]) + [p for ps in q["rules"].values() for p in ps]
