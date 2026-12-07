# Milestone 7: what Claude Code does, in order (add to CLAUDE.md section 7)

Do not start a step before the one above it is finished. The test set is scored once.

1. Finish milestone 6: apply the adjudication, `python finalize_labels.py --provisional`, `python audit_sample.py`, and tell the user which file is their 60-row audit. Save the ids of the questions the adjudicator marked ambiguous, with the reasons, to `docs/findings_local.md` (they are the candidates for bank 0.2).
2. Add the two ablation modes to the M5 runner NOW, before freezing, so that they are inside the frozen code hash, and check that the default behaviour is unchanged (the M5 tests must still pass):
   - `no_headings`: the same prompt but with the section heading lines (`== ... ==`) removed.
   - `no_bank`: for each question, the prompt gives only the question's clause type in plain words and the party, and asks: "Does the letter contain a clause about <clause type>? If yes, is it risky for the <party>? Answer risky, not risky or not addressed, with an exact quote." Write rows with a boolean `risky` (true only for "risky") and `option` null.
   Both run with k = 1 at temperature 0 and are compared with `main_single_run`.
3. Full development pass (M5 step 6), then `python Phase3_M7/code/evaluate.py --set development --answers <dev run>/answers.json`. Tune prompts, checks and thresholds on the development set ONLY. Report the figures with the label warning (the labels are provisional).
4. Freeze: `python Phase3_M7/code/freeze.py <dev run>/run_record.json --note "<what was frozen>"`. After this, change nothing in prompts, checks, parsers, the runner or the config.
5. Test run on the 17 test letters with the same model and settings (3 runs plus the temperature-0 run, batched), `ALLOW_TEST=1` and `--allow-test`. Then the two ablation runs on the test letters (17 calls each). About 100 calls in all; check the quota first.
6. `python evaluate.py --set test --final --answers <test run>/answers.json --arm no_headings=<path> --arm no_bank=<path> [--expert <filled sheet>]`. Run it once. If it refuses, tell the user why; do not use --force or --allow-changed-pipeline without the user's explicit instruction.
7. `python audit_report.py` when the user has filled the audit sheet. Put the audit result next to every accuracy figure.
8. Report in plain words: what was measured, the intervals, which questions were not evaluable, and every limit: provisional agent labels, 6 test templates, one model, the free tier, batched calls, the scanned Wipro letters reported separately.
