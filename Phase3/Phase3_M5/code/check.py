"""Stage 5: cheap checks that catch the common failures before scoring, and agreement across runs.
A quote is VERBATIM when it occurs in the cited unit after normalising case, whitespace, quote marks, dashes and the rupee sign ('exact'), or after
also ignoring punctuation ('normalised'). Fuzzy matches (rapidfuzz partial ratio) are flagged, never accepted silently."""
import json, re, unicodedata
from collections import Counter
from rapidfuzz import fuzz
import parsers as P

# Normalise text so a quote can be compared with the letter: NFKC unicode, curly quotes/dashes to plain,
# rupee sign and backtick to "rs ", "rs." to "rs", collapse whitespace, lower-case.
def ws_norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    for a, b in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"), ("\u20b9", "rs "), ("`", "rs ")):
        s = s.replace(a, b)
    s = re.sub(r"\brs\.", "rs", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip().casefold()

# Even looser form: keep only letters and digits, so punctuation differences do not matter.
def loose(s):
    return re.sub(r"[^a-z0-9]+", " ", ws_norm(s)).strip()

# RESULT: 79.6% of 289 quotes verbatim (74.7% exact); 13 fuzzy, 46 not found, 0 in another unit (Phase3_M5/reports/m5_test_report.json)
def find_quote(quote, units, cited_id, fuzzy_threshold=90):
    """units: {id: text}. Returns (status, found_in, score). status: exact | normalised | exact_other_unit | normalised_other_unit | fuzzy | not_found."""
    # q1 = lightly normalised quote, q2 = punctuation-free quote. An empty quote can never match.
    q1, q2 = ws_norm(quote), loose(quote)
    if not q2: return "not_found", None, 0.0
    # Search the cited unit first, then every other unit; a hit elsewhere gets an "_other_unit" suffix (flagged later).
    order = ([cited_id] if cited_id in units else []) + [u for u in units if u != cited_id]
    for level, f, q in (("exact", ws_norm, q1), ("normalised", loose, q2)):
        for uid in order:
            if q in f(units[uid]):
                return (level if uid == cited_id else level + "_other_unit"), uid, 100.0
    # No substring match: fall back to fuzzy matching (0-100 score) and keep the best unit; only a flagged fallback.
    best, best_id = 0.0, None
    for uid in order:
        s = fuzz.partial_ratio(q2, loose(units[uid]))
        if s > best: best, best_id = s, uid
    return ("fuzzy", best_id, best) if best >= fuzzy_threshold else ("not_found", best_id, best)

# Parse one model reply and check its shape (not whether the answer is right).
# RESULT: 95.26% of test answers were valid JSON; 25 of 527 had no valid run (OL16 18, OL24 7) (Phase3_M5/reports/m5_test_report.json; PHASE3_DETAILED_REPORT.md 4.1)
def parse_response(text):
    """Returns (obj, errors). The reply must be JSON with option, values, evidence and reason."""
    t = (text or "").strip()
    # Remove a ```json ... ``` fence if the model added one.
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try: o = json.loads(t)
    except Exception as e: return None, [f"not valid JSON: {str(e)[:60]}"]
    # Collect every structural problem so the review queue can show them all.
    err = []
    if not isinstance(o, dict): return None, ["JSON is not an object"]
    if not isinstance(o.get("option"), str): err.append("option missing")
    if not isinstance(o.get("values"), list): err.append("values is not a list")
    elif any(not isinstance(v, dict) or "name" not in v or "text" not in v for v in o["values"]): err.append("a value lacks name or text")
    if not isinstance(o.get("evidence"), list): err.append("evidence is not a list")
    elif any(not isinstance(e, dict) or not isinstance(e.get("unit_id"), str) or not isinstance(e.get("quote"), str) for e in o["evidence"]): err.append("an evidence item lacks unit_id or quote")
    if not isinstance(o.get("reason"), str): err.append("reason missing")
    return (None if err else o), err

# Question-specific consistency between the chosen option and the extracted values.
# E04 (notice period): option A means the employer's notice is shorter than the employee's, B the opposite or equal.
# Returns a message when the chosen option contradicts the extracted day counts; None if fine or numbers are missing.
def _e04(option, v):
    er, ee = v.get("employer_notice_days"), v.get("employee_notice_days")
    if er is None or ee is None: return None
    if option == "A" and er >= ee: return "option A says the employer's notice is shorter, but the extracted notice days are not"
    if option == "B" and er < ee: return "option B says the notice is equal or shorter for the employee, but the employer's notice is shorter"
CONSISTENCY = {"E04": _e04}
# Threshold flags: reported, never scored (the thresholds are an open decision, proposed from the development letters).
# question id -> (value name, test, message): e.g. probation over 6 months, joining deadline under 7 days.
FLAGS = {"E11": ("probation_months", lambda x: x > 6, "probation longer than 6 months"), "E19": ("deadline_days", lambda x: x < 7, "deadline under 7 days"),
         "R04": ("employee_notice_days", lambda x: x < 30, "employee notice under 30 days")}

def check_answer(obj, q, units, excluded=(), cfg=None):
    """Checks one parsed answer against the question and the letter. Returns a dict with failures (block acceptance), flags (informative) and details."""
    # Settings with defaults: fuzzy threshold 90, quotes over 40 words are flagged. texts maps unit id -> unit text.
    cfg = cfg or {}; fz = cfg.get("fuzzy_threshold", 90); maxw = cfg.get("quote_max_words", 40)
    texts = {u["id"]: u["text"] for u in units}
    keys = [o["key"] for o in q["options"]]; none_key = q["none_key"]
    # fails block acceptance (answer goes to review); flags are only informative.
    fails, flags, ev_out = [], [], []
    option = obj.get("option")
    if option not in keys: fails.append("invalid_option")
    if option != none_key and not obj["evidence"]: fails.append("evidence_missing")
    # Check each evidence item: quote must be in the letter (ideally in the cited unit) and not from an unfilled template.
    for e in obj["evidence"]:
        st, found, score = find_quote(e["quote"], texts, e["unit_id"], fz)
        if e["unit_id"] not in texts: fails.append("unit_id_unknown")
        if st == "not_found": fails.append("quote_not_found")
        elif st == "fuzzy": flags.append("quote_fuzzy")
        elif st.endswith("_other_unit"): flags.append("quote_in_other_unit")
        if len(e["quote"].split()) > maxw: flags.append("quote_too_long")
        if e["unit_id"] in excluded or (found in excluded and st != "not_found"): fails.append("evidence_from_unfilled_template")
        ev_out.append({"unit_id": e["unit_id"], "status": st, "found_in": found, "score": round(score, 1)})
    # Values must be backed by the text: look for them in the quotes, and in the whole cited units as a second chance.
    quotes = " ".join(e["quote"] for e in obj["evidence"])
    cited = " ".join(texts[e["unit_id"]] for e in obj["evidence"] if e["unit_id"] in texts)     # the whole cited units, for values the quote leaves out
    vals, vals_out = {}, {}
    given = {v["name"]: v["text"] for v in obj["values"]}
    for ex in q["extract"]:
        txt = given.get(ex["name"]); rec = {"text": txt, "parsed": None, "in_quote": None, "in_unit": None}
        # For each value the model gave, parse it to a number and build a test "does this number occur in that text?"
        # (money within 0.5 rupee, durations within 0.01 of the converted unit, text by loose match).
        if txt not in (None, "", "null"):
            if ex["type"] == "money":
                p = P.parse_money(txt); rec["parsed"] = p
                hit = lambda src: p is not None and any(abs(p - x) < 0.5 for x in P.parse_money_all(src))
            elif ex["type"] == "duration":
                to = ex.get("unit", "days"); p = P.parse_duration(txt, to); rec["parsed"] = p
                hit = lambda src: p is not None and any(abs(p - x) < 0.01 for x in P.durations_in(src, to))
            elif ex["type"] == "text":
                rec["parsed"] = txt; hit = lambda src: loose(txt) in loose(src)
            else:
                hit = None
            # Unparseable or absent from the cited unit = failure; present in the unit but not the quote = flag only.
            if hit:
                rec["in_quote"], rec["in_unit"] = hit(quotes), hit(cited)
                if rec["parsed"] is None: fails.append("value_unparseable:" + ex["name"])
                elif not rec["in_unit"]: fails.append("value_not_in_quote:" + ex["name"])
                elif not rec["in_quote"]: flags.append("value_outside_quote")
            if option == none_key: flags.append("value_given_for_none_option")
        vals[ex["name"]] = rec["parsed"]; vals_out[ex["name"]] = rec
    # Question-specific consistency check, then threshold flags (reported, never scored).
    fn = CONSISTENCY.get(q["id"])
    if fn and option in keys:
        msg = fn(option, vals)
        if msg: fails.append("inconsistent_option_and_values")
    fl = FLAGS.get(q["id"])
    if fl and vals.get(fl[0]) is not None and fl[1](vals[fl[0]]): flags.append("threshold_flag:" + fl[2])
    return {"option_ok": option in keys, "failures": sorted(set(fails)), "flags": sorted(set(flags)), "evidence": ev_out, "values": vals_out}

# RESULT: with k = 1, agreement is 1.0 for 502 answers and 0.0 for 25; 15.75% of 527 answers sent to review, 46 for quote_not_found (Phase3_M5/reports/m5_test_report.json)
def aggregate(runs, q, k, agreement_threshold=0.66):
    """runs: list of {'tag','parsed','parse_errors','check'}; tags r0..r(k-1) are the repeated runs, 't0' the temperature-0 run.
    The answer is the modal option over the k repeated runs; agreement = modal count / k (an invalid run counts against agreement)."""
    # Only repeated runs vote. "good" = parsed and a valid option key.
    rep = [r for r in runs if r["tag"].startswith("r")]
    good = [r for r in rep if r.get("parsed") and r["check"]["option_ok"]]
    counts = Counter(r["parsed"]["option"] for r in good)
    reasons = []
    # No usable run at all: nothing to answer, send to review.
    if not counts:
        return {"option": None, "agreement": 0.0, "review": True, "review_reasons": ["no_valid_run"], "values": {}, "evidence": [], "reason": None, "failures": [], "flags": [], "n_valid": 0}
    # Modal option; ties go to the option listed first in the bank. Agreement divides by k, so invalid runs lower it.
    modal, n = max(counts.items(), key=lambda kv: (kv[1], -[o["key"] for o in q["options"]].index(kv[0])))
    agreement = n / k
    # Representative run: first run with the modal option that passed all checks (else the first one).
    cand = [r for r in good if r["parsed"]["option"] == modal]
    rep_run = next((r for r in cand if not r["check"]["failures"]), cand[0])
    # Reasons to send the answer to human review; the 1e-9 avoids float rounding at the threshold (2/3).
    if len(good) < len(rep): reasons.append("some_runs_invalid")
    if agreement + 1e-9 < agreement_threshold: reasons.append("low_agreement")
    if rep_run["check"]["failures"]: reasons += ["check_failed:" + f for f in rep_run["check"]["failures"]]
    # The temperature-0 run (if any) is kept only for the single-run comparison.
    t0 = next((r for r in runs if r["tag"] == "t0" and r.get("parsed")), None)
    return {"option": modal, "agreement": round(agreement, 3), "review": bool(reasons), "review_reasons": reasons, "n_valid": len(good),
            "values": {k_: v["parsed"] for k_, v in rep_run["check"]["values"].items()}, "evidence": rep_run["parsed"]["evidence"], "reason": rep_run["parsed"]["reason"],
            "failures": rep_run["check"]["failures"], "flags": rep_run["check"]["flags"], "single_run_option": (t0["parsed"]["option"] if t0 else None), "run_tags": [r["tag"] for r in runs]}
