"""Assemble bank 0.1: Phase 2 questions (reused or updated) + the drafting agent's new questions + the hierarchy consensus + the legal pre-check,
then validate and freeze. Reads only files inside Phase3_M4. Usage: python build_bank.py"""
import json, hashlib, re
from pathlib import Path
import hierarchy as H, bank_validate as V
# Inputs, all inside Phase3_M4: Phase 2 questions, new draft questions, hierarchy consensus ratings, legal pre-check.
ROOT = Path(__file__).resolve().parent.parent
P2 = {"employee": json.load(open(ROOT / "drafting/phase2/employee.json")), "employer": json.load(open(ROOT / "drafting/phase2/employer.json"))}
NEW = json.load(open(ROOT / "drafting/new_questions_draft.json"))
RAT = json.load(open(ROOT / "ratings/hierarchy_ratings.json"))["consensus"]
PRE = json.load(open(ROOT / "legal_check/legal_precheck.json"))["checks"]
# Date stamp stored on every question so readers know which version of the law the legal basis describes.
LAW_AS_OF ="law in force on 2026-11-20"
# Phase 2 questions had no clause type; this maps each question id to one of the bank's clause types.
CLAUSE = {"E01": "non_solicitation_and_non_compete", "E02": "non_solicitation_and_non_compete", "R01": "non_solicitation_and_non_compete",
          "E03": "service_agreement_bond_and_cost_recovery", "R05": "service_agreement_bond_and_cost_recovery", "E07": "service_agreement_bond_and_cost_recovery",
          "E04": "notice_period_and_termination", "R04": "notice_period_and_termination", "R06": "notice_period_and_termination",
          "E05": "confidentiality_and_ip", "E09": "confidentiality_and_ip", "R02": "confidentiality_and_ip", "R03": "confidentiality_and_ip",
          "E06": "general_terms_and_governing_law", "E08": "general_terms_and_governing_law", "E10": "general_terms_and_governing_law", "R07": "general_terms_and_governing_law", "R08": "other"}
# Helper: one "value to extract" spec (name, type money/duration/text, unit, description); unit is added only if given.
def ex(name, typ, unit=None, desc=""): d = {"name": name, "type": typ, "description": desc}; d.update({"unit": unit} if unit else {}); return d
# Which numbers or text the model must copy out of the letter for each Phase 2 question (e.g. notice days, bond amount).
EXTRACT = {"E01": [ex("restraint_months", "duration", "months", "length of the post-employment restriction")], "E02": [ex("restraint_months", "duration", "months")], "R01": [ex("restraint_months", "duration", "months")],
           "E03": [ex("amount", "money", "INR", "sum payable on leaving early"), ex("period_months", "duration", "months", "service period it applies to")],
           "R05": [ex("amount", "money", "INR"), ex("period_months", "duration", "months")], "E07": [ex("amount", "money", "INR", "amount withheld or forfeited, if stated")],
           "E04": [ex("employer_notice_days", "duration", "days"), ex("employee_notice_days", "duration", "days")], "R04": [ex("employee_notice_days", "duration", "days")],
           "E08": [ex("cap_amount", "money", "INR", "liability cap, null if none")], "E09": [ex("confidentiality_years", "duration", "years", "how long the duty lasts, null if no end date")],
           "E10": [ex("governing_law", "text"), ex("forum", "text")], "R07": [ex("governing_law", "text")]}
# Questions whose legal basis changed with the 2025 labour codes: (new basis or None, note, citation ids).
# If the first item is None the note is appended to the old basis instead of replacing it.
UPDATE = {"E07": ("Code on Wages 2019, ss.17 to 24: wages must be paid within the s.17 time limits, and no deduction may be made except those the Code authorises (fines, absence, damage or loss, services, advances, loans), with a cap on total deductions in a wage period. A clause letting the employer withhold or forfeit wages beyond these is likely ineffective for wages.",
                  "Replaced the Payment of Wages Act 1936, s.7, which applied to letters dated before 21 Nov 2025 (the letters in the corpus date from 2019 to 2022). Whether bonus or other non-wage amounts can be forfeited is a separate point for the reviewer.", ["L05", "L06", "L07"]),
          "E04": (None, "Update 2026-11-20: the Industrial Relations Code 2020, in force from 21 Nov 2025, replaced the Industrial Disputes Act 1947 and the Industrial Employment (Standing Orders) Act 1946 but applies to workers; whether IT staff are workers and which state Shops and Establishments Act applies is not established.", ["L08", "L20"]),
          "R04": (None, "Update 2026-11-20: same as E04.", ["L08", "L20"]), "R06": (None, "Update 2026-11-20: same as E04.", ["L08"])}
# Legal library ids (L01...) cited for each question; empty list means no retrieved source yet.
CITES = {"E01": ["L01", "L02", "L03", "L04"], "E02": ["L01", "L03", "L04"], "R01": ["L01", "L03"], "E03": ["L15", "L12"], "R05": ["L15"], "E05": ["L17"], "R03": ["L17"], "E06": ["L14"],
         "E08": ["L16"], "E10": ["L13", "L18"], "R07": ["L13", "L18"], "E09": [], "R02": [], "R08": []}

# Turn one Phase 2 question into the bank 0.1 format, applying any legal update.
def convert(q, party):
    i = q["id"]; lg = q["legal"]; upd = UPDATE.get(i)
    basis = lg["basis"]; pred = "none"
    # Apply the legal update: replace the basis, or append the note to it.
    if upd:
        if upd[0]: basis = upd[0]
        else: basis = basis + " " + upd[1]
        pred = upd[1] if upd[0] else "Basis extended; see the update sentence."
    cites = upd[2] if upd else CITES.get(i, [])
    # Plain-English rule saying when an answer counts as risky, depending on the question's risk_mode.
    risk = "risky if the answer is N (no clause protects the employer)." if q["risk_mode"] == "absent" else "risky if the option marked risky is chosen."
    return {"id": i, "title": q["title"], "party": party, "doc_type": "offer_letter", "clause_type": CLAUSE[i], "instructions": q["instructions"], "options": q["options"], "none_key": q["none_key"],
            "risk_mode": q["risk_mode"], "risk_rule": risk, "extract": EXTRACT.get(i, []), "legal": {"type": lg["type"], "basis": basis, "effect": lg["effect"], "factor": lg["factor"],
            "law_as_of": LAW_AS_OF, "predecessor_note": pred, "citations": cites, "phase2_review": lg.get("reviewed_by")}, "keywords": q["keywords"], "rules": q["rules"], "examples": q.get("examples", []),
            "intimation": q["intimation"], "core": q.get("core", False), "cuad_categories": q.get("cuad_categories", []),
            "provenance": {"origin": "phase2_updated" if upd else "phase2_reused", "drafted_by": "project team (Phase 2)", "phase2_weight": q["weight"]}}

# Same conversion for the newly drafted Phase 3 questions, which already carry clause type, citations and extract specs.
def convert_new(q):
    lg = dict(q["legal"]); cites = lg.pop("citations"); pred = lg.pop("predecessor_note", "none")
    return {"id": q["id"], "title": q["title"], "party": q["party"], "doc_type": "offer_letter", "clause_type": q["clause_type"], "instructions": q["instructions"], "options": q["options"], "none_key": "N",
            "risk_mode": q["risk_mode"], "risk_rule": q["risk_rule"], "extract": q["extract"], "legal": {**lg, "law_as_of": LAW_AS_OF, "predecessor_note": pred, "citations": cites},
            "keywords": q["keywords"], "rules": q["rules"], "examples": q["examples"], "intimation": q["intimation"], "core": False, "cuad_categories": [],
            "provenance": {"origin": "phase3_new", "drafted_by": NEW["drafted_by"]}}

# Attach the hierarchy (consensus severity S, binds-after-exit E, enforceability L), derived weight/tier, and legal check.
def finish(q):
    i = q["id"]; r = RAT[i]; S, E, L = r["S"], r["E"], q["legal"]["factor"]
    q["hierarchy"] = {"severity": {"value": S, "reason": r["reason_S"] + f" (rater {r['reason_from_rater']})"}, "binds_after_exit": {"value": E, "reason": r["reason_E"] + f" (rater {r['reason_from_rater']})"},
                      "enforceability": {"value": L, "reason": "From the legal check: " + q["legal"]["effect"]}, "variability": {"value": None, "reason": "computed from the labels at milestone 7, not judged"}}
    # Weight and tier always come from hierarchy.py, never typed by hand.
    q["weight"], q["tier"] = H.weight(S, E), H.tier(S, E)
    chk = PRE[i]; q["legal"]["checks"] = [chk]; q["legal"]["human_reviewed"] = False
    q["provenance"].update({"reviewed_by": ["claude agents: hierarchy raters A, B, C (model)", chk["checker"]], "bank_version": "0.1", "minutes": None})
    q["provenance"]["hierarchy_raters_differed"] = r["raters_who_differed"]
    return q

# Build all 31 questions, then sort: employee questions first, then by id.
qs = [convert(q, "employee") for q in P2["employee"]["questions"]] + [convert(q, "employer") for q in P2["employer"]["questions"]] + [convert_new(q) for q in NEW["questions"]]
qs = sorted((finish(q) for q in qs), key=lambda q: (q["party"] != "employee", q["id"]))
# Wrap the questions in the bank record; not frozen and not human-reviewed until the steps below.
bank = {"bank_id": "offer_letter", "doc_type": "offer_letter", "version": "0.1", "frozen": False, "bank_hash": None, "human_review_complete": False,
        "review_status": "Drafted, rated and legally pre-checked by model agents only (Claude, 2026-11-20). No person has reviewed any legal basis, hierarchy score or question. Frozen so that labels and results tie to one version; the freeze is not a review.",
        "clause_types": sorted(V.CLAUSE_TYPES), "questions": qs}
# Validate, freeze (set the hash), validate again so the hash check runs, then write the file.
er, wa = V.validate(bank)
assert not er, er
# RESULT: 31 questions (19 employee, 12 employer), frozen with hash a7e27eb2ff0ea5da; human_review_complete false (Phase3_M4/reports/m4_summary.json)
bank["frozen"] = True; bank["bank_hash"] = V.bank_hash(bank)
er, wa = V.validate(bank); assert not er, er
(ROOT / "bank").mkdir(exist_ok=True); json.dump(bank, open(ROOT / "bank/bank_0.1.json", "w"), indent=1, ensure_ascii=False)
print("bank 0.1:", len(qs), "questions | hash", bank["bank_hash"], "| warnings", len(wa))
