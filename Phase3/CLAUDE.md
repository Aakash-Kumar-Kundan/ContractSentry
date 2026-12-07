# ContractSentry Phase 3: instructions for Claude Code

You are continuing a university project (DATA802, data science plus law, NLP). Read this whole file before doing anything. The user is a student on a small team with a tight deadline. Be direct, say what you did and did not check, and never present a model's work as human-verified.

## 1. Hard rules

1. **Personal data.** The letters name students and give their pay. Only the MASKED text may be read by you or sent to any model: `Phase3_M2/masked/` and `Phase3_M2/units/`. Never ask for, open or search any unmasked letter, any `letters/` or `text/` folder, or `mask_audit.LOCAL_ONLY.json`. They are deliberately not in this folder (they are in a separate PRIVATE package). `.claude/settings.json` denies those paths, but deny rules have been reported as unreliable in some Claude Code versions, so keep the private package outside this folder altogether.
2. **API key and tier.** The Gemini key lives in the environment variable `GEMINI_API_KEY`, or in the git-ignored `.env` in this folder (the user's choice; template `.env.example`). Never print it, read `.env`, put the key in code or commit it. On 21 Nov 2026 the user decided to use the FREE tier of the Gemini API, not a billing-enabled project, and accepts the consequence: Google's terms for the unpaid tier (read on 19 Nov) allow submitted content to be used to improve its products and be read by reviewers. Therefore only MASKED text may ever be sent. The pilot (OL14, OL17) already ran on the free tier; it goes in the report's privacy section and limitations.
3. **Test letters.** Tune prompts, thresholds and checks on the 10 DEVELOPMENT letters only. The 17 test letters (see `Phase3_M1_offer_letters/split.json`) are not touched until milestone 7, and then scored once. Build a guard into every runner that refuses test letters unless `--allow-test` is given and `ALLOW_TEST=1` is set; log every use.
4. **No invented results.** If something was not run, say so. Do not fill tables with plausible numbers. Say "not measured" when that is the truth.
5. **Ask before spending.** Run a small pilot, show the token count and a cost estimate, and ask the user before any full run. A full development pass is about 930 calls and about 5.5 million input tokens without caching (59,600 tokens of masked development letters x 31 questions x 3 runs).
6. **Do not reopen decisions in section 4.** Do not silently change data, splits, the bank or the weight rule. If something looks wrong, tell the user and wait.

## 2. Folder map

Letters are `OL01` to `OL49` (27 in the running example). Templates: letters from one employer share a template, so the real sample is 12 templates.

## 3. First steps

```
python -m venv .venv            # then: source .venv/bin/activate   (Windows: .venv\Scripts\Activate.ps1)
pip install -r requirements.txt
python -m spacy download en_core_web_md
$env:PYTHONUTF8=1               # Windows only: required, see below
python verify.py                # expect: 10 of 10 checks passed
```
**Windows:** the code opens files with `open()` and no encoding, so on Windows it reads UTF-8 as cp1252. Without `PYTHONUTF8=1`, verify gives 8 of 10 (M3 cluster sizes and the M4 bank hash fail). Set it in every shell, and pass `encoding="utf-8"` in new code.

`verify.py` works on a temporary copy. The scripts it calls use relative paths, so run them from their own `code/` folder, and remember they rewrite shipped files in place:
```
cd Phase3_M3/code && python build_inventory.py           # rewrites Phase3_M3/inventory.json
cd Phase3_M4/code && python build_bank.py                # rewrites and re-freezes bank_0.1.json (hash must stay a7e27eb2ff0ea5da)
cd Phase3_M4/code && python bank_validate.py ../bank/bank_0.1.json
```
Milestone 2 cannot be re-run here (it needs the unmasked letters). `requirements-pinned.txt` has the exact versions used to produce the shipped results (Python 3.12). If the clustering check fails but counts pass, check `PYTHONUTF8=1` first, then library versions. The laptop has no GPU and none is needed anywhere in this project.

## 4. Decisions already made (do not reopen)

- Data: 27 letters, 12 templates, from the NAAC/DVV compilation; four first-page-only letters were dropped (OL28, OL29, OL33, OL37).
- Split by template, never by letter: 10 development letters (6 templates), 17 test letters (6 templates). The 12-template limit is accepted and must be stated in the methodology. Intervals resample templates.
- The four scanned Wipro letters (OL03, OL05, OL08, OL10; OCR text, about 20% of units garbled) are reported separately from the five digital Wipro letters (OL04, OL07, OL11, OL12, OL13). No repair of the garbled text.
- Model: Gemini through the API (hosted), not a local model. Evaluated model (test run scored 21 Nov 2026): `gemini-3.5-flash-lite`, k = 1 at temperature 0 (the user chose results the same day; `gemini-3.7-flash` and `gemini-3.6-flash` ran out of free daily quota first). The test set is SCORED (Phase3_M7/reports/.scored_once); never re-score without the user's explicit instruction. One model per run, never mixed. Text is masked first (rules plus spaCy NER).
- Labels: a model pre-fills, annotators check and correct. Pre-fill with a different model from the one being evaluated, report the correction rate, and label a random sample of test letters blind to measure anchoring.
- Law: cite current law with the predecessor noted; every question records `law_as_of` (2026-11-20). The four labour codes came into force on 21 Nov 2025; the DPDP Act's main duties start on 13 May 2027.
- RQ4: the expert ranks templates (6 test templates, per party), not letters; the weighted score is compared with an unweighted one by Spearman correlation. With n = 6 this is indicative only.
- Weight rule: w = (S+E)/4, four steps (0.25, 0.5, 0.75, 1.0); tiers by S and E. Weights are derived, never typed by hand. Enforceability L comes from the legal check; variability V from labels at milestone 7.
- Quota: the free tier has limits, so save it. Prefer batched calls (all questions of one letter in one call; `combined: true` in `Phase3_M5/config/m5_config.json`) for the full development pass and later runs; the one-question-per-call mode stays in the code. This departs from the design doc and cross-question influence is untested because no comparison was run, to save quota: state it as a limitation, and run a small comparison later only if quota allows. Do not repeat pilots or run optional comparisons without asking. Handle rate limits with backoff and make runs resumable.
- k = 3 runs at temperature 0.7, no separate temperature-0 run (the single-run ablation was dropped by the user on 21 Nov 2026).
- The thinking level is set to LOW (`thinking_level` in the M5 config) to cut time and tokens (the first pilot used the default and spent about ten times as many thinking tokens as visible output). Its effect on answers has not been tested on real letters.
- Milestone 4 was done by Claude model agents because no human reviewers exist yet. The bank is frozen but NOT human-reviewed (`human_review_complete: false`); 24 of 31 legal bases have no retrieved source. RQ1 (assisted versus manual drafting, blind rating) needs people and is not measured.

## 5. Open decisions (ask the user; defaults in brackets)

1. The unfilled IP agreement attached to the DXC letter OL36 (33 units, full of "pls insert employee"; cluster C17 in `Phase3_M3/inventory.json`). [Default: tell the model that bracketed or "pls insert" text is an unfilled template, and refuse evidence from those units. Record the choice in the run record.]
2. Gemini model. [Candidates from a docs search on 2026-11-19, not tested: `gemini-3.7-flash` as the main model and `gemini-3.5-flash-lite` as a cheaper comparison. List models with the API before use, pin one stable (non-preview) version per run, and log it.]
3. Value thresholds (notice, probation, bond). [Development letters show notice 30 to 90 days, probation 30 to 180 days, service commitment 360 to 730 days. Report flags, do not score them, until the user decides.]
4. The "no bank" ablation: a generic "what is risky for this party?" prompt must be mapped onto the bank's questions to be scored. [Default: ask only for each question's clause type and a yes/no/not-addressed risk call with a quote; compare on binary risky accuracy.]
5. Who the human reviewers, annotators and expert are. Nobody is named yet.

## 6. Milestone 5

Milestone 5 is done; the code in `Phase3_M5/` is the reference.

## 7. After milestone 5 (do not start without the user)

- **Milestone 6, labels: `Phase3_M6/` holds the tools and the annotation guide (tested offline with synthetic labels).** With annotators: (1) pre-fill with the M5 runner using a model other than the evaluated one (list the models; propose one; the evaluated model stays `gemini-3.7-flash`), one run per question, batched, `--letters all` with `ALLOW_TEST=1` and `--allow-test` (pre-filling only, never for tuning); (2) `cd Phase3_M6/code && python make_label_sheets.py --prefill <answers.json>`; (3) tell the user which folders go to which annotator and keep `sheets/_blind_key/` private. Everything after that needs people: see `Phase3_M6/README.md`. Do not label rows yourself.
- **No human annotators (21 Nov 2026).** The user has none. Milestone 6 labels are PROVISIONAL, made by model agents following `Phase3_M6/AGENT_LABELLING_PROTOCOL.md` (started by the user on 21 Nov 2026), with a human audit of 60 rows by the user as the only check on their quality. Labelling agents must be fresh: they must not see Gemini answers, M5 runs or reports, `docs/findings_local.md`, the bank's hierarchy scores or other agents' labels. The pre-fill step is not needed in agent mode. Everywhere results are reported, say "agreement with agent-made provisional labels", not "accuracy".
- **Milestone 7, evaluation: `Phase3_M7/` (harness only, tested offline; see its README and UPDATES_FOR_CLAUDE_MD.md).** RQ2 to RQ4 on the test set, scored once, with baselines (keyword rules; TF-IDF trained on the DEVELOPMENT labels, not Phase 2 data, which covered 8 questions and included this compilation) and ablations, intervals by resampling templates. Questions whose answer never varies are reported as not evaluable. Order, one step at a time:
  1. M6 done (labels finalized `--provisional --single`, audit sample drawn, ambiguous questions in the findings log).
  2. Done 21 Nov 2026: ablations in the M5 runner, `--ablation no_headings|no_bank` (forces k=1, temperature 0, combined, no t0 run; no_bank asks one item per (clause type, party) and writes boolean `risky` with option null; R08's 'other' is asked as "return of company property").
  3. Full development pass (ask first), then `python Phase3_M7/code/evaluate.py --set development --answers <dev run>/answers.json`. Tune on development only; report figures as agreement with provisional labels.
  4. Freeze: `python Phase3_M7/code/freeze.py <dev run>/run_record.json --note "..."`. Then change nothing in prompts, checks, parsers, runner or config.
  5. Test run (17 letters, `ALLOW_TEST=1` and `--allow-test`), then the two ablation runs on the test letters (17 calls each). Check the quota first.
  6. `python evaluate.py --set test --final --answers <test run>/answers.json --arm no_headings=<path> --arm no_bank=<path> [--expert <sheet>]`, once. If it refuses, tell the user; never use `--force` or `--allow-changed-pipeline` without their explicit instruction.
  7. Skipped by the user (21 Nov 2026): no human audit and no human expert ranking. Use the agent audit (Phase3_M6/reports/agent_audit) and the agent ranking (Phase3_M6/rq4/expert_ranking_sheet_AGENT.json), labelled as agent work.
  8. Report plainly with every limit (provisional agent labels, 6 test templates, one model, free tier, batched calls, scanned Wipro reported separately; no_bank cannot be right on 'absent'-mode questions, where silence is risky).
  `main_single_run` needs a temperature-0 run, which section 4 dropped; without one that arm is reported as not measured.
- **Milestone 8, write-up and demo.** Draft methodology and results from the findings log; state every limitation in section 9.

## 8. Working rules

- The findings log is a Claude Doc the user keeps; you cannot edit it. Ask the user to download it as Markdown into `docs/findings_log.md`. Append every new finding you make, dated, with evidence (file) and the report section it feeds, to `docs/findings_local.md`.
- Everything deterministic: fixed seeds, pinned versions, hashes. Save the commands that produced each result.
- Keep code small and tested. Prefer JSON for data. Say plainly when a check could not be run.

## 9. Known issues and limitations (state them in the report)

- Wipro scanned letters have garbled OCR text, including parts of the non-compete clause.
- In OL14, OL30 and OL31 the table label "Designation" was masked as a person name by a masking side effect (harmless to clauses). OL26, OL30 and OL31 contain "HRA @60%" which is not an e-mail.
- Headings are found by layout rules and are imperfect. Clause labels in the units are provisional keyword rules; the milestone 3 inventory supersedes them.
- Of 31 legal bases, 7 are backed by sources retrieved in milestone 4; 24 need a person. Hierarchy ratings came from three raters of one model family, so their agreement (kappa 0.74 and 0.96) is not evidence of reliability.
- The new questions' keyword rules and synthetic examples are untested.
- The letters date from 2019 to 2022, when the old labour Acts applied.
- Development evidence is thin for non-compete (one template), bond (3 units) and clawback (2 units); clause types found only in test templates cannot appear in a development-only inventory.
- R08 (return of property) matches no clause cluster and probably cannot be evaluated.
