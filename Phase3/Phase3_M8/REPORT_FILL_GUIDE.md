# Where each bracket in the report comes from

Fill a bracket only from the file named here. If the file does not exist yet, leave the bracket and say so. Every results table must also say that the labels are provisional and give the audit result.

| Report place | Source file | Field or action |
| --- | --- | --- |
| Abstract: main result | `Phase3_M7/reports/m7_results_test_FINAL.json` | `metrics_by_arm.main`, `bootstrap_over_templates.accuracy_evaluable` |
| Table 1 (RQ2) | same file | `metrics_by_arm` (accuracy_evaluable, macro_f1_mean_over_evaluable_questions, risky_accuracy_evaluable, value_accuracy) and the matching `ci95` in `bootstrap_over_templates` |
| Table 1 note: not evaluable questions | same file | `questions_not_evaluable` |
| Table 2 (RQ3) | same file, and the test run's report | `rq3` (json_valid_rate, quote_verbatim_rate, quote_in_other_unit, quote_fuzzy, quote_not_found, evidence_overlap_with_gold, accepted_vs_sent_to_review) |
| Table 3 (RQ4) | same file | `rq4.expert_spearman`, `rq4.sensitivity_one_step_weight_changes` |
| Table 4 (Wipro) | same file and the test run's `answers.json` | `main_breakdown.by_read_mode`; per-letter accuracy for OL03, OL05, OL08, OL10 (scanned) against OL04, OL07, OL11, OL12, OL13 (digital), and `review` rates |
| Table 5 (audit) | `Phase3_M6/reports/audit_report.json` | `overall`, `where_agents_chose_a_real_answer`, `where_agents_chose_not_addressed` |
| Section 6: model | the test run's `run_record.json` | `model`, `prompt_hash`, `code_hash`, `bank_hash`, `k`, `temperature` |
| Section 6: freeze | `Phase3_M7/reports/freeze_record.json` and `m7_results_test_FINAL.json` | `pipeline_freeze` |
| Section 6: who ranked (RQ4) | the filled `Phase3_M6/rq4/expert_ranking_sheet.json` | `expert` and date |
| Section 6: tuning on development | `docs/findings_local.md` (Claude Code's log) | what was run on the development letters and what was changed |
| Section 5: ambiguous questions | `docs/findings_local.md` | the question ids and reasons saved after the adjudication |
| Section 7: development check | `Phase3_M7/reports/m7_results_development.json` | same fields as Table 1, development letters |
| Appendix B: identifiers | the test run folder and the freeze record | hashes, model, date |
| Conclusion | all of the above | written last |

Also update, if they changed: the number of letters and templates, the free-tier quota statement, and the list of limitations.
