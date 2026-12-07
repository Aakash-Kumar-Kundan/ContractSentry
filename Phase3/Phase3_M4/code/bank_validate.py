"""Validate a question bank: JSON schema plus the rules the schema cannot express. Usage: python bank_validate.py ../bank/bank_0.1.json
Exit code 0 = valid. Warnings (human review incomplete, unverified legal bases) are printed but do not fail."""
import json, sys, hashlib
from pathlib import Path
from jsonschema import Draft202012Validator
import hierarchy as H
# JSON schema file that describes the shape of a question bank.
SCHEMA = Path(__file__).resolve().parent.parent / "schema" / "question_bank.schema.json"
# The only allowed clause_type values; each question must be filed under one of them.
CLAUSE_TYPES = {"confidentiality_and_ip", "non_solicitation_and_non_compete", "notice_period_and_termination", "service_agreement_bond_and_cost_recovery",
                "probation_training_and_confirmation", "relocation_and_transfer", "outside_employment", "background_verification_and_documents",
                "conditions_precedent_and_offer_withdrawal", "data_privacy_consent", "code_of_conduct", "general_terms_and_governing_law",
                "acceptance_and_joining_deadline", "other"}

# Fingerprint of the bank content: SHA-256 of the sorted JSON, cut to 16 hex chars. The hash and frozen flag are
# left out so the hash does not depend on itself. Any edit to a frozen bank changes it.
def bank_hash(bank):
    body = {k: v for k, v in bank.items() if k not in ("bank_hash", "frozen")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

# Returns (errors, warnings). Errors make the bank invalid; warnings only report missing human review.
def validate(bank):
    errors, warnings = [], []
    # First the structural check against the JSON schema (message cut to 120 chars).
    for e in Draft202012Validator(json.load(open(SCHEMA))).iter_errors(bank):
        errors.append("schema: " + "/".join(map(str, e.absolute_path)) + ": " + e.message[:120])
    # Then the per-question rules the schema cannot express.
    seen = set()
    for q in bank.get("questions", []):
        i = q.get("id", "?")
        if i in seen: errors.append(f"{i}: duplicate id")
        seen.add(i)
        # Option keys must be unique, and the "none / not addressed" option must exist and come last.
        keys = [o["key"] for o in q.get("options", [])]
        if len(keys) != len(set(keys)): errors.append(f"{i}: duplicate option keys")
        if q.get("none_key") not in keys: errors.append(f"{i}: none_key is not an option")
        elif q["options"][-1]["key"] != q["none_key"]: errors.append(f"{i}: the none option must be last")
        # Risk marking must match risk_mode: "present_variant" needs a risky option; "absent" means silence itself is risky.
        risky = [o for o in q.get("options", []) if o["risky"]]
        if q.get("risk_mode") == "present_variant" and not risky: errors.append(f"{i}: present_variant question has no risky option")
        if q.get("risk_mode") == "absent" and risky: errors.append(f"{i}: absent question must not mark an option risky (risk is the none answer)")
        if q.get("clause_type") not in CLAUSE_TYPES: errors.append(f"{i}: unknown clause_type {q.get('clause_type')}")
        # Ids start with E for employee-protecting questions and R for employer-protecting ones.
        if q.get("party") == "employee" and not i.startswith("E") or q.get("party") == "employer" and not i.startswith("R"): errors.append(f"{i}: id prefix does not match party")
        # Hierarchy scores: S severity (1-3), E binds after exit (0/1), L enforceability. The stored weight and tier must
        # equal what hierarchy.py computes, so they cannot be typed by hand.
        h = q.get("hierarchy", {})
        try:
            S, E, L = h["severity"]["value"], h["binds_after_exit"]["value"], h["enforceability"]["value"]
            if S not in (1, 2, 3): errors.append(f"{i}: severity must be 1, 2 or 3")
            if E not in (0, 1): errors.append(f"{i}: binds_after_exit must be 0 or 1")
            if q.get("weight") != H.weight(S, E): errors.append(f"{i}: weight {q.get('weight')} is not (S+E)/4 = {H.weight(S, E)}")
            if q.get("tier") != H.tier(S, E): errors.append(f"{i}: tier {q.get('tier')} does not follow the rule ({H.tier(S, E)})")
            if q.get("legal", {}).get("factor") != L: errors.append(f"{i}: enforceability differs from legal.factor")
        except (KeyError, TypeError):
            errors.append(f"{i}: hierarchy incomplete")
        # Every question needs a recorded legal check; no human review only gives a warning.
        lg = q.get("legal", {})
        if not lg.get("checks"): errors.append(f"{i}: no legal check recorded")
        if not lg.get("human_reviewed"): warnings.append(f"{i}: legal basis not reviewed by a person")
    # A frozen bank must still match its stored hash (proves nobody edited it after freezing).
    if bank.get("frozen") and bank.get("bank_hash") != bank_hash(bank): errors.append("frozen bank: hash does not match its content")
    if not bank.get("human_review_complete"): warnings.append("bank: human review is not complete")
    return errors, warnings

# Command line: print a summary, all errors, at most 4 warnings; exit code 1 if any error.
if __name__ == "__main__":
    b = json.load(open(sys.argv[1])); er, wa = validate(b)
    print(f"{len(b['questions'])} questions | errors {len(er)} | warnings {len(wa)} | frozen {b.get('frozen')} | hash {b.get('bank_hash')}")
    for x in er: print("ERROR  ", x)
    for x in wa[:4]: print("WARNING", x)
    if len(wa) > 4: print(f"... and {len(wa) - 4} more warnings")
    sys.exit(1 if er else 0)
