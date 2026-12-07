# Provisional labels made by model agents (no human annotators)

Use this only because no annotators exist. Every label it produces is PROVISIONAL. Scoring the pipeline against them measures agreement with the agents, not accuracy, until a human audit (step 6) says how often the agents are right. State this wherever results are reported.

## Rules for the agents
- Work in a FRESH Claude Code session that has not seen the Gemini answers, the milestone 5 reports, the bank's hierarchy scores or any other labels. Label from scratch; no pre-fill (`--prefill` is not used).
- Read the masked unit text in `reference/units_text/OLxx.txt` and follow `ANNOTATION_GUIDE.md`. The `hint_units` in each row are keyword matches to help find the clause; no hint does NOT mean the letter is silent.
- You cannot see the original PDFs. Letters read by OCR (OL21, OL38 and the four scanned Wipro letters) may be misread: say so in `comment` when the text looks garbled, and never guess.
- Mark rows `status: "agent"`; use `unclear` with a comment when the question is ambiguous for the letter. Never invent your own definition of a term.
- Do not change the bank, the units or any M2 to M5 file. Do not look at sheets of other agents until told to.

## Steps
1. `cd Phase3_M6/code && python plan_agent_labelling.py` writes `labels/agent_plan.json`: 13 letters to label by hand (403 rows) and 14 siblings to propagate (434 rows).
2. `python make_label_sheets.py --only <the 13 letters> --dev-annotators AGENT-A --test-annotators AGENT-A --hints` writes `sheets/AGENT-A/`. AGENT-A labels every row of those 13 sheets.
3. `python propagate_labels.py --annotator AGENT-A` copies each reference letter's labels to its siblings and checks every row. Rows whose evidence is not found word for word in the sibling, or where the sibling has a new unit that matches the question, come back with an empty label (`needs_manual`). AGENT-A labels those by hand. Propagation assumes siblings share their template's wording; the check lists the exceptions it finds, not every difference. See `reports/propagation_report.json`.
4. Optional but recommended, for a consistency figure: a SECOND fresh session (AGENT-B) labels the 7 test reference letters (`make_label_sheets.py --only OL01,OL04,OL16,OL21,OL24,OL26,OL38 --test-annotators AGENT-B --hints`) without seeing `sheets/AGENT-A` (move that folder away first). Then `python label_agreement.py --a AGENT-A --b AGENT-B`. This is agreement of one model with itself across sessions, not independent annotators. A THIRD session settles each disagreement in `labels/adjudication_queue.json`, writing a reason, reading both labels and the letter.
5. `python finalize_labels.py --provisional` (add `--single` if step 4 was skipped: test labels then come from AGENT-A alone). This writes `labels/gold_labels.json` (every source prefixed `agent_provisional:`), `labels/PROVISIONAL.json` and `labels/variability.json`.
6. Human audit (the step that makes the labels worth anything): `python audit_sample.py` draws 60 test rows (30 with a real answer, 30 "not addressed", spread over templates). One person labels them from the original PDFs without seeing the agents' answers (`audit/audit_sheet.json`). `python audit_report.py` gives the agreement with a 95% interval. Include letters read by OCR in the audit. My estimate is two to three hours for one person.

## What can be claimed
Before the audit: "agreement with agent-made provisional labels on N rows from 6 test templates". After it: add the audited agreement rate and its interval as the best estimate of how often the provisional labels are right, with the limits (one auditor, small sample, 6 templates). Never call the labels gold or the result accuracy without it.
