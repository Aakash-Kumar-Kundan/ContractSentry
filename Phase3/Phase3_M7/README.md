# Milestone 7: evaluation harness (built and tested offline; nothing has been scored)

Status: 9 tests pass with synthetic gold labels and answers. No real result exists. Labels are provisional (agent-made) unless a report says otherwise: every output carries that warning.

## Files
- `code/evaluate.py` the evaluation: arms, metrics, template bootstrap, RQ3, RQ4, sensitivity, one-shot guard, freeze check
- `code/freeze.py` records the pipeline before the test run; `code/baselines.py` keyword rules and TF-IDF; `code/metrics.py`, `code/bootstrap.py`, `code/scoring.py`, `code/common.py`

## What it computes
- RQ2: exact-answer accuracy and macro-F1 on EVALUABLE questions (those whose answer differs across at least two templates), risky-versus-not accuracy, value accuracy, for the arms: main (bank-guided, modal of 3 runs), main_single_run (the temperature-0 run), keyword_rules, tfidf_trained_on_development_labels (test only), plus any ablation arm you pass. Intervals resample templates (B = 1000 by default), with paired differences against main. Questions that never vary are reported separately and never counted as perfect.
- RQ3: quote verbatim rate (read from the run's report), the overlap of cited units with gold evidence units (a proxy: whether a quote supports an answer needs a person), and accuracy of accepted versus sent-to-review answers (the 'no answer checks' ablation).
- RQ4: weighted and unweighted party scores per letter and per template (from the model's answers and from the gold labels), agreement of model and gold scores, Spearman against the expert's ranking if a filled `Phase3_M6/rq4/expert_ranking_sheet.json` is given (`--expert`), and a sensitivity check that moves each question's weight one step. With 6 test templates this is indicative only.
- Breakdowns: by template, by read mode (scanned versus digital Wipro appear under ocr and digital), by party.

## Rules built in
- `--set test` works only with `--final`; the first `--final` writes `reports/.scored_once` and later ones are refused unless `--force "reason"` (logged in `reports/rescoring.log`).
- `--final` compares the test run's `run_record.json` with `reports/freeze_record.json` (model, prompt, code, bank, k, temperature) and refuses if they differ (`--allow-changed-pipeline` overrides and says so in the output).
- Tune on `--set development` as often as you like; the TF-IDF baseline is skipped there because it trains on the development letters.

## Deviation from the design doc
The Phase 2 baselines are not reused: they covered only 8 questions and were trained on a corpus that included this compilation (contract IN01). The TF-IDF baseline is trained on the development labels instead (template-disjoint from the test letters, all questions). Keyword rules come from the bank.

## Not covered
RQ1 needs people. 'Supports the answer' needs a person. The ablation runs (no headings, no bank) need model calls: see UPDATES_FOR_CLAUDE_MD.md for the exact specification.
