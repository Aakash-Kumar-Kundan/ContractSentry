# ContractSentry Phase 3: code walkthrough plan

The slide deck (`ContractSentry_Phase3_deck.html`) is a formality. The real presentation is this live walkthrough of the code.
We follow the data: letter, masked text, units, inventory, bank, prompt, Gemini answer, checks, labels, freeze and scoring, results, demo.

**Total time: about 28.5 minutes** (plus questions).

Every result we point at is a `# RESULT:` comment in the code. Each one names the file the number comes from. There are 44 of them.
Find them all with: `Get-ChildItem -Recurse -Filter *.py | Where-Object FullName -notmatch '\\.venv\\' | Select-String "# RESULT:"` (PowerShell), or search "RESULT:" in the editor.

## Say this once, early, and keep saying it

- The labels, the label audit, the hierarchy ratings, the legal pre-check and the RQ4 "expert" ranking were made by **Claude agents**, not people.
- One person, K.V., reviewed the legal basis of 8 of the 31 questions. That is the only human review.
- So every headline number is **"agreement with agent-made provisional labels"**. It is not accuracy.
- The test set was scored **once**. We never re-score it, and we never run anything that calls an API during the talk.

## Running order

Speakers are **suggestions**. Swap them freely.

| # | Section | Minutes | Suggested speaker |
|---|---|---|---|
| 1 | Proof it reproduces: `verify.py` and tests | 2.5 | Khushi V |
| 2 | M1: PDF to letters, templates, split | 2 | Khushi V |
| 3 | M2: masking and units | 2.5 | Khushi V |
| 4 | M3: clause inventory | 2 | Mehak |
| 5 | M4: question bank and weights | 3 | Mehak |
| 6 | M5 stage 4: prompt and Gemini answer | 2.5 | Akash |
| 7 | M5 stage 5: the checks | 3 | Akash |
| 8 | M6: labels (made by agents) | 2.5 | Mehak |
| 9 | M7: freeze, one-shot scoring, baselines, bootstrap | 3 | Sairaj Bhise |
| 10 | M7: results (RQ2, RQ3, RQ4) | 2 | Sairaj Bhise |
| 11 | M8: the demo | 2.5 | Sairaj Bhise |
| 12 | Close: what it shows and what it does not | 1 | Akash |
| | **Total** | **28.5** | Khushi 7, Mehak 7.5, Akash 6.5, Sairaj 7.5 |

Questions for each step are answered in `VIVA_ANSWERS.md` (same folder). Look up the topic named under "Likely questions".

---

## 1. Proof it reproduces (2.5 min)

**Open:** `verify.py` (whole file, 64 lines). Then `Phase3_M5/tests/test_m5.py` in a second tab.

**Say:**
- Before any result, we show the work reproduces. `verify.py` copies the project to a temp folder and rebuilds M3 and M4 there.
- It also checks the shipped M2 outputs and scans the masked text for e-mails, phones and "Mr. Name".
- Milestone 2 cannot re-run here on purpose: it needs the unmasked letters, which are not in this folder.
- The later milestones have unit tests: M5 24, M6 10, M7 9, M8 7 (1 skipped, the retired Streamlit app).

**Point at:** the `# RESULT:` lines at `verify.py` lines 16, 19, 45, 56 and 64 ("10 of 10 checks passed").

**Live command (optional, about 1 minute):**
```
$env:PYTHONUTF8=1
.venv\Scripts\python.exe verify.py
.venv\Scripts\python.exe Phase3_M5\tests\test_m5.py
```
Expected: `10 of 10 checks passed`, then `Ran 24 tests ... OK`. Without `PYTHONUTF8=1` verify gives 8 of 10 on Windows.

**Takeaway:** Anyone can rebuild our M1 to M4 outputs from this folder and get the same hash.

**Likely questions** (see `VIVA_ANSWERS.md`): why M2 cannot be re-run; why 8 of 10 without UTF-8 mode; what the tests cover.

---

## 2. M1: from one PDF to letters, templates and a split (2 min)

**Open:**
- `Phase3_M1_offer_letters/code/p3_read.py`, function `read_pages` (line 152; RESULT at line 161).
- `Phase3_M1_offer_letters/code/letters_def.py`, the `LETTERS` list (RESULT at line 6).
- `Phase3_M1_offer_letters/code/make_split.py` (RESULT at line 26).

**Say:**
- The source is one 289-page compilation. PyMuPDF reads the text layer; pages with almost no text go to OCR.
- A new rule also OCRs pages drawn as vector outlines. The old rule would have left 35 pages empty.
- Letters from one employer share a template. So we have 12 templates, not 27 independent letters.
- We split by template, never by letter: 10 development letters, 17 test letters, 6 templates each.

**Point at:** RESULT lines: 289 pages, 75 by OCR; 51 documents, 27 letters, 12 templates; 230 valid splits.

**Live command:** none (M1 needs the private PDF).

**Takeaway:** The template, not the letter, is our unit of independence, and that shaped every later step.

**Likely questions:** why split by template; why only 12 templates; why four first-page-only letters were dropped.

---

## 3. M2: masking, then units (2.5 min)

**Open:**
- `Phase3_M2/code/mask.py`: `Masker.mask` (line 182; RESULT at 181) and `survival_check` (line 251; RESULT at 250).
- `Phase3_M2/code/segment.py`: `segment` (line 67; RESULT at 66).
- Show one masked output: `Phase3_M2/units/OL04.json` (masked, safe to open).

**Say:**
- Masking runs before any model sees text. Rules find e-mails, phones, IDs; names come from the header and salutation, then spaCy NER.
- The survival check then tries to prove nothing personal is left. If anything is found, the letter fails.
- Then `segment` splits each masked letter into numbered units like `[U012]`, each with its heading.
- Units let the model cite evidence by id, and let us check its quotes.

**Point at:** RESULT: "27 of 27 letters passed, 0 findings"; replacements (195 URL, 152 candidate name, ...); 2,819 units, 863 headings.

**Live command:** none (M2 needs unmasked letters). `verify.py` already re-checked these totals in section 1.

**Takeaway:** Only masked text ever left our machine, and we checked that for all 27 letters.

**Likely questions:** what NER misses (Indian names, lower-case colleges); the "Designation" side effect; why pay and dates are kept; the free-tier privacy decision.

---

## 4. M3: clause inventory (2 min)

**Open:**
- `Phase3_M3/code/inventory.py`: `load_dev_units` (line 30; RESULT at 29) and `vectorise`.
- `Phase3_M3/code/build_inventory.py`: clustering (RESULT at 25) and the keyword-rule comparison (RESULT at 45).

**Say:**
- Only the 10 development letters are used, so the test letters stay unseen.
- Identical units are removed first: 1,048 become 574, because templates repeat text.
- TF-IDF, then SVD to 80 dimensions, then average-linkage clustering into 45 clusters.
- A team member reads the clusters and names them; they group into 13 clause types.
- The clusters showed our old keyword rules were too broad (termination only 34% on target).

**Point at:** RESULT lines in both files.

**Live command:** none needed; `verify.py` rebuilt this in section 1.

**Takeaway:** The corpus, not our guesses, decided which clause types the bank must cover.

**Likely questions:** why k = 45; why TF-IDF and not embeddings; the blind spot (types only in test templates); the unfilled DXC template (cluster C17).

---

## 5. M4: the question bank and its weights (3 min)

**Open:**
- `Phase3_M4/code/hierarchy.py`: `tier` (line 11), `weight` (line 18), `weighted_kappa` (line 29). RESULT above each.
- `Phase3_M4/code/build_bank.py`: the freeze (RESULT at line 87).
- `Phase3_M4/code/agent_legal_summary.py` (RESULT at line 21).

**Say:**
- 31 questions: 19 protect the employee, 12 the employer.
- Each question has a severity S (1 to 3) and "binds after exit" E (0 or 1). The weight is w = (S+E)/4. Nobody types a weight by hand.
- S and E came from three Claude raters of one model family. Their kappa (0.74, 0.96) is not evidence of reliability.
- The legal pre-check was also an agent. Only 7 of 31 bases had a retrieved source. K.V. reviewed 8.
- The bank is frozen with hash `a7e27eb2ff0ea5da`, so every later result ties to one version.

**Point at:** RESULT: tiers 15/13/3; weights 6/9/14/2; kappa 0.74 and 0.96; hash; legal check 5 confirmed, 26 changed.

**Live command (optional):** `cd Phase3_M4\code; ..\..\.venv\Scripts\python.exe bank_validate.py ..\bank\bank_0.1.json` (read-only; expect 0 errors, 32 warnings, hash a7e27eb2ff0ea5da).
Do **not** run `build_bank.py` in place: it rewrites the shipped bank. `verify.py` runs it on a copy.

**Takeaway:** The bank is frozen and traceable, but it was built and checked by agents, not reviewed by people.

**Likely questions:** why four weight steps not five; who K.V. is and what changed; why 24 legal bases have no source; the DPDP Act start date.

---

## 6. M5 stage 4: the prompt and the Gemini answer (2.5 min)

**Open:**
- `Phase3_M5/code/prompts.py`: `SYSTEM` (line 6), `letter_block` (line 18), `build_combined_prompt` (line 58; RESULT at 57).
- `Phase3_M5/code/backends.py`: `GeminiBackend` (line 73; RESULT at 72).
- `Phase3_M5/code/run_stage45.py`: `guard_test` (line 53; RESULT at 52).
- One saved answer: `Phase3_M5/runs/test_k1_lite/answers.json` (search for `"OL04"`).

**Say:**
- The letter goes first, as numbered units, then all 31 questions in one call. That saved free-tier quota.
- The model must answer only from the letter, quote exactly, and reply in JSON.
- The model is never told which option is "risky".
- The evaluated model was `gemini-3.5-flash-lite`, one run per letter, temperature 0. That was 17 calls for the test set.
- `guard_test` refuses test letters unless two switches are set, and logs every use.

**Point at:** RESULT: 17 calls, 161,429 input tokens; the model settings from `run_record.json`.

**Live command:** **none.** Never run `run_stage45.py`: it calls the API. Show the saved `answers.json` instead.

**Takeaway:** Each answer comes with a quote and a unit id, so it can be checked.

**Likely questions:** why one call for 31 questions (and the untested cross-question effect); why k = 1, not 3; why flash-lite; free tier and privacy.

---

## 7. M5 stage 5: the checks (3 min)

**Open:**
- `Phase3_M5/code/check.py`: `find_quote` (line 23; RESULT at 22), `parse_response` (line 43; RESULT at 42), `check_answer` (line 75), `aggregate` (line 134; RESULT at 133).
- `Phase3_M5/code/parsers.py`: `parse_money_all` (line 35; RESULT at 34).

**Say:**
- First: is the reply valid JSON with a real option? 95.26% were.
- Then: is each quote really in the cited unit? Exact, then normalised, then fuzzy as a flagged fallback.
- Values like "Rs. 3,36,877/-" or "one (1) year" are parsed to numbers and must be found in the text.
- Any failure sends the answer to a person's review queue. 15.75% were sent.

**Point at:** RESULT: 79.6% of 289 quotes verbatim, 46 not found; 118 values, 82.2% parsed; review 15.75%.

**Live command (optional):** `.venv\Scripts\python.exe Phase3_M5\tests\test_m5.py` (24 tests, includes the Indian money formats).

**Takeaway:** The checks prove a quote exists, but (as section 10 shows) they did not catch wrong answers.

**Likely questions:** why fuzzy threshold 90; why "value outside quote" is only a flag; what happened to the 25 malformed answers (OL16, OL24).

---

## 8. M6: the labels, made by agents (2.5 min)

**Open:**
- `Phase3_M6/code/plan_agent_labelling.py`: `make_plan` (line 15; RESULT at 14).
- `Phase3_M6/code/propagate_labels.py`: `propagate_sheet` (line 44; RESULT at 43).
- `Phase3_M6/code/label_agreement.py`: `cohen_kappa` (line 11; RESULT at 10).
- `Phase3_M6/code/finalize_labels.py` (RESULT at line 78) and `Phase3_M6/code/audit_report.py` `wilson` (RESULT at 10).

**Say:**
- We had no human annotators. Fresh Claude agents labelled from masked text, without seeing Gemini's answers.
- One reference letter per template was labelled by hand; siblings were copied only where every evidence unit matched.
- A second agent labelled the 7 test references: 94.5% agreement, kappa 0.898. That is one model agreeing with itself.
- A third agent settled the 14 disagreements. A fourth relabelled 60 rows: 58 agree.
- So these are provisional labels. The human audit was skipped by the user's decision.

**Point at:** RESULT: 331 propagated, 103 sent back; 833 labels (523 test); 58 of 60, Wilson [0.886, 0.991].

**Live command (optional):** `.venv\Scripts\python.exe Phase3_M6\tests\test_m6.py` (10 tests). Note: it rewrites `Phase3_M6/reference/units_text/*.txt` from the masked units.

**Takeaway:** The labels are consistent, but they are agent labels, so our scores are agreement, not accuracy.

**Likely questions:** why agents count as "provisional"; the 4 unreadable OL10 rows; the Wipro E08/E16 label inconsistency; anchoring not measured.

---

## 9. M7: freeze, one-shot scoring, baselines, bootstrap (3 min)

**Open:**
- `Phase3_M7/code/freeze.py` (RESULT at line 13).
- `Phase3_M7/code/evaluate.py`: the one-shot guard (line 74; RESULT at 72).
- `Phase3_M7/code/baselines.py`: `rules_baseline` (line 16) and `tfidf_baseline` (line 32), RESULT above each.
- `Phase3_M7/code/bootstrap.py`: `bootstrap` (line 18; RESULT at 16).

**Say:**
- Before the test run we froze model, prompt, code and bank hashes. The test run matched them exactly.
- `evaluate.py --final` writes a `.scored_once` marker. A second run is refused. `--force` was never used.
- Two baselines: the bank's own keyword rules, and TF-IDF trained on development labels only.
- Intervals resample the 6 test templates, not letters, 1,000 times with seed 2026.

**Point at:** RESULT: frozen 19:18, scored 19:25; main 77.8% [63.4, 82.3]; keyword 60.8%, TF-IDF 49.3%; differences include 0.

**Live command (optional):** `.venv\Scripts\python.exe Phase3_M7\tests\test_m7.py` (9 tests, synthetic data, about 17 s).
**Never run** `evaluate.py` or `freeze.py`.

**Takeaway:** The test set was touched once, with a pipeline frozen beforehand.

**Likely questions:** freezing from a record-only run with no dev tuning; why template bootstrap; why the interval is skewed (T05).

---

## 10. M7: results (2 min)

**Open:**
- `Phase3_M7/code/evaluate.py`: `main_breakdown` (line 123; RESULT at 121).
- `Phase3_M7/code/metrics.py`: `macro_f1` (RESULT at 6), `review_split` (RESULT at 55).
- `Phase3_M7/code/scoring.py`: `rq4` (RESULT at 49), `sensitivity` (RESULT at 58).
- `Phase3_M7/code/rq4_human_factors.py` (RESULT at 24).
- Keep `Phase3_M7/reports/m7_results_test_FINAL.json` open as the source.

**Say:**
- RQ2: 77.8% agreement with agent-made provisional labels. Beats both baselines on the estimate, but no difference interval excludes 0. Six templates cannot separate them.
- RQ3: answers the checks accepted agreed 80.0%; answers sent to review agreed 94.8%. The checks did not catch errors.
- RQ4: the score's template ranking vs one Claude agent's ranking: Spearman 0.943 employee, 0.771 employer, n = 6. Indicative only.
- No one-step weight change altered the ranking. K.V.'s factors changed no ranking either.
- RQ1 was not measured: it needs people.

**Point at:** the RESULT lines above.

**Live command:** none.

**Takeaway:** Promising agreement, honest uncertainty: six templates and agent labels limit what we can claim.

**Likely questions:** why not "accuracy"; T05 at 38.7%; scanned vs digital Wipro; why the weights did not matter; what RQ1 needed.

---

## 11. M8: the demo (2.5 min)

**Open:** `Phase3_M8/demo/build_static.py`, `build` (line 61; RESULT at 60). Then switch to `Phase3_M8/demo/demo.html` in the browser.

**Say:**
- The demo is one offline HTML file built from the saved test run. It never calls a model.
- Pick OL04 (digital Wipro), then OL03 (its scanned twin) to show the OCR effect.
- Switch party: employee vs employer. Show a highlighted quote, its citation tags, and a "needs a person" item.
- The score uses the same formula as M7 (`Phase3_M8/demo/logic.py`, `party_score`, line 96).

**Point at:** RESULT: "17 letters from run test_k1_lite"; the rebuild is byte-identical to the shipped file.

**Live command (optional):** `.venv\Scripts\python.exe Phase3_M8\demo\build_static.py --out $env:TEMP\demo_check.html`
Writing to a temp file leaves the shipped `demo.html` untouched. Then: `.venv\Scripts\python.exe Phase3_M8\tests\test_m8.py` (7 tests, 1 skipped).

**Takeaway:** The whole pipeline ends in something a student could open and read, offline, on masked text.

**Likely questions:** why not Streamlit; is this legal advice (no, the about tab says so); what the citation tags link to.

---

## 12. Close (1 min)

**Say:**
- What works: masking checked on 27 of 27 letters, a frozen bank, quotes checked, a one-shot test.
- What limits it: 12 templates, agent labels, one model, k = 1, free tier, batched calls, scanned Wipro OCR.
- Next step: a human audit of the 60 sampled rows, and human review of the other 23 legal bases.

**Takeaway:** We built the full pipeline and reported exactly what it can and cannot show.

---

## Setup checklist (do this 15 minutes before)

- [ ] Open PowerShell in the project root: `contractsentry_phase3`.
- [ ] Activate the venv: `.venv\Scripts\Activate.ps1`.
- [ ] Set UTF-8 mode in **every** shell: `$env:PYTHONUTF8=1`.
- [ ] Do **not** set `ALLOW_TEST` or `GEMINI_API_KEY` in the presenting shell.
- [ ] Do one dry run of `verify.py` and the four test files (about 1.5 minutes in total).
- [ ] Editor tabs, in this order:
  1. `verify.py`
  2. `Phase3_M1_offer_letters/code/p3_read.py`, `letters_def.py`, `make_split.py`
  3. `Phase3_M2/code/mask.py`, `segment.py`, and `Phase3_M2/units/OL04.json`
  4. `Phase3_M3/code/inventory.py`, `build_inventory.py`
  5. `Phase3_M4/code/hierarchy.py`, `build_bank.py`, `agent_legal_summary.py`
  6. `Phase3_M5/code/prompts.py`, `backends.py`, `run_stage45.py`, `check.py`, `parsers.py`
  7. `Phase3_M5/runs/test_k1_lite/answers.json` and `run_record.json`
  8. `Phase3_M6/code/plan_agent_labelling.py`, `propagate_labels.py`, `label_agreement.py`, `finalize_labels.py`, `audit_report.py`
  9. `Phase3_M7/code/freeze.py`, `evaluate.py`, `baselines.py`, `bootstrap.py`, `metrics.py`, `scoring.py`, `rq4_human_factors.py`
  10. `Phase3_M7/reports/m7_results_test_FINAL.json`
  11. `Phase3_M8/demo/build_static.py`, `logic.py`
- [ ] `Phase3_M8/demo/demo.html` open in a browser, on OL04, employee view.
- [ ] `PHASE3_DETAILED_REPORT.md` and `VIVA_ANSWERS.md` open for questions.
- [ ] Editor font large enough for the back row; word wrap on (RESULT lines are long).
- [ ] Never open `letters/`, `text/`, any `LOCAL_ONLY` or `PRIVATE` file, or `.env` on screen.

## Backup plan if a live command fails

- **First, check UTF-8 mode.** Most failures on Windows are a missing `$env:PYTHONUTF8=1`. Set it and run again once.
- **Do not debug on stage.** If it fails twice, say "here is the saved output" and move on.
- **Saved outputs to show instead:**
  - `verify.py`: the RESULT comment at `verify.py` line 64, and the expected output pasted below.
  - Tests: counts in section 1 (M5 24, M6 10, M7 9, M8 7 with 1 skipped).
  - M5: `Phase3_M5/reports/m5_test_report.json`.
  - M6: `Phase3_M6/reports/label_agreement.json`, `Phase3_M6/reports/agent_audit/audit_report.json`.
  - M7: `Phase3_M7/reports/m7_results_test_FINAL.json`, `freeze_record.json`, `rq4_human_factors_supplement.json`.
  - Demo: the shipped `Phase3_M8/demo/demo.html` needs no build; just open it.
- **Screenshots:** before the day, take one of each: verify output, each test result, and three demo views (OL04 employee, OL03 employee, the "all questions" table). Keep them in one folder.
- **If the browser fails:** open `demo.html` in a second browser, or show the RESULT comment in `build_static.py`.

Expected `verify.py` output (run on 2026-11-22):
```
PASS  M2 all 27 letters passed the masking checks  [27 letters]
PASS  M2 totals: 2819 units, 863 headings, 158 furniture lines  [(2819, 863, 158)]
PASS  M2 masked text has no e-mail, URL, phone or honorific plus name  [[]]
PASS  M3 build runs
PASS  M3 574 unique units and 45 clusters  [574 units, 45 clusters]
PASS  M3 relevance counts (risk 21, benefit 11, information 6, administrative 6, artifact 1)
PASS  M3 cluster sizes identical to the shipped inventory
PASS  M4 bank builds and freezes  [bank 0.1: 31 questions | hash a7e27eb2ff0ea5da | warnings 32]
PASS  M4 31 questions, hash a7e27eb2ff0ea5da
PASS  M4 validator reports 0 errors

10 of 10 checks passed
```

## Never run during the talk

`evaluate.py`, `freeze.py`, `run_stage45.py`, `build_bank.py` or `build_inventory.py` in place, or anything that calls an API.
The test set is scored; re-running would break the one-shot rule.
