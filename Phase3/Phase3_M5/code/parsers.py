"""Stage 5 value parsers. The model copies a value as written ('Rs. 50,000/-', 'one (1) year'); these functions turn the text into numbers.
Money -> rupees. Durations -> days, months or years. Handles Indian digit grouping (3,36,877), lakh/lac/crore, words ('Rupees Twenty Five Thousand
Only'), the rupee sign printed as a backtick in the TCS letters, and number words with a repeated digit ('one (1) year')."""
import re

# Number words: units/teens/tens (SMALL), big multipliers (MULT), and filler words to ignore inside an amount (SKIP).
SMALL = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
         "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
         "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
MULT = {"thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "crore": 1e7, "crores": 1e7}
SKIP = {"and", "only", "rupees", "rupee", "rs", "inr", "of"}

def words_to_number(text):
    """'three lakhs fifty thousand' -> 350000. Returns None when the text holds no number word."""
    # cur = the group being built (e.g. "fifty"); total = finished groups (e.g. "three lakhs"); seen = any number word yet.
    total, cur, seen = 0.0, 0.0, False
    for t in re.findall(r"[a-z]+", text.lower()):
        if t in SMALL: cur += SMALL[t]; seen = True
        # "hundred" multiplies the current group; thousand/lakh/crore close it into total; filler words are skipped;
        # any other word after a number ends the number.
        elif t == "hundred": cur = (cur or 1) * 100; seen = True
        elif t in MULT: total += (cur or 1) * MULT[t]; cur = 0.0; seen = True
        elif t in SKIP: continue
        elif seen: break
    return total + cur if seen else None

# Regex pieces. _MARK = a rupee marker (sign, backtick used by TCS letters, Rs, INR, rupees).
# _AMT = optional marker, then digits with commas/decimals (group 2), optional "/-", optional unit word (group 3).
_MARK = r"(?:₹|`|rs\.?|inr|rupees?)"
_AMT = re.compile(r"(" + _MARK + r"\s*)?(\d[\d,]*(?:\.\d+)?)\s*(?:/-)?\s*(crores?\b|cr\b|lakhs?\b|lacs?\b|thousand\b|k\b)?", re.I)
# Multipliers for the unit word after an amount (1 crore = 1e7, 1 lakh = 1e5, k = thousand).
_MONEY_UNIT = {"crore": 1e7, "crores": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "thousand": 1e3, "k": 1e3}

# RESULT: 118 values extracted on test; 82.2% parsed, 75.4% found in the quote, 77.1% in the cited unit (Phase3_M5/reports/m5_test_report.json)
def parse_money_all(text):
    """All rupee amounts in the text. A bare number counts only if it has a rupee marker, comma grouping, 4 or more digits, or a lakh/crore unit."""
    out = []
    for m in _AMT.finditer(text or ""):
        # Strip commas (Indian grouping like 3,36,877 works the same); skip things like version numbers "1.2.3".
        raw = m.group(2).replace(",", "")
        if raw.count(".") > 1: continue
        try: v = float(raw)
        except ValueError: continue
        unit = (m.group(3) or "").lower()
        # Ignore plain small numbers (clause numbers, dates) that have no money signal.
        if not (m.group(1) or "," in m.group(2) or len(raw.split(".")[0]) >= 4 or unit): continue
        out.append(v * _MONEY_UNIT.get(unit, 1))
    # Fallback for amounts written only in words ("Rupees Twenty Five Thousand Only"); 100+ avoids stray words like "one".
    if not out:
        n = words_to_number(text or "")
        if n is not None and n >= 100: out.append(n)
    return out

# First rupee amount in the text, or None.
def parse_money(text):
    r = parse_money_all(text); return r[0] if r else None

# Time unit words, and conversion factors into days / months / years (month = 30 days, year = 365 days: approximations).
_UNIT = re.compile(r"\b(day|week|month|year)s?\b", re.I)
TO_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
TO_MONTHS = {"day": 1 / 30, "week": 7 / 30, "month": 1, "year": 12}
TO_YEARS = {"day": 1 / 365, "week": 7 / 365, "month": 1 / 12, "year": 1}

def parse_duration_all(text):
    """Every duration in the text as (value, unit). Handles '90 days', 'one (1) year', 'three months', 'twenty four (24) months'."""
    res = []
    text = text or ""
    for m in _UNIT.finditer(text):
        # Look at the 60 characters before the unit word. First try digits right before it ("90 days", "(24) months");
        # the regex allows an optional ")" and "-" between number and unit.
        before = text[max(0, m.start() - 60):m.start()]
        d = re.search(r"(\d+(?:\.\d+)?)\s*\)?\s*-?\s*$", before)
        if d: res.append((float(d.group(1)), m.group(1).lower())); continue
        # Otherwise read number words: take the last 4 words, try the longest phrase first, shrink until one parses.
        toks = re.findall(r"[A-Za-z]+", before)[-4:]
        for n in range(len(toks), 0, -1):
            v = words_to_number(" ".join(toks[-n:]))
            if v is not None: res.append((v, m.group(1).lower())); break
    return res

# Convert value from its unit (day/week/month/year) into the requested unit "days", "months" or "years".
def convert(value, unit, to):
    return value * {"days": TO_DAYS, "months": TO_MONTHS, "years": TO_YEARS}[to][unit]

# First duration in the text, converted to the unit asked for (None if there is none).
def parse_duration(text, to="days"):
    r = parse_duration_all(text)
    return convert(r[0][0], r[0][1], to) if r else None

# All durations found in a text, converted; used to check that the model's value really appears in the quote.
def durations_in(text, to="days"):
    return [convert(v, u, to) for v, u in parse_duration_all(text)]
