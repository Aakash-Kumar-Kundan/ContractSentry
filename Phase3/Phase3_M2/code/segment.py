"""Stage 2: split a cleaned (masked) letter into numbered units that keep their section heading, and label each unit
with provisional clause types. Extends the Phase 2 splitter (p2_common.segment_units), which merged a heading into the
paragraph after it and so lost it as context. Offsets index into the text passed in."""
import json, re
from pathlib import Path

# Keyword rules (one regex per clause type) used for the provisional labels.
RULES_PATH = Path(__file__).resolve().parent.parent / "config" / "offer_letter" / "clause_rules.json"
UNIT_MAX_CHARS, UNIT_MIN_CHARS = 900, 40          # same values as Phase 2
# Sentence boundary: whitespace after . ; : ! ? that is followed by a capital, bracket, quote or digit.
_SENT = re.compile(r'(?<=[.;:!?])\s+(?=[A-Z(\["\u201c\'\d])')
# Numbered heading start: "3.", "3.1", "B." or "IV." followed by text.
_NUM_HEAD = re.compile(r"^(?:\d+(?:\.\d+)*\.?|[A-Z]\.|[IVX]+\.)\s+\S")
_ANNEX = re.compile(r"(?i)^annexure\b|^annex\b|^schedule\b|^appendix\b")

# Load the rules as compiled case-insensitive regexes, plus the rules version string.
def load_rules(path=RULES_PATH):
    d = json.load(open(path))
    return {k: re.compile(v, re.I) for k, v in d["rules"].items()}, d["version"]

# True for lines that are almost only digits, money or punctuation (fewer than 3 other characters).
def _is_numeric_line(s):
    return len(re.sub(r"[\d\s,.\-/%:₹`]|Rs|INR", "", s)) < 3

# Tokens found in browser-print headers/footers: [URL], dates like 3/7, times, "page 2 of 5".
_NOISE_TOK = re.compile(r"\[URL\]|\b\d{1,2}/\d{1,2}\b|\b\d{1,2}/\d{1,2}/\d{2,4},?|\b\d{1,2}:\d{2}\s*(?:[AP]M)?|\bpage\s+\d+(?:\s+of\s+\d+)?\b", re.I)
# Opening words that mark ordinary sentences (letter greetings, "Please...", "The...") rather than headings.
_NOT_HEAD = re.compile(r"(?i)^(?:dear|yours|regards|sincerely|thanking|thank you|please|you|your|we|the|this|if|in|it|noted|note)\b")

# Browser print furniture glued onto a line: "[URL] 1/3 12/5/2021, 10:30 AM [URL]" and its partial forms.
_FURN = re.compile(r"\[URL\]\s*\d{1,2}/\d{1,2}\s+\d{1,2}/\d{1,2}/\d{2,4},?\s*\d{1,2}:\d{2}\s*(?:[AP]M)?\s*\[URL\]|\d{1,2}/\d{1,2}/\d{2,4},?\s*\d{1,2}:\d{2}\s*(?:[AP]M)?\s*\[URL\]|\[URL\]\s*\d{1,2}/\d{1,2}\b", re.I)
# Bullet markers, table-label words (Name, Amount...), job titles and verbs: all signs a line is NOT a heading.
_BULLET = re.compile(r"^[\u2022\u00b7\u2023\u25cb\u25aa\-\*]\s*")
_FORM_LABEL = re.compile(r"(?i)^(name|designation|description|component|amount|date|signature|particulars|sl\.? ?no\.?)\b[^.]{0,25}$")
_TITLE = re.compile(r"(?i)\b(general manager|manager|director|vice president|head[- ]|signatory|executive officer)\b")
_AUX = re.compile(r"(?i)\b(shall|will|is|are|should|must|may|can|has|have|be)\b")

def is_noise(line):
    """Browser print headers and footers (timestamp, [URL], page n/N): page furniture, not contract text."""
    s = line.strip()
    return bool(s) and not _NOISE_TOK.sub("", s).strip(" ,.-")

# Layout-rule test for a section heading, given the line and the next line. Rules below reject non-headings first.
def is_heading(line, nxt):
    s = line.strip()
    if not s or len(s) > 90 or len(s.split()) > 12: return False
    if re.search(r"\[[A-Z]+\]", s) or "\u25a1" in s or "\u2610" in s: return False          # placeholders, tick boxes
    if _BULLET.match(s) or _FORM_LABEL.match(s) or _TITLE.search(s): return False          # bullets, form labels, signatory titles
    if re.search(r"(?i)\bRs\.?|\bINR\b|\u20b9|`|\d{2},\d{3}", s): return False           # lines carrying amounts
    if _NUM_HEAD.match(s) and (len(s.split()) > 8 or _AUX.search(s)): return False         # numbered sentences
    if _NOT_HEAD.match(s) and not (s.upper() == s or _NUM_HEAD.match(s)): return False
    if re.match(r"(?i)^(?:dear|yours|regards|sincerely)\b", s): return False
    if _is_numeric_line(s) or s.startswith("[") and s.endswith("]") and len(s) < 14: return False
    if re.search(r"[.;!?]$", s) and not _NUM_HEAD.match(s): return False
    if nxt is None or not nxt.strip() or _is_numeric_line(nxt): return False
    # Positive evidence: ALL CAPS, ends with a colon, numbered, an annexure line, or Title Case above a longer line.
    letters = re.sub(r"[^A-Za-z]", "", s)
    if not letters: return False
    upper = s.upper() == s and len(letters) >= 4
    words = re.findall(r"[A-Za-z][A-Za-z'&/\-]*", s)
    titled = len(words) >= 1 and sum(w[0].isupper() for w in words) >= max(1, int(0.7 * len(words)))
    colon = s.endswith(":") and len(s) <= 60
    return bool(upper or colon or _NUM_HEAD.match(s) or _ANNEX.match(s) or (titled and len(nxt.strip()) > len(s) + 20))

# Main splitter: returns (units, headings, number_of_noise_lines_dropped). Each unit keeps character offsets.
# RESULT: 2,819 units and 863 headings over 27 letters; 158 page-furniture lines dropped; minimum text coverage 0.965 (Phase3_M2/reports/m2_summary.json)
def segment(text, labeller=None):
    max_chars, min_chars = UNIT_MAX_CHARS, UNIT_MIN_CHARS
    raw, pos, noise = [], 0, []
    all_lines = text.split("\n")
    norm = [re.sub(r"\s+", " ", l.strip().lower()) for l in all_lines]
    from collections import Counter
    rep = {k for k, c in Counter(norm).items() if c >= 3 and len(k) >= 40}               # page headers and footers repeat on every page
    # Step 1: drop page furniture and repeated headers/footers, keeping every other line with its offsets.
    for line, nl in zip(all_lines, norm):
        ls = pos; pos += len(line) + 1
        if _FURN.search(line):
            line = _FURN.sub("", line); line = " " * (len(line) - len(line.lstrip())) + line.strip()
        s = line.strip()
        if s and (is_noise(s) or nl in rep): noise.append(s); continue
        if s: raw.append({"text": s, "start": ls + (len(line) - len(line.lstrip())), "end": ls + (len(line) - len(line.lstrip())) + len(s)})
    # Step 2: pull out headings; every other line becomes a piece tagged with the heading currently in force.
    pieces, heading, headings = [], None, []
    for i, pc in enumerate(raw):
        nxt = raw[i + 1]["text"] if i + 1 < len(raw) else None
        if is_heading(pc["text"], nxt):
            heading = pc["text"].rstrip(":").strip(); headings.append({"text": heading, "start": pc["start"], "end": pc["end"]}); continue
        pieces.append({**pc, "heading": heading})
    # Step 3: glue tiny fragments (short, no closing punctuation) onto the next piece so units are meaningful.
    merged, carry = [], None
    for i, pc in enumerate(pieces):
        if carry is not None:
            pc = {"text": carry["text"] + " " + pc["text"], "start": carry["start"], "end": pc["end"], "heading": carry["heading"]}; carry = None
        if len(pc["text"]) < min_chars and not re.search(r"[.;!?]$", pc["text"]) and i + 1 < len(pieces):
            carry = pc; continue
        merged.append(pc)
    if carry is not None: merged.append(carry)
    # Step 4: split pieces longer than the maximum, first at sentence boundaries, then at spaces as a last resort.
    units = []
    for pc in merged:
        t = pc["text"]
        if len(t) <= max_chars: units.append(pc); continue
        chunks, cur = [], ""
        for s in _SENT.split(t):
            if cur and len(cur) + 1 + len(s) > max_chars: chunks.append(cur); cur = s
            else: cur = (cur + " " + s) if cur else s
        if cur: chunks.append(cur)
        final = []
        for c in chunks:
            while len(c) > max_chars:
                cut = c.rfind(" ", 0, max_chars); cut = cut if cut > max_chars // 2 else max_chars
                final.append(c[:cut].strip()); c = c[cut:].strip()
            if c: final.append(c)
        if len(final) > 1 and len(final[-1]) < min_chars: final[-2] += " " + final[-1]; final.pop()
        # Recover each chunk's offset by searching for its first 30 characters after the previous chunk.
        search = 0
        for c in final:
            idx = t.find(c[:30], search); idx = search if idx < 0 else idx
            units.append({"text": c, "start": pc["start"] + idx, "end": pc["start"] + idx + len(c), "heading": pc["heading"]}); search = idx + len(c)
    # Step 5: number the units U001, U002, ... and attach provisional clause labels if a labeller was given.
    out = []
    for k, u in enumerate(units, 1):
        d = {"id": f"U{k:03d}", "heading": u["heading"], "text": u["text"], "start": u["start"], "end": u["end"]}
        if labeller: d["clause_labels"] = labeller(u["text"], u["heading"])
        out.append(d)
    return out, headings, len(noise)

# Build a function that labels a unit with every clause type whose keyword rule matches its text.
def make_labeller(rules=None):
    rules = rules or load_rules()[0]
    def label(text, heading):
        # Text matches first; heading matches add types the text did not already have.
        labs = [k for k, rx in rules.items() if rx.search(text)]
        if heading:
            labs += [k for k, rx in rules.items() if k not in labs and rx.search(heading)]
        return labs
    return label
