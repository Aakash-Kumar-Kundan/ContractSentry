"""Demo logic (no Streamlit here, so it can be tested). Reads saved results: the question bank (M4), the masked units (M2) and an answers.json from a milestone 5 run.
The demo never calls a model and never sees an unmasked letter."""
import json, re
from pathlib import Path

# ROOT = project folder (two levels up); DEMO = this demo folder.
ROOT = Path(__file__).resolve().parents[2]
DEMO = Path(__file__).resolve().parent
# Message templates use generic names like {duration}; this maps them to the bank's real extract-field names.
ALIASES = {"duration": ["restraint_months", "period_months", "confidentiality_years", "training_months", "probation_months"], "employee_notice": ["employee_notice_days"],
           "employer_notice": ["employer_notice_days"], "period": ["period_months"]}

# Load the question bank, plus a lookup of questions by id.
def load_bank(root=ROOT):
    b = json.load(open(root / "Phase3_M4/bank/bank_0.1.json")); return b, {q["id"]: q for q in b["questions"]}

# Load the numbered, masked text units of one letter (never the unmasked letter).
def load_units(letter, root=ROOT):
    return json.load(open(root / f"Phase3_M2/units/{letter}.json"))["units"]

def find_runs(root=ROOT):
    """Real runs first (newest first), then the clearly fake sample run shipped with the demo."""
    # Real M5 runs, newest first; run folders are named so reverse sort puts the latest on top.
    runs = []
    for p in sorted((root / "Phase3_M5/runs").glob("*/answers.json"), reverse=True): runs.append(p.parent)
    sample = DEMO / "sample_run"
    if (sample / "answers.json").exists(): runs.append(sample)
    # Describe each run (label, backend, model, bank hash) from its run_record.json if there is one.
    out = []
    for d in runs:
        rec = json.load(open(d / "run_record.json")) if (d / "run_record.json").exists() else {}
        out.append({"dir": d, "label": f"{d.name} ({rec.get('backend', '?')}, {rec.get('split_label', '?')})", "backend": rec.get("backend"), "model": rec.get("model"), "bank_hash": rec.get("bank_hash")})
    # Stable sort: False sorts before True, so fake (mock) runs always come last.
    out.sort(key=lambda r: r["backend"] == "mock")
    return out

# Same rule as M7's common.risky: is this option the risky one for the protected party? None if no answer.
def risky(q, option):
    if option is None: return None
    # "absent" mode: silence in the letter is itself the risky outcome.
    if q["risk_mode"] == "absent": return option == q["none_key"]
    return any(o["key"] == option and o["risky"] for o in q["options"])

# Format rupees the Indian way (last 3 digits, then groups of 2).
def inr(n):
    """Rupees with Indian digit grouping: 336877 -> 'Rs. 3,36,877'."""
    n = int(round(float(n))); s = str(abs(n))
    # Regex: insert a comma before every group that leaves an even number of digits followed by a final digit triple.
    if len(s) > 3: s = re.sub(r"(\d+?)(?=(\d\d)+(\d)(?!\d))", r"\1,", s)
    return ("-" if n < 0 else "") + "Rs. " + s

# Turn a raw extracted value into display text according to its field type (money, duration or text).
def fmt_value(extract, v):
    if v is None: return None
    if extract["type"] == "money": return inr(v)
    if extract["type"] == "duration":
        # Show whole numbers without ".0", and singularise the unit for exactly 1 ("1 month").
        unit = extract.get("unit", "days"); x = float(v); x = int(x) if x == int(x) else round(x, 1)
        return f"{x} {unit[:-1] if x == 1 else unit}"
    return str(v)

# Build the plain-language warning by filling {placeholders} in the question's intimation template.
def message(q, values):
    """The plain-language message for the party, with the letter's own values filled in; a value the letter does not state shows as '[not stated]'."""
    ex = {e["name"]: e for e in q["extract"]}
    # Replacement for one placeholder: try its own name, then aliases; fall back to "[not stated]".
    def sub(m):
        name = m.group(1); cands = [name] + ALIASES.get(name, [])
        for c in cands:
            if c in ex and values.get(c) is not None: return fmt_value(ex[c], values[c])
        return "[not stated]"
    # Fill every {name} placeholder in the template.
    text = re.sub(r"\{(\w+)\}", sub, q["intimation"])
    return re.sub(r"\b(\d[\d.,]*) (days?|months?|years?) \2\b", r"\1 \2", text)     # the template already says "months": "12 months months" -> "12 months"

# Build the display cards (one per question for the chosen party) from raw answers.
def cards(answers, Q, party):
    """One card per question of this party, risky answers first, then by tier and weight."""
    out = []
    for a in answers:
        q = Q[a["qid"]]
        if q["party"] != party: continue
        # r = risky flag; opt = human-readable text of the chosen option; vals = formatted extracted values.
        r = risky(q, a.get("option"))
        opt = next((o["text"] for o in q["options"] if o["key"] == a.get("option")), "no valid answer")
        vals = {e["name"]: fmt_value(e, (a.get("values") or {}).get(e["name"])) for e in q["extract"]}
        # Only risky answers get a warning message; the rest of the card is the audit trail (evidence, review, law).
        out.append({"qid": q["id"], "title": q["title"], "tier": q["tier"], "weight": q["weight"], "risky": r, "option_key": a.get("option"), "option_text": opt, "values": {k: v for k, v in vals.items() if v},
                    "message": message(q, a.get("values") or {}) if r else None, "evidence": a.get("evidence") or [], "reason": a.get("reason"), "agreement": a.get("agreement"), "review": bool(a.get("review")),
                    "review_reasons": a.get("review_reasons") or [], "enforceability": q["legal"]["factor"], "legal_basis": q["legal"]["basis"], "law_as_of": q["legal"]["law_as_of"]})
    # Order: risky first, then lower tier number (more serious), then heavier weight, then id for stability.
    out.sort(key=lambda c: (not c["risky"], c["tier"], -c["weight"], c["qid"]))
    return out

# The party risk score shown in the demo (same formula as M7's letter_scores, hard answers only).
def party_score(answers, Q, party, weighted=True):
    """R(p) = 100 * sum(w * P * L) / sum(w) over the party's answered questions, P = 1 for a risky answer (milestone 4 and 7 use the same rule)."""
    num = den = 0.0
    for a in answers:
        q = Q[a["qid"]]
        if q["party"] != party or a.get("option") is None: continue
        # w = weight (1 if unweighted), r = risky, L = enforceability factor: add w*P*L to the numerator, w to the denominator.
        w = q["weight"] if weighted else 1.0; r = risky(q, a["option"]); num += w * (1.0 if r else 0.0) * q["legal"]["factor"]; den += w
    return None if not den else round(100 * num / den, 1)

# Find the model's quote inside a unit so the page can highlight it.
def split_quote(text, quote):
    """Splits a unit's text into (before, match, after) around the quote, ignoring case and extra spaces; match is None if it cannot be found."""
    if not quote: return text, None, ""
    # Build a regex from the quote's words, allowing any whitespace between them (line breaks, double spaces).
    pat = r"\s+".join(re.escape(w) for w in quote.split())
    m = re.search(pat, text, re.I)
    return (text[:m.start()], text[m.start():m.end()], text[m.end():]) if m else (text, None, "")
