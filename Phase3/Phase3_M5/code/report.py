"""Builds the development report from a finished run. Every figure is counted from the saved raw responses and the checks; nothing is estimated
except cost (only if prices are set in the config). A mock run writes a clearly labelled pipeline-test report and must never be quoted as a result."""
from collections import Counter, defaultdict

# Turn the list of aggregated answers plus token/time stats into one report dict (counted, not estimated).
def build(answers, raw_stats, record, cfg):
    mock = record.get("backend") == "mock"
    # Quote statistics: count each quote-check status; "verbatim" = exact or normalised match in the cited unit.
    ev = [e for a in answers for e in a.get("_evidence_checks", [])]
    st = Counter(e["status"] for e in ev)
    n_ev = len(ev); verb = st["exact"] + st["normalised"]
    # Only values the model actually gave (not null/empty) count for the value rates.
    vals = [v for a in answers for v in a.get("_value_checks", {}).values() if v["text"] not in (None, "", "null")]
    # Distributions: agreement values, why answers went to review, and which checks failed (text after ":" dropped).
    agree = Counter(round(a["agreement"], 2) for a in answers)
    reasons = Counter(r.split(":")[0] if r.startswith("check_failed") is False else r for a in answers for r in a["review_reasons"])
    fails = Counter(f.split(":")[0] for a in answers for f in a.get("failures", []))
    # Per-question tallies of answers, review count and failure types.
    perq = defaultdict(lambda: {"answers": 0, "review": 0, "failures": Counter()})
    for a in answers:
        p = perq[a["qid"]]; p["answers"] += 1; p["review"] += int(a["review"]); p["failures"].update(f.split(":")[0] for f in a.get("failures", []))
    # How often the single temperature-0 run agrees with the modal answer; and review counts split by ocr/digital letters.
    modal_vs_single = [a["option"] == a.get("single_run_option") for a in answers if a.get("single_run_option") and a["option"]]
    bymode = defaultdict(lambda: [0, 0])
    for a in answers: bymode[a["read_mode"]][0] += 1; bymode[a["read_mode"]][1] += int(a["review"])
    # Cost in USD only if prices are in the config: tokens / 1e6 x price per million (thinking tokens bill as output).
    price = cfg.get("prices_per_million_tokens_usd", {}) or {}
    cost = None
    if price.get("input") is not None and price.get("output") is not None:
        cost = round(raw_stats["input_tokens"] / 1e6 * price["input"] + (raw_stats["output_tokens"] + raw_stats.get("thinking_tokens", 0)) / 1e6 * price["output"], 4)
    # Safe ratio helper: None instead of dividing by zero. Then assemble the report dict.
    r = lambda a, b: None if not b else round(a / b, 4)
    rep = {"WARNING": "MOCK RUN: offline pipeline test with a fake model. These numbers say nothing about any real model. Do not quote them." if mock else None,
           "run_id": record["run_id"], "backend": record["backend"], "model": record.get("model"), "split": record["split_label"], "letters": record["letters"], "questions": len(record["questions"]), "k": record["k"],
           "calls": raw_stats["calls"], "json_valid_rate": r(raw_stats["json_valid"], raw_stats.get("answers", raw_stats["calls"])),
           "evidence_items": n_ev, "quote_verbatim_rate": r(verb, n_ev), "quote_exact_rate": r(st["exact"], n_ev), "quote_in_other_unit": st["exact_other_unit"] + st["normalised_other_unit"],
           "quote_fuzzy": st["fuzzy"], "quote_not_found": st["not_found"],
           "values_extracted": len(vals), "value_parse_rate": r(sum(v["parsed"] is not None for v in vals), len(vals)), "value_in_quote_rate": r(sum(bool(v["in_quote"]) for v in vals), len(vals)), "value_in_cited_unit_rate": r(sum(bool(v.get("in_unit")) for v in vals), len(vals)),
           "answers": len(answers), "agreement_distribution": {str(k_): v for k_, v in sorted(agree.items())}, "review_rate": r(sum(a["review"] for a in answers), len(answers)),
           "review_reasons": dict(reasons), "check_failures": dict(fails), "single_run_matches_modal_rate": r(sum(modal_vs_single), len(modal_vs_single)),
           "review_by_read_mode": {m: {"answers": v[0], "review": v[1]} for m, v in bymode.items()},
           "per_question": {q: {"answers": p["answers"], "review": p["review"], "failures": dict(p["failures"])} for q, p in sorted(perq.items())},
           "tokens": {"input": raw_stats["input_tokens"], "output": raw_stats["output_tokens"], "thinking": raw_stats.get("thinking_tokens", 0)}, "latency_seconds_total": round(raw_stats["latency"], 1),
           "cost_usd": cost, "cost_note": None if cost is not None else "set prices_per_million_tokens_usd in config/m5_config.json to get a cost figure",
           "not_measured": "accuracy: there are no labels until milestone 6"}
    return rep
