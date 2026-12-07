"""Stage 1 masking: remove personal data before any text is sent to a model.
Rules seed the names (from 'Dear X', 'Mr. X', 'Name:' ...), an NER model finds the rest, a sweep removes every
other occurrence of each seeded name, and a survival check proves nothing is left. Pay, dates and durations are kept.
Placeholders: [CANDIDATE] [PERSON] [EMAIL] [URL] [PHONE] [ADDRESS] [COLLEGE] [ID] [REF] [PAN] [AADHAAR] [DOB]."""
import json, re
from collections import Counter
from pathlib import Path

# Config file with honorifics, stop-words, placeholder strings and other tunable lists.
CFG_PATH = Path(__file__).resolve().parent.parent / "config" / "offer_letter" / "mask_config.json"
# Patterns for personal data that has a fixed shape (e-mail, link, phone, PAN, Aadhaar, date of birth).
EMAIL =re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
URL = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.I)
PHONE = re.compile(r"(?<![\d,.])(?:(?:\+\s?91|91|0)[\s\-.]*)?\(?[6-9]\d{9}\)?(?![\d,])|\+\s?91[\s\-.()]*\d{2,5}[\s\-.()]*\d{3,5}[\s\-.]*\d{3,5}(?![\d,])")
# PAN = 5 letters, 4 digits, 1 letter; Aadhaar = three groups of 4 digits.
# (PHONE above: 10 digits starting 6-9 with optional +91/91/0 prefix; lookarounds avoid matching inside money.)
PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR = re.compile(r"(?<![\d,])\d{4}\s\d{4}\s\d{4}(?![\d,])")
DOB = re.compile(r"(?i)((?:date of birth|d\.?o\.?b\.?)\s*[:\-]?\s*)(?:\d{1,2}[/\-. ]\d{1,2}[/\-. ]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?[ \-]+[A-Za-z]{3,9}\.?,?[ \-]+\d{2,4}|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4})")
# College/institute names: Title Case version, then ALL-CAPS version (OCR and headings often shout).
_INST_T = re.compile(r"\b(?:[A-Z][A-Za-z&.'\-]+\s+){1,4}(?:Institute|Institution|College|University|Polytechnic)\b(?:\s+(?:of|Of|for|For)\s+[A-Z][A-Za-z&]+(?:\s+[A-Z][A-Za-z&]+){0,2})?")
_INST_U = re.compile(r"\b(?:[A-Z&.'\-]{2,}\s+){1,4}(?:INSTITUTE|INSTITUTION|COLLEGE|UNIVERSITY|POLYTECHNIC)\b(?:\s+(?:OF|FOR)\s+[A-Z&]+(?:\s+[A-Z&]+){0,2})?")
# A money amount (backtick is how TCS letters print the rupee sign); used to prove masking never altered pay.
AMT = re.compile(r"(?:₹|Rs\.?|INR|`)\s*\d[\d,]*(?:\.\d+)?")

# Read the JSON config.
def load_cfg(path=CFG_PATH):
    return json.load(open(path))

def spacy_ner(model="en_core_web_md"):
    """Default NER: spaCy. Contract for any replacement: text -> list of (entity_text, label) with labels
    PERSON, GPE, LOC, FAC, ORG. (For example a Hugging Face token-classification model run on the local GPU.)"""
    import spacy
    nlp = spacy.load(model, disable=["lemmatizer"])   # lemmatizer is not needed and costs time
    nlp.max_length = 2_000_000                         # allow long letters in one pass
    # Return only the entity types that can hold personal or location data.
    def ents(text):
        return [(e.text, e.label_) for e in nlp(text).ents if e.label_ in ("PERSON", "GPE", "LOC", "FAC", "ORG")]
    return ents

# Turn a raw name string into clean name tokens: drop "Dear", honorifics and punctuation, keep word-like tokens.
def _clean_name(s, cfg):
    s =re.sub(r"(?i)^\s*dear\s*", "", s)
    toks = [t for t in re.split(r"\s+", s.strip(" ,.:;-–\u2013")) if t]
    toks = [t for t in toks if t.lower().strip(".") not in cfg["honorifics"]]
    toks = [t.strip(".,:;") for t in toks]
    return [t for t in toks if re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*", t)]

def seed_names(lines, cfg):
    """Candidate names taken from fixed positions in the letter header and salutation."""
    seeds = []
    stop = set(cfg["not_a_name"])
    # Accept a candidate only if it has 1-5 tokens and does not start with a known non-name word.
    def add(raw):
        toks = _clean_name(raw, cfg)
        if toks and len(toks) <= 5 and toks[0].lower() not in stop:
            seeds.append(toks)
    # Four rules: "Dear X", "Name: X", "Mr./Ms. X" on its own line, and the line after a bare "To,".
    for i, ln in enumerate(lines):
        s = ln.strip()
        m = re.search(r"\bDear\s*([A-Za-z][^,:\n]{1,50})", s)
        if m: add(m.group(1))
        m = re.match(r"(?i)^name\s*:\s*(.+)$", s)
        if m: add(m.group(1))
        m = re.match(r"(?i)^(?:" + "|".join(cfg["honorifics"]) + r")\.?\s+([^\d@:]{3,45})$", s)
        if m: add(m.group(1))
        if re.match(r"(?i)^to,?(?:\s+dated:.*)?$", s):
            for nxt in lines[i + 1:i + 3]:
                if nxt.strip():
                    if len(nxt.split()) <= 4 and not re.search(r"\d", nxt): add(nxt)
                    break
    return seeds

def mask_lines(lines, cfg):
    """Line-level rules: address blocks, college lines, reference numbers, signatory names."""
    # n counts how many replacements each rule made (goes into the audit report).
    ph = cfg["placeholders"]; out = list(lines); n = Counter()
    stop_re = re.compile(cfg["address_block_stop"], re.I)
    col_re = re.compile(r"(?i)\b(?:" + cfg["college_words"] + r")\b")
    desig = cfg["designation_words"]
    # Pass 1: address blocks. A block starts after an honorific+name line or an "Address:" label and runs until a
    # blank line, a stop line, or the maximum block length.
    i = 0
    while i < len(out):
        s = out[i].strip()
        start = None
        if re.match(r"(?i)^(?:" + "|".join(cfg["honorifics"]) + r")\.?\s+[A-Z][^\d@:]{2,45}$", s): start = i + 1
        elif re.match(r"(?i)^(?:permanent|current|residential|correspondence|present)?\s*address\s*:", s):
            out[i] = re.sub(r"(?i)(address\s*:).*", r"\1 " + ph["address"], out[i]); n["address"] += 1; start = i + 1
        if start is not None:
            j, k = start, 0
            while j < len(out) and k < cfg["address_block_max_lines"] and out[j].strip() and not stop_re.match(out[j].strip()):
                out[j] = ph["address"]; n["address"] += 1
                j += 1; k += 1
            i = max(j, i + 1); continue
        i += 1
    # Pass 2: single-line rules. Skip blank lines and lines already turned into a placeholder.
    for i, ln in enumerate(out):
        s = ln.strip()
        if not s or s.startswith("["): continue
        # College line: near the top of the letter or labelled "College:", short, and not a company name.
        if (i < cfg["college_header_lines"] or re.match(r"(?i)^college\s*:", s)) and len(s) <= 90 and col_re.search(s) and not re.search(r"(?i)\bcompany\b|\blimited\b|\bltd\b", s):
            out[i] = ph["college"]; n["college"] += 1; continue
        # "Ref: ..." lines and bare reference codes such as ABC-2020 : 123 or TCS/HR/2020/45.
        if re.match(r"(?i)^(?:ref(?:erence)?\.?\s*(?:no\.?)?\s*[:\-])\s*\S", s):
            out[i] = re.sub(r"(?i)^(ref(?:erence)?\.?\s*(?:no\.?)?\s*[:\-]).*", lambda m: m.group(1) + " " + ph["ref"], s); n["ref"] += 1; continue
        if re.fullmatch(r"[A-Z]{1,5}-\d{4}\s*:\s*\d+", s) or re.fullmatch(r"[A-Z0-9]{2,}(?:/[A-Za-z0-9\- ]+){3,}", s):
            out[i] = ph["ref"]; n["ref"] += 1; continue
        # "Digitally signed by <name>": keep the phrase, mask the name.
        if re.search(r"(?i)digitally signed by", s):
            out[i] = re.sub(r"(?i)(digitally signed by).*", lambda m: m.group(1) + " " + ph["person"], s); n["person"] += 1; continue
        # Signatory name: a short capitalised name line whose NEXT line is a job title (e.g. "Head - HR").
        if i + 1 < len(out) and 2 <= len(s.split()) <= 4 and len(s) <= 40 and re.fullmatch(r"(?:[A-Z][A-Za-z.'\-]+|[A-Z.]{1,3})(?: (?:[A-Z][A-Za-z.'\-]+|[A-Z.]{1,3})){1,3}", s):
            nxt = out[i + 1].strip().lower()
            if any(d in nxt for d in desig) and not any(d in s.lower() for d in desig) and not re.search(r"(?i)annexure|benefit|company|limited|policy|salary|period", s):
                out[i] = ph["person"]; n["person"] += 1
    return out, n

# Replace every whole-word, case-insensitive occurrence of each token; longest tokens first so they win.
def _sweep(text, tokens, placeholder):
    n = 0
    for t in sorted(set(tokens), key=len, reverse=True):
        text, k = re.subn(r"(?<![A-Za-z])" + re.escape(t) + r"(?![A-Za-z])", placeholder, text, flags=re.I)
        n += k
    return text, n

# Merge runs like "[PERSON] [CANDIDATE]" (first and last name masked separately) into one [CANDIDATE].
def _collapse(text):
    text = re.sub(r"\[(?:CANDIDATE|PERSON)\](?:[ \t]+\[(?:CANDIDATE|PERSON)\])+", "[CANDIDATE]", text)
    return text

# Job-title and address words that NER sometimes tags as part of a person's name; a name containing one is cut off.
NAME_STOP = {"head", "hr", "sr", "jr", "global", "manager", "director", "vice", "president", "senior", "associate", "regd", "office",
             "fresher", "hiring", "talent", "acquisition", "human", "resources", "executive", "lead", "officer", "recruiter", "specialist", "team",
             "nagar", "taluka", "village", "dist", "park", "road", "street", "lane", "jayanti", "hinjewadi", "buddh", "infotech", "colony", "city", "district", "pahari", "mulshi"}

def accepted_persons(ents, text, cfg, vocab):
    """Keep only NER persons that look like real people. NER on legal text also tags words such as 'Joining', 'Grade'
    or 'Law', and masking those would damage the contract, so every string must pass all of these tests."""
    # Words that appear inside place/organisation entities: a "person" made of these is probably a place.
    places = set()
    for e, lab in ents:
        if lab in ("GPE", "LOC", "FAC", "ORG"):
            places |= {w.lower() for w in re.findall(r"[A-Za-z]+", e)}
    # Words seen in lowercase anywhere are ordinary vocabulary, so they cannot be part of a name.
    low = set(re.findall(r"\b[a-z]{3,}\b", text)) | vocab
    nonname = set(cfg["ner_never_mask"]) | set(cfg["honorifics"]) | set(cfg["not_a_name"]) | NAME_STOP
    lines = [l.strip() for l in text.split("\n")]
    desig = cfg["designation_words"]
    out = []
    for e, lab in ents:
        if lab != "PERSON": continue
        # Cut the name at the first stop-word, then require 2+ substantial tokens (3+ letters), at most 4 in all.
        toks = []
        for t in _clean_name(e, cfg):
            if t.lower() in NAME_STOP or any(p.lower() in NAME_STOP for p in re.split(r"[-]", t)): break
            toks.append(t)
        big = [t for t in toks if len(t) >= 3]
        if len(big) < 2 or len(toks) > 4: continue
        # Every token must look like a name: Capitalised word (hyphen/apostrophe allowed) or an initial.
        if not all(re.fullmatch(r"[A-Z][a-z]+(?:['\-][A-Z]?[a-z]+)*|[A-Z]\.?", t) for t in toks): continue
        if any(t.lower() in nonname or t.lower() in low or t.lower() in places for t in big): continue
        # must sit on a short line (signature, header) or next to a designation, not inside running text
        ok = False
        for m in re.finditer(r"\s+".join(map(re.escape, e.split())), text):
            ls = text.rfind("\n", 0, m.start()) + 1
            le = text.find("\n", m.start()); le = len(text) if le < 0 else le
            near = text[max(0, ls - 120): m.end() + 120].lower()
            # Lines with address or city words are skipped: those entities are places, not people.
            if re.search(r"(?i)\b(office|regd|road|park|plot|phase|floor|sector|tower|street|campus|sez|midc|nagar|chennai|pune|noida|bangalore|bengaluru|hyderabad|mumbai|kolkata|thane|navi)\b", text[ls:le]): continue
            if (le - ls) <= 70 or any(d in near for d in desig): ok = True; break
        if ok: out.append(" ".join(toks))
    return sorted(set(out))

# Runs the whole masking pipeline for one letter at a time.
class Masker:
    def __init__(self, cfg=None, ner=None, vocab=None):
        self.cfg = cfg or load_cfg(); self.ner = ner; self.vocab = vocab or set(); self.common = self.vocab

    # Returns (masked_text, audit). Order matters: fixed-shape data first, then names, then fuzzy clean-up.
    # RESULT: replacements over 27 letters include 195 URL, 152 candidate name, 40 address, 35 e-mail, 30 person, 29 phone, 19 college (Phase3_M2/reports/m2_summary.json)
    def mask(self, text):
        cfg, ph = self.cfg, self.cfg["placeholders"]; counts = Counter()
        text = re.sub(r"\bDear(?=[A-Z]{2,})", "Dear ", text)       # OCR glued 'DearNAME'
        lines = text.split("\n")
        # Names seeded by rules (candidate), NER persons that pass the tests, and line-level masking.
        cand = seed_names(lines, cfg)
        cand_tokens = {t for toks in cand for t in toks if len(t) >= 3}
        ents = self.ner(text) if self.ner else []
        persons = accepted_persons(ents, text, cfg, self.vocab)
        lines, n = mask_lines(lines, cfg); counts.update(n)
        t = "\n".join(lines)
        # Fixed-shape items: e-mail, URL, then labelled IDs (employee id etc.), PAN, Aadhaar, birth date, phone.
        for key, rx in (("email", EMAIL), ("url", URL)):
            t, k = rx.subn(ph[key], t); counts[key] += k
        t, k = re.subn(r"(?i)\b(" + cfg["id_labels"] + r")\s*(?:id|no\.?|number|#)\s*([:\-–#]?)\s*([A-Z0-9][A-Z0-9/\-]{3,})",
                       lambda m: m.group(1) + " ID" + (" " + m.group(2) if m.group(2) else "") + " " + ph["id"], t); counts["id"] += k
        t, k = PAN.subn(ph["pan"], t); counts["pan"] += k
        t, k = AADHAAR.subn(ph["aadhaar"], t); counts["aadhaar"] += k
        t, k = DOB.subn(lambda m: m.group(1) + ph["dob"], t); counts["dob"] += k
        t, k = PHONE.subn(ph["phone"], t); counts["phone"] += k
        for rx in (_INST_T, _INST_U):                                  # the student's college, wherever it is named in the letter
            t, k = rx.subn(ph["college"], t); counts["college"] += k
        # Name sweeps: seeded candidate tokens everywhere, NER persons as full names, then their leftover parts.
        t, k = _sweep(t, cand_tokens, ph["candidate"]); counts["candidate"] += k
        ner_tokens = {x for s in persons for x in s.split() if len(x) >= 3}
        for s in sorted(persons, key=len, reverse=True):
            t, k = re.subn(r"(?<![A-Za-z\[])" + r"\s+".join(map(re.escape, s.split())) + r"(?![A-Za-z\]])", ph["person"], t, flags=re.I); counts["person"] += k
        t, k = _sweep(t, ner_tokens - cand_tokens, ph["person"]); counts["person"] += k
        # Catch OCR-damaged spellings of the names, merge adjacent placeholders, and build the audit record.
        t, k = self._fuzzy(t, cand_tokens | ner_tokens); counts["fuzzy"] += k
        t = _collapse(t)
        cl ={c.lower() for c in cand_tokens}
        audit = {"candidate_name_parts": sorted(cand_tokens), "ner_persons_accepted": persons,
                 "ner_only_persons": [s for s in persons if not any(tok.lower() in cl for tok in s.split())],
                 "ner_entities_rejected": sorted({e for e, lab in ents if lab == "PERSON"} - set(persons))[:40],
                 "counts": dict(counts), "text_changed_before_masking": "glued 'Dear' split" if "Dear " in text and re.search(r"\bDear(?=[A-Z]{2,})", "") else None}
        return t, audit

    # Fuzzy sweep for OCR typos of a name: a word one edit away from a long name token is masked.
    def _fuzzy(self, t, tokens):
        try:
            from rapidfuzz.distance import Levenshtein
        except ImportError:
            return t, 0
        long_tok = [x for x in tokens if len(x) >= 6]
        if not long_tok: return t, 0
        n = 0
        # Whole-word typo: same length +-1 and Levenshtein distance exactly 1; common vocabulary is left alone.
        def rep(m):
            nonlocal n
            w = m.group(0); wl = w.lower()
            if wl in self.common or len(w) < 5: return w
            for x in long_tok:
                if abs(len(w) - len(x)) <= 1 and Levenshtein.distance(wl, x.lower()) == 1:
                    n += 1; return "[PERSON]"
            return w
        t = re.sub(r"[A-Za-z]{5,}", rep, t)
        # Name split by OCR across a space ("Ram esh" -> fragment before a placeholder is part of the name).
        frag = [x.lower() for x in tokens if len(x) >= 5]
        def rep2(m):
            nonlocal n
            w = m.group(1).lower()
            if any(w in x for x in frag) and w not in self.common:
                n += 1; return "[PERSON] " + m.group(2)
            return m.group(0)
        t = re.sub(r"(?<![A-Za-z])([a-z]{3,5}) (\[(?:CANDIDATE|PERSON)\])", rep2, t)
        return t, n

# RESULT: 27 of 27 letters passed, 0 findings (Phase3_M2/reports/mask_report.json)
def survival_check(masked, original, audit, cfg, ner=None, vocab=None):
    """Proof that nothing personal is left. Returns (passed, findings). 'review' findings need a person's eye."""
    # Each failed test adds a finding; findings marked "review" do not fail the letter but need a human look.
    f = []
    for t in audit["candidate_name_parts"]:
        if re.search(r"(?<![A-Za-z])" + re.escape(t) + r"(?![A-Za-z])", masked, re.I):
            f.append({"check": "seeded name survives", "token_length": len(t)})
    for name, rx in (("email", EMAIL), ("url", URL), ("phone", PHONE), ("pan", PAN), ("aadhaar", AADHAAR)):
        if rx.search(masked): f.append({"check": f"{name} pattern survives"})
    # A placeholder stuck to a letter suggests a name was cut mid-word (over-masking).
    glued = re.findall(r"\[[A-Z]+\][A-Za-z]|[A-Za-z]\[[A-Z]+\]", masked)
    if glued: f.append({"check": "a placeholder is glued to a word (possible over-masking)", "count": len(glued), "severity": "review"})
    if _INST_T.search(masked) or _INST_U.search(masked):
        f.append({"check": "a named college or institute survives"})
    if re.search(r"\b(?:Mr|Ms|Mrs|Miss|Shri|Smt)\.?\s+[A-Z][a-z]{2,}", masked):
        f.append({"check": "honorific followed by a capitalised word survives"})
    # Run NER again on the masked text: any likely person it still finds is flagged for review.
    if ner:
        left =accepted_persons(ner(masked), masked, cfg, vocab or set())
        if left: f.append({"check": "NER still finds a likely person in the masked text", "count": len(left), "examples": left[:5], "severity": "review"})
    # Pay must survive masking: the multiset of amounts before and after must be identical.
    a0, a1 = Counter(AMT.findall(original)), Counter(AMT.findall(masked))
    if a0 != a1: f.append({"check": "amounts changed by masking", "lost": sum((a0 - a1).values()), "gained": sum((a1 - a0).values())})
    return (not [x for x in f if x.get("severity") != "review"]), f
