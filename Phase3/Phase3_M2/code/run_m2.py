"""Milestone 2 runner: stage 1 (read -> mask) and stage 2 (segment -> label) on the running-example letters.
Inputs : the milestone 1 folder (manifest.json, text/OLxx.json produced with p3_read.py).
Outputs: masked/OLxx.txt, units/OLxx.json, reports/ (mask report, survival checks, unit stats).
Needs  : pip install spacy rapidfuzz ; python -m spacy download en_core_web_md   (any NER with the same contract also works)."""
import json, re, sys, time, hashlib
from pathlib import Path
import mask as M, segment as S

# HERE = the Phase3_M2 folder; M1 = the milestone 1 folder (optionally given as the first command-line argument).
HERE = Path(__file__).resolve().parent.parent
M1 =Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "Phase3_M1_offer_letters"
# Which letters to process, their metadata, and the cleaned (still UNMASKED) text of each.
man = json.load(open(M1 / "manifest.json"))["letters"]
ids =[m["letter_id"] for m in man if m["in_running_example"]]
info = {m["letter_id"]: m for m in man}
texts = {i: json.load(open(M1 / "text" / f"{i}.json"))["clean_text"] for i in ids}
# Vocabulary of lowercase words across all letters; helps tell ordinary words from names.
vocab = set(w for t in texts.values() for w in re.findall(r"\b[a-z]{3,}\b", t))
ner = M.spacy_ner(); mk = M.Masker(ner=ner, vocab=vocab)
labeller = S.make_labeller(); rules_version = S.load_rules()[1]
rep, stats, audit_local = {}, {}, {}
# Per letter: mask, prove nothing personal survives, save the masked text, then segment it into units.
for i in ids:
    masked, audit = mk.mask(texts[i])
    ok, findings = M.survival_check(masked, texts[i], audit, mk.cfg, ner, vocab)
    (HERE / "masked" / f"{i}.txt").write_text(masked, encoding="utf-8")
    units, heads, n_noise = S.segment(masked, labeller)
    # Coverage check: non-space characters in the kept lines vs. in the units+headings (should be close to 1.0).
    cov = sum(len(u["text"]) for u in units) + sum(len(h["text"]) for h in heads)
    nonspace = len(re.sub(r"\s", "", "\n".join(l for l in masked.split("\n") if not S.is_noise(l)))); got = len(re.sub(r"\s", "", "".join(u["text"] for u in units) + "".join(h["text"] for h in heads)))
    # Units file: metadata, a hash of the masked text (to detect later changes), headings and numbered units.
    json.dump({"letter_id": i, "employer": info[i]["employer"], "template_id": info[i]["template_id"], "masked_text_sha256": hashlib.sha256(masked.encode()).hexdigest()[:16],
               "clause_rules_version": rules_version, "headings": heads, "units": units}, open(HERE / "units" / f"{i}.json", "w"), ensure_ascii=False, indent=1)
    # Per-letter masking report (shareable) and segmentation statistics.
    rep[i] = {"employer": info[i]["employer"], "template_id": info[i]["template_id"], "survival_passed": ok, "findings": findings, "mask_counts": audit["counts"],
              "ner_persons_accepted": len(audit["ner_persons_accepted"])}
    lens = [len(u["text"]) for u in units]
    stats[i] = {"units": len(units), "headings": len(heads), "units_without_heading": sum(u["heading"] is None for u in units), "max_unit_chars": max(lens), "median_unit_chars": sorted(lens)[len(lens)//2],
                "noise_lines_dropped": n_noise, "units_labelled": sum(bool(u["clause_labels"]) for u in units), "text_coverage": round(got / max(1, nonspace), 3)}
    # the audit holds the original strings that were removed: for the team's eyes only, never to be sent to a model
    audit_local[i] = {"candidate_name_parts": audit["candidate_name_parts"], "ner_persons_accepted": audit["ner_persons_accepted"], "ner_entities_rejected": audit["ner_entities_rejected"]}
# Write the three reports. The LOCAL_ONLY file holds the removed names, so it must never leave the team.
json.dump({"method": "rules seed names from the header and salutation; spaCy NER finds more; accepted NER persons must pass shape, vocabulary, place and position tests; every seeded name is swept through the letter; fuzzy sweep for OCR damage",
           "all_passed": all(r["survival_passed"] for r in rep.values()), "letters": rep}, open(HERE / "reports" / "mask_report.json", "w"), indent=1)
json.dump(audit_local, open(HERE / "reports" / "mask_audit.LOCAL_ONLY.json", "w"), indent=1)
json.dump(stats, open(HERE / "reports" / "segment_stats.json", "w"), indent=1)
# Console summary: letter count, overall pass flag, then the stats of each letter.
print("letters", len(ids), "| all masking checks passed:", all(r["survival_passed"] for r in rep.values()))
for k, v in stats.items(): print(k, v)
