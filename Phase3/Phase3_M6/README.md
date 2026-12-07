# Milestone 6: labels (tools and guide; the labelling itself needs people)

Status: tools written and tested offline with synthetic labels (9 tests). No real label exists yet and no pre-fill has been run.

**No annotators? Read `AGENT_LABELLING_PROTOCOL.md`.** It sets up provisional labels made by model agents, with propagation across letters of one template and a small human audit. Those labels are flagged provisional everywhere.

## Workflow
1. Pre-fill (a model, not people). Use the Phase3_M5 runner with a model OTHER than the one you will evaluate in milestone 7, one run per question (no temperature-0 run), in the batched mode, on all 27 letters. Running on test letters needs `ALLOW_TEST=1` and `--allow-test`; this is for pre-filling only, never for changing prompts, checks or thresholds. Note the path of the resulting `answers.json`.
2. `cd Phase3_M6/code && python make_label_sheets.py --prefill <path to answers.json>` writes `sheets/A1/`, `sheets/A2/` (test and development sheets) and `reference/units_text/`. Give each annotator only their own folder. Keep `sheets/_blind_key/` away from annotators. Use `--test-annotators` and `--dev-annotators` to set ids.
3. Annotators follow `ANNOTATION_GUIDE.md` and fill their sheets (they open the original PDFs from the PRIVATE package).
4. `python label_agreement.py` writes `reports/label_agreement.json` (kappa per question, pooled kappa, value and evidence agreement, correction rate, anchoring gap) and `labels/adjudication_queue.json`. A third person, or the two annotators together, fill the `final` of each queued row.
5. `python finalize_labels.py` writes `labels/gold_labels.json` and `labels/variability.json` (V per question, and which questions are not evaluable on the test set). It stops if anything is unlabelled or unsettled.
6. RQ4: `rq4/expert_ranking_sheet.json` is ready: an expert ranks the 6 test templates for each party using the original letters, never seeing model output or scores.

## Notes
- Kappa is computed per question; questions whose answer never varies give an undefined kappa and are reported as not evaluable, never as perfect.
- Letters of one template share clauses, so read agreement with the 12-template limit in mind.
- Anchoring: the gap between agreement with the model on shown rows and on blind rows is a rough guide only (different letters).
- Tests: `python -m unittest discover -s tests -v`.

## Agent mode (no human annotators)
`plan_agent_labelling.py` (which letters to label by hand and which to propagate), `propagate_labels.py` (copy and check labels across a template), `audit_sample.py` and `audit_report.py` (one person labels 60 rows blind; agreement with a 95% interval), `finalize_labels.py --provisional [--single]`. See `AGENT_LABELLING_PROTOCOL.md`.
