"""Stage 4 prompts. The letter goes first and the question after it, so a provider's prefix caching can reuse the letter across questions.
The model is never shown which option is 'risky'."""
import hashlib
# Bump this when any prompt text changes; it is part of prompt_hash below.
PROMPT_VERSION = "5.1"
SYSTEM = """You are a careful reader of employment contracts. You will be given the full text of one employment offer letter, split into numbered units such as [U012], and then one question about it. Follow these rules exactly.
1. Answer only from the letter. Do not use outside knowledge and do not assume what such letters usually say.
2. Choose exactly one option key. If the letter does not address the question, choose the option that says it does not.
3. Evidence: copy each quote exactly, character for character, from ONE unit, and give that unit's id. Use the shortest quote that supports your answer, at most 40 words, and include the words that state any value you extract. Give no evidence only when you choose the option saying the letter does not address the question.
4. Values: for each value asked for, copy the text as written in the letter (for example 'Rs. 50,000/-' or 'one (1) year'); write null if the letter does not state it. Do not convert, add up or calculate.
5. Words in square brackets, such as [CANDIDATE] or [ID], replace removed personal data. They are not part of any term.
6. The text may contain scanning errors. Do not guess the meaning of garbled text. If the relevant text is unreadable, say so in the reason and choose the option saying the letter does not address the question.
7. Units marked UNFILLED TEMPLATE are blank forms attached to the letter, not terms agreed with this employee. Ignore them as evidence.
8. Reply with JSON only, in the format requested."""

# Render the letter as numbered units "[U012] text", with "== heading ==" lines when the heading changes.
# Units from unfilled templates get a marker so the model ignores them.
def letter_block(letter_id, units, excluded=(), headings=True):
    out, head = [f"LETTER {letter_id} (masked)"], object()
    for u in units:
        if headings and u["heading"] != head:
            head = u["heading"]
            if head: out.append(f"== {head} ==")
        tag = " [UNFILLED TEMPLATE: not this letter's terms]" if u["id"] in excluded else ""
        out.append(f"[{u['id']}]{tag} {u['text']}")
    return "\n".join(out)

# Render one question: title, party, instructions, options (risky flags hidden), values to extract, reply format.
def question_block(q):
    lines = [f"QUESTION {q['id']}: {q['title']}", f"This question protects the {q['party']}.", q["instructions"], "Options:"]
    lines += [f"  {o['key']}) {o['text']}" for o in q["options"]]
    if q["extract"]:
        lines.append("Values to extract (copy the text as written, or null):")
        lines += [f"  - {e['name']}: {e.get('description') or e['name']} ({e['type']}{', ' + e['unit'] if e.get('unit') else ''})" for e in q["extract"]]
    else:
        lines.append("No values to extract: return an empty list for values.")
    lines.append('Reply with JSON: {"option": "<key>", "values": [{"name": "<value name>", "text": "<text as written or null>"}], "evidence": [{"unit_id": "U012", "quote": "<exact words>"}], "reason": "<at most 40 words>"}')
    return "\n".join(lines)

# Single-question prompt: (system text, user text) with the letter first so caching can reuse it.
def build_prompt(letter_id, units, q, excluded=()):
    return SYSTEM, letter_block(letter_id, units, excluded) + "\n\n" + question_block(q)

def response_schema(q):
    """JSON schema for the reply (passed to the API when it supports one). Our own validation in check.py does not depend on it."""
    return {"type": "object", "required": ["option", "values", "evidence", "reason"], "properties": {
        "option": {"type": "string", "enum": [o["key"] for o in q["options"]]},
        "values": {"type": "array", "items": {"type": "object", "required": ["name", "text"], "properties": {"name": {"type": "string"}, "text": {"type": ["string", "null"]}}}},
        "evidence": {"type": "array", "items": {"type": "object", "required": ["unit_id", "quote"], "properties": {"unit_id": {"type": "string"}, "quote": {"type": "string"}}}},
        "reason": {"type": "string"}}}

# Combined mode (the default since 2026-11-21, the user's choice): ONE call per letter per run answers every question, so each letter is sent k times
# in total instead of k x questions. Trade-off: answers in one reply can influence each other; state it as a method choice.
SYSTEM_COMBINED = SYSTEM.replace("and then one question about it.", "and then several questions about it. Answer every question independently, as if it were the only one.")

# Combined prompt: letter once, then all questions, then one reply format keyed by question id.
# RESULT: test run test_k1_lite made 17 calls (one per letter, 31 questions each): 161,429 input and 49,574 output tokens (Phase3_M5/reports/m5_test_report.json)
def build_combined_prompt(letter_id, units, qs, excluded=(), headings=True):
    qtext = "\n\n".join(question_block(q).rsplit("\n", 1)[0] for q in qs)     # each block minus its own 'Reply with JSON' line
    tail = ('Reply with ONE JSON object whose keys are the question ids (' + ", ".join(q["id"] for q in qs) + '); each value is '
            '{"option": "<key>", "values": [{"name": "<value name>", "text": "<text as written or null>"}], "evidence": [{"unit_id": "U012", "quote": "<exact words>"}], "reason": "<at most 40 words>"}')
    return SYSTEM_COMBINED, letter_block(letter_id, units, excluded, headings) +"\n\n" + qtext + "\n\n" + tail

# JSON schema for a combined reply: one single-question schema per question id.
def combined_schema(qs):
    return {"type": "object", "required": [q["id"] for q in qs], "properties": {q["id"]: response_schema(q) for q in qs}}

# Ablations (milestone 7; k = 1 at temperature 0). no_headings: the combined prompt without the '== heading ==' lines (build_combined_prompt(..., headings=False)).
# no_bank: no question wording, options or rules; only each question's clause type in plain words and the party. Questions sharing (clause type, party)
# get ONE item (identical prompts would only add noise) and the answer is copied back to each of them. R08's clause type is 'other': it is asked as
# 'return of company property' (the coordinator's choice, 2026-11-21).
# The only three answers the no_bank ablation allows.
NO_BANK_ANSWERS = ["risky", "not risky", "not addressed"]
SYSTEM_NO_BANK = SYSTEM_COMBINED.split("\n1.")[0].replace("several questions about it", "several items to check") + """
1. Answer only from the letter. Do not use outside knowledge and do not assume what such letters usually say.
2. For each item answer exactly one of: risky, not risky, not addressed.
3. Evidence: copy each quote exactly, character for character, from ONE unit, and give that unit's id; at most 40 words. Give no evidence only when you answer not addressed.
4. Words in square brackets, such as [CANDIDATE] or [ID], replace removed personal data. The text may contain scanning errors: do not guess the meaning of garbled text.
5. Units marked UNFILLED TEMPLATE are blank forms attached to the letter, not terms agreed with this employee. Ignore them as evidence.
6. Reply with JSON only, in the format requested."""

# Group questions by (clause type in words, party); each group becomes one item K01, K02, ... in the no_bank prompt.
def nobank_groups(qs):
    """[(item key, clause words, party, [qids])] in bank order."""
    g = {}
    for q in qs:
        words = "return of company property" if q["clause_type"] == "other" else q["clause_type"].replace("_", " ")
        g.setdefault((words, q["party"]), []).append(q["id"])
    return [(f"K{i + 1:02d}", w, p, ids) for i, ((w, p), ids) in enumerate(g.items())]

# no_bank prompt: only "is there a clause about X, and is it risky for party P?" items, no bank wording or options.
def build_nobank_prompt(letter_id, units, qs, excluded=()):
    gs = nobank_groups(qs)
    items = "\n".join(f"ITEM {k}: Does the letter contain a clause about {w}? If yes, is it risky for the {p}? Answer risky, not risky or not addressed, with an exact quote." for k, w, p, _ in gs)
    tail = ('Reply with ONE JSON object whose keys are the item ids (' + ", ".join(k for k, *_ in gs) + '); each value is '
            '{"answer": "risky" | "not risky" | "not addressed", "evidence": [{"unit_id": "U012", "quote": "<exact words>"}], "reason": "<at most 40 words>"}')
    return SYSTEM_NO_BANK, letter_block(letter_id, units, excluded) + "\n\n" + items + "\n\n" + tail

# JSON schema for a no_bank reply: one item schema per group key.
def nobank_schema(qs):
    item = {"type": "object", "required": ["answer", "evidence", "reason"], "properties": {"answer": {"type": "string", "enum": NO_BANK_ANSWERS},
            "evidence": {"type": "array", "items": {"type": "object", "required": ["unit_id", "quote"], "properties": {"unit_id": {"type": "string"}, "quote": {"type": "string"}}}}, "reason": {"type": "string"}}}
    gs = nobank_groups(qs); return {"type": "object", "required": [k for k, *_ in gs], "properties": {k: item for k, *_ in gs}}

# 12-character SHA-256 fingerprint of the version and all three system prompts; stored in every run record so a
# run can be tied to the exact prompt wording used.
def prompt_hash():
    return hashlib.sha256((PROMPT_VERSION + SYSTEM + SYSTEM_COMBINED + SYSTEM_NO_BANK).encode()).hexdigest()[:12]
