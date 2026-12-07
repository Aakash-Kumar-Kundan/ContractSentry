# ContractSentry Phase 3: viva answers

**How to use this document.** It answers every question from the professor's second pass on the 24-slide deck. Each answer is meant to be said aloud in 2 to 6 sentences. Each figure names its source file. Figures marked **[post-hoc]** were computed after the event from saved files, with small read-only scripts. They are *not part of the frozen evaluation*, and the Appendix shows how each was computed (A1 to A12). No model was called and nothing was re-scored. Where the files do not settle a question, you will see **[Team to answer: …]**. Fill these in yourselves and do not improvise them in the room.

Three rules for the viva:
1. Say "agreement with agent-made labels", never "accuracy".
2. Say who did the work. Claude agents made the labels, the adjudication, the 60-row audit, the hierarchy ratings, the legal pre-check of all 31 questions and the RQ4 ranking. The only human review is K.V.'s legal review of 8 questions.
3. Concede first, then give the fix.

Paths are relative to the project root. "FINAL" means `Phase3_M7/reports/m7_results_test_FINAL.json`. "Report" means `PHASE3_DETAILED_REPORT.md`.

---

## Numbers to have ready

| Figure | Value | Source |
|---|---|---|
| Corpus | 289 pages → 51 documents → 44 analysable → 27 letters (26 full letters) in 12 templates | `Phase3_M1_offer_letters/summary.json` |
| Split | dev 10 letters / 6 templates; test 17 letters / 6 templates | `Phase3_M1_offer_letters/split.json` |
| Test rows scored | 523 = 17 × 31 − 4 unreadable OL10 rows | FINAL; `Phase3_M6/labels/excluded_unreadable.json` |
| Wipro share of test rows | 275 / 523 = 52.6% | Report §4.3 |
| Main arm, exact agreement | 77.8% [63.4, 82.3] | FINAL |
| Keyword rules / TF-IDF | 60.8% [51.9, 80.7] / 49.3% [33.8, 80.7] | FINAL |
| Paired difference vs main | keyword −17.0 [−29.7, +15.1]; TF-IDF −28.5 [−47.5, +17.2] | FINAL |
| Risky-vs-not agreement / macro-F1 / values | 80.7% / 0.55 / 57.5% (73 of 127 label values) | FINAL |
| By party | employee 72.0% (321 rows); employer 87.1% (202 rows) | FINAL `main_breakdown` |
| T05 (NRI Fintech) | 38.7%; 18 of 31 answers malformed | FINAL; Report §3.5 |
| Wipro digital vs scanned | 86.5% (155 rows) vs 76.7% (120 rows) | Report §4.3 |
| JSON valid | 95.3% (25 malformed: OL16 18, OL24 7) | FINAL `rq3` |
| Quotes | 289 evidence items; 79.6% verbatim; 13 fuzzy; 46 not found | FINAL `rq3` |
| Review routing | 83 of 527 (15.75%); accepted 80.0% (440) vs flagged 94.8% (58) | FINAL `rq3` |
| Label consistency | AGENT-A vs AGENT-B 94.5%, κ = 0.898 (217 rows); agent audit 58/60, κ = 0.946 | `Phase3_M6/reports/label_agreement.json`; `reports/agent_audit/audit_report.json` |
| Label status (test) | agent 256, propagated 216, unclear 37, adjudicated 14 | `Phase3_M6/labels/gold_labels.json` |
| RQ4 ρ vs agent ranking | model weighted 0.94 employee / 0.77 employer; 0 of 54 weight changes alter ranking | FINAL `rq4` |
| Human input | K.V.: 8 questions (E07–E13, R05), 166 minutes | `Phase3_M4/legal_check/human_review_sheet.json` |
| **[post-hoc]** "always none" | 39.8% exact; 53.5% risky | A1 |
| **[post-hoc]** majority option per question (from dev labels) | 50.3% exact; 64.2% risky | A1 |
| **[post-hoc]** template mean | main 73.5%; keyword 71.2%; TF-IDF 69.0%; always-none 58.6% | A2 |
| **[post-hoc]** without T05 | pooled 80.3% (492 rows); template mean 80.5% | A2 |
| **[post-hoc]** parsed answers only | 81.7% (498 rows) | A2 |
| **[post-hoc]** sign-flip test, main vs keyword | one-sided p = 28/64 = 0.44 | A3 |
| **[post-hoc]** wrong parsed answers caught by checks | 3 of 91 | A8 |
| **[post-hoc]** not-found quotes joined with "..." | 45 of 46; all 46 answers agree with the labels | A8 |
| **[post-hoc]** rows not marked unclear/adjudicated | 83.3% (472 rows); unclear + adjudicated rows 27.5% (51 rows) | A9 |

---

## Slide 1: Title

**Q1 [clarify]** *"Test set scored 21 Nov, the deck's date. How much analysis came after the numbers existed?"*
Scoring ran once, at 19:25 on 21 Nov (`Phase3_M7/reports/.scored_once`). By file modification times, these came before it: the labels (finalised 14:46), the freeze (19:18), the agent ranking (19:17) and the agent audit sheet (19:19). These came after it: the RQ4 human-factor supplement (19:41), installing K.V.'s sheet (19:40), the Wipro scanned/digital split and the per-letter tables (Report §4.3 says they were "computed for this report"), the demo (22:09), and the report, paper and deck (last edited 22 Nov). Everything after scoring is descriptive. The freeze check matched, and `rescoring.log` does not exist, so nothing was re-scored. Treat these file times as indicative only: they are not a signed audit trail.

**Q2 [clarify]** *"Is 'party' a property of each question, or can one clause be risky for both?"*
Party belongs to the question: each bank entry has a `party` field (`Phase3_M4/bank/bank_0.1.json`). One clause can still feed both scores through different questions. In OL04, the model cites unit U037 (the six-month client restraint) for both E01 (the employee is restrained) and R01 (the employer relies on a restraint a court may not enforce). So the risk is per question, but a clause can count for both parties.

---

## Slide 2: Problem

**Q1 [clarify]** *"Are the four example clauses quoted from the corpus or invented?"*
They are labelled "Illustrative", and none is a verbatim quote. Three closely follow real Wipro clauses. The masked Wipro letters contain "liquidated damages of up to Rs. 75,000/-" for leaving within 12 months, "any other criteria specified by the Company", and a six-month bar on joining "a customer or client with whom you have interacted" (`Phase3_M2/masked/OL04.txt`). The slide changes the wording: for example, "training costs" is ours, and the letter says "liquidated damages". We found no 90-day-versus-30-day notice clause. The TCS letters have mutual 90-day notice (`OL14.txt`). We should either label the slide "adapted from real clauses" or quote them exactly.

**Q2 [challenge]** *"Why are 12 templates from one college's compilation representative?"*
We do not claim they are. The data is one NAAC/DVV compilation, restricted to IT-services and semiconductor employers (`summary.json`, `running_example.rule`). The design records the 12-template limit as accepted, to be stated (CLAUDE.md §4). The employers are large campus recruiters (Wipro, TCS, Cognizant, Capgemini), but no file measures how representative they are. The fix is more templates from other colleges' compilations. **[Team to answer: any evidence on how widely these templates are used beyond this college.]**

**Q3 [challenge]** *"What evidence shows graduates actually misread these clauses?"*
Nothing in the project files shows it. This is a motivating claim, not a finding. **[Team to answer: cite a survey or study, or drop "rarely read as a lawyer would" to a softer motivation.]**

**Q4 [extend]** *"Did you try transfer from CUAD's Non-Compete/No-Solicit categories before building a new bank?"*
Not in Phase 3. The paper argues that CUAD has no employment contracts and nothing Indian (`ieee_paper/contractsentry_ieee.tex`, Introduction). That is a reason to expect a gap, not a test of one. Phase 2 trained a TF-IDF classifier and a fine-tuned model on its own questions. Those covered 8 questions and were trained on a corpus that included this compilation, so they were not reused (`Phase3_M7/code/baselines.py`). A CUAD model mapped to E01, E02 and R01 would be a cheap extra baseline on 3 questions. **[Team to answer: whether Phase 1 or 2 ever tried CUAD transfer.]**

---

## Slide 3: Research questions

**Q1 [challenge]** *"Why keep RQ1 if it was not measured?"*
It is the reason Phase 3 exists: earlier phases found that writing the bank by hand was the bottleneck. The materials are built: a matched subset of 6 questions, a manual-drafting brief and a blind rating form (`Phase3_M4/rq1/`). It needs a human drafter and a human rater, and we had neither. The paper already says "This report covers RQ2 to RQ4". We should move RQ1 off the results slide into future work.

**Q2 [challenge]** *"RQ4 was compared with an agent's ranking, not an expert's. Is it answered?"*
No. What we can say is that the score's ranking agrees with one Claude agent's ranking (ρ = 0.94 employee, 0.77 employer, n = 6; `Phase3_M6/rq4/expert_ranking_sheet_AGENT.json`). The human sheet `expert_ranking_sheet.json` is still blank (`expert: null`). With n = 6, ρ = 0.77 is not significant either. RQ4 stays open until a person ranks the six templates.

**Q3 [clarify]** *"Which metric on slide 17 answers each half of RQ3?"*
"Is the evidence real?" is answered by 79.6% of 289 quotes found word for word in the cited unit. Next to it, as a weaker proxy, 77.8% of 315 rows cite a unit the labels also cite. "Do cheap checks catch wrong answers?" is answered by the accepted-versus-flagged split: accepted answers agree 80.0%, flagged ones 94.8%. So the answer to the second half is no (FINAL `rq3`).

---

## Slide 4: Data

**Q1 [clarify]** *"What rules took 51 documents to 27 letters? Could they bias the sample?"*
First, 7 non-letters were removed (4 e-mail notices, 2 certificates, 1 blank template), leaving 44 analysable letters. The rule "IT services or semiconductor employers" left 31. Four first-page-only letters (OL28, OL29, OL33, OL37) were dropped on 19 Nov, leaving 27 (`summary.json`, `split.json`). The sector rule removes education, logistics, medical devices and the ten one-page Hearing Plus letters, so the sample is deliberately IT-specific. Dropping first-page letters lost no template. Correction made on the slide (22 Nov): it now says "letters kept (26 full)", as `summary.json` counts. **[Team to answer: who set the page boundaries in `letters_def.py`; the file says "set by reading the first lines of every page" but not by whom.]**

**Q2 [challenge]** *"Wipro supplies 275 of 523 test rows. How do you stop one template dominating?"*
The intervals resample templates, so Wipro counts once per draw there. The 77.8% headline, though, is pooled over rows, so Wipro carries 53% of it. **[post-hoc, A2]** The template mean is 73.5% for the model and 71.2% for keyword rules. On that view the lead over keyword rules almost disappears. The template mean should be reported next to the pooled figure.

**Q3 [clarify]** *"IDs run T01–T15 but there are 12 templates. What were T02, T13, T14?"*
T02 is PlanetSpark (education), T13 is DTDC Express (logistics) and T14 is Medtronic (medical devices). All three fall outside the IT/semiconductor running example (`Phase3_M1_offer_letters/templates.json`). The IDs were assigned before that filter. T08 also groups the CBNITS letter with ten Hearing Plus letters at the 0.5 containment threshold, but only OL21 is in the running example (Report §3.1).

**Q4 [clarify]** *"T08 and T12 are scanned too. How many test letters went through OCR?"*
Six of 17: the four scanned Wipro letters (OL03, OL05, OL08, OL10; all pages OCR'd), OL21 (CBNITS, 7 of 7 pages) and OL38 (Sopra Steria, 1 of 1 page) (`manifest.json`, `ocr_pages`). That is 186 answers and 182 scored rows. The "ocr" read-mode group (78.0%) contains all six, so it is not the Wipro twin comparison.

---

## Slide 5: Masking

**Q1 [challenge]** *"What is the masker's recall on a hand-checked sample?"*
Not measured. The survival check proves that every name the masker found is gone from the text (27 of 27 passed). It cannot catch a name the masker never found, and the slide says so. `m2_summary.json` records `review_findings: {}` and no hand annotation. The fix is to hand-mark the personal data in about 5 letters and compute recall. **[Team to answer: whether anyone hand-checked any masked letter.]**

**Q2 [challenge]** *"Employer, title, salary and dates are kept. Was re-identification risk assessed before sending text to a hosted API?"*
No formal assessment is in the files. What is recorded is the decision itself. On 21 Nov the user chose the free Gemini tier, and Google's terms for that tier (read 19 Nov) allow submitted text to be used to improve its products and to be read by human reviewers, so only masked text is sent (CLAUDE.md rule 2). Two things bear on the risk. Employer, salary and joining date together could narrow a letter to a small cohort. On the other hand, the source compilation is itself public (slide 4), so the extra exposure is limited. **[Team to answer: whether any re-identification assessment or ethics sign-off was done.]**

**Q3 [clarify]** *"How did spaCy handle Indian names? Did it wrongly mask clause text?"*
`en_core_web_md` recognises Indian names less reliably (`m2_summary.json`, known limitations). That is why names are first seeded from fixed positions such as "Dear X" and the line after "To,", then swept through the whole letter, with a fuzzy sweep for OCR damage. Wrong masking did happen and was fixed: the first date-of-birth rule ate "at the t" of a retirement clause in OL21 and OL36 (fixed in v3). The table label "Designation" is still masked as a name in OL14, OL30 and OL31, which is harmless. Amounts are checked as unchanged, and a check flags any placeholder glued to a word, but over-masking was never measured systematically.

---

## Slide 6: Segmentation

**Q1 [clarify]** *"Was segmentation checked against a hand-segmented letter?"*
No. The checks we have are coverage (the lowest letter keeps 96.5% of its text), 132 units without a heading, and the known faults: some signature lines and numbered sentences are taken for headings, and table row labels can be missed (`m2_summary.json`). Hand-segmenting two letters and measuring boundary F1 would fix this.

**Q2 [challenge]** *"U036 is headed 'Non-Compete' but is about providing services. Can headings prime the model wrongly?"*
Yes, they can, and we cannot measure it, because the no-headings ablation was coded but never run (Report §3.5). In this case the model cited U037, the real post-employment clause, not U036, for OL04 E01 (`Phase3_M5/runs/test_k1_lite/answers.json`). One example does not settle it. The ablation costs 17 calls.

**Q3 [clarify]** *"Can joining broken lines on OCR text merge two clauses?"*
Yes, in principle. The reader joins a line to the next one when the next line starts in lower case, or when the previous line reaches 80% of the typical line length (Report §3.1). Segmentation then splits only at detected headings and at sentence ends in pieces over 900 characters. A clause that starts without a heading or number can therefore merge with the one before it. This was not measured.

---

## Slide 7: Clause inventory

**Q1 [clarify]** *"Who merged 45 clusters into 13 types, how, and why 45 clusters and 80 dimensions?"*
Claude did it on 19 Nov, by reading each cluster's top terms, headings and nearest units. The file says "not yet confirmed by a team member" (`Phase3_M3/cluster_names.json`). k = 45 came from a silhouette scan over k = 20 to 60, but the silhouette values were not saved, so the choice cannot be shown (Report §3.3). The 80 SVD dimensions are fixed in `inventory.py`, and no rationale is recorded. Both choices are weak points.

**Q2 [challenge]** *"Bank coverage rests on unconfirmed Claude cluster names. What did a person check?"*
Nothing: no person checked the names. Two indirect checks exist. The M1 keyword rules land mostly in the clusters named for them (for example, notice period 1.0 and non-solicit 0.92; `inventory.json`). And all 31 questions turned out to vary across test templates, so each question did find clause text. The thin types (non-compete in one development template, bond in 3 units) were drafted from Phase 2 research, not discovered (`Phase3_M3/summary.json`).

**Q3 [challenge]** *"What share of test units falls outside all 13 types?"*
Not measured. The inventory uses development letters only, by design, so test units were never assigned to clusters. `summary.json` names this blind spot: clause types found only in test templates cannot appear. The fix is to project test units into the development TF-IDF/SVD space, assign each to its nearest cluster, and count those landing in no risk cluster. Alternatively, labellers could flag "clause not covered by any question".

---

## Slide 8: Question bank

**Q1 [challenge]** *"Employer questions treat silence as the risk, and the model is told to pick 'none' when silent. How much of the 87.1% employer score is defaulting to 'none'?"*
Very little, on this evidence. **[post-hoc, A5]** Answering "none" to every employer row agrees only 41.1% of the time. The model said "none" on 42.1% of employer rows, close to the labels' 41.1%. The employer lead comes from the 8 absent-mode questions: the model agrees 93.4% on those 136 rows, but only 74.2% on the 66 employer rows of normal "present" questions, close to the employee 72.0%. Absent-mode questions ask whether a clause exists at all, which is an easier task than judging a clause's wording.

**Q2 [clarify]** *"Are 2019–2022 letters judged under today's labour codes?"*
Yes, for the legal basis and L. Every question records `law_as_of` 20 Nov 2026, with predecessors noted (`bank_0.1.json`). Five questions carry a real predecessor note: E04, R04 and R06 (Industrial Relations Code replacing the old Acts), E07 (Payment of Wages Act 1936) and E17 (SPDI Rules until DPDP starts). The options describe the letter's wording, not the law, so the labels and the RQ2 agreement figures do not depend on which law applies. The scores do, through L.

**Q3 [clarify]** *"Who set S and E per question, and how reliably?"*
Three role-played Claude raters (HR, lawyer, compliance) on 20 Nov. Consensus is the most frequent value, with ties going to the higher value (`Phase3_M4/ratings/hierarchy_ratings.json`). Their agreement was κ = 0.74 for severity and 0.96 for binds-after-exit. A second blind round with Claude Sonnet, Opus and Haiku gave 0.67 and 0.91, and would raise 7 weights; it was not applied. Both files say raters from one model family are "not evidence of reliability". No person rated S or E.

**Q4 [clarify]** *"Was the risky option hidden from the labelling agents too?"*
Yes, in what they were given. The label sheets show only each option's key and text, with no `risky` field (checked in `Phase3_M6/sheets/AGENT-A/*.json`). The protocol also bars the agents from the bank's hierarchy scores. Question titles such as "Uncapped liability or indemnity" do signal which way the risk runs, though.

---

## Slide 9: Pipeline

**Q1 ★ [challenge]** *"With no no-bank ablation, what evidence shows 'the bank does the specialising'?"*
None directly. The no_bank arm is coded (`--ablation no_bank`), but it was never run (Report §3.5). Our comparison against keyword rules uses the same bank, so it tests the reader, not the bank. The honest wording is "the bank defines the task the model is asked to do", not "the bank does the specialising". The fix is the no_bank run (17 calls), scored on risky agreement only. It cannot be right on the 8 absent-mode questions by construction, and since the test set is already scored, it would have to be reported as post-hoc.

**Q2 [clarify]** *"Who reviewed the 58 flagged answers, and did it change any score?"*
Nobody, and no score changed. `Phase3_M5/runs/test_k1_lite/review_queue.json` holds 83 answers (the 58 parsed ones plus the 25 malformed ones), and none has a decision field. Stage 7, "failed checks go to a person", was designed but not carried out. Scores use the answers as the model gave them.

**Q3 [extend]** *"Why not re-prompt automatically on malformed JSON?"*
The free tier allowed 20 requests per model per day, and failed and retried calls counted against that limit (findings log). Each reply was valid JSON as a whole. The faults were inside it: `values` came as an object instead of a list, or `evidence` was not a list (Report §3.5). A tolerant parser would recover most of these without any new call. Adding it now would be a post-freeze change and would have to be reported as post-hoc.

---

## Slide 10: Scoring

**Q1 [clarify]** *"Why add S and E rather than multiply?"*
The files state the rule, w = (S + E)/4, but not why it is additive (`hierarchy.py`; CLAUDE.md §4). One mathematical point does hold: with E ∈ {0, 1}, multiplying would give weight 0 to every question that does not bind after exit, which is most of the bank. **[Team to answer: the design rationale for the additive rule.]** In this test set the weights changed no ranking anyway (slide 18).

**Q2 [challenge]** *"Why does a void clause keep L = 0.4 rather than 0? What does 'upheld' mean for a missing clause?"*
The bank's stated reason for E01 is: "A post-employment restraint is likely unenforceable, so the practical exposure is lower than the text suggests, but the clause can still deter job changes" (`bank_0.1.json`, E01 `legal.effect`). So 0.4 encodes a chilling effect on a graduate who does not know Section 27. The number 0.4 itself is a judgement made by an agent and not reviewed by a person. For the 8 absent-mode questions, L is 1.0 and "upheld" has no real meaning. We concede that L is poorly defined there. There is also an inconsistency an agent found: R01 has L = 0.8 for the same restraint that E01 rates at 0.4 (findings log).

**Q3 [clarify]** *"The 'unweighted' score keeps L. Is that the intended comparison?"*
Yes. RQ4 asks whether the weights matter, so only w is set to 1 (`scoring.py`). **[post-hoc, A11]** Removing L as well does not change the model's ranking: ρ stays at 0.94 for the employee and 0.77 for the employer.

---

## Slide 11: One call for all questions

**Q1 [challenge]** *"Why not 2–3 schema-constrained calls? One call caused 25 unusable answers and the T05 collapse."*
That is a fair criticism. The choice was driven by quota: 2 or 3 calls for each of 17 letters is 34 to 51 calls, against 20 per day (findings log). A schema was tried, but the API rejected the 31-question schema with "too many states". Smaller schemas covering 10 to 16 questions each might pass; that was never tested. A schema would most likely have prevented the T05 format failure. This is our first engineering fix.

**Q2 [challenge]** *"How do you know earlier answers did not bias later ones?"*
We do not know. The prompt says "Answer every question independently, as if it were the only one" (`prompts.py`), but the comparison with one-question calls was never run, for quota reasons (CLAUDE.md §4). We state it as a limitation. The fix is to run single-question mode on a few letters and compare the answers.

**Q3 [clarify]** *"Does a repeat call give the same output?"*
Not tested for the evaluated model: k = 1. Temperature 0 with a hosted model does not guarantee identical output. The only repeat data is the pilot, on a different model (`gemini-3.7-flash`, k = 3, T = 0.7), where 7 of 8 answers were unanimous (`Phase3_M5/reports/m5_dev_report.json`). That is background only. The k = 3 arm was planned but not run.

---

## Slide 12: Checks

**Q1 [clarify]** *"No quote at level 3 (other unit): none, or were levels merged?"*
There were truly none. `quote_in_other_unit` is 0 in FINAL. **[post-hoc, A8]** Re-running the quote checker on the saved quotes reproduces the counts: exact 216, normalised 14, fuzzy 13, not found 46. So levels 1, 2, 4 and 5 all occur, and level 3 just did not. The level exists and is unit-tested (`test_other_unit_and_missing`).

**Q2 [challenge]** *"Does fuzzy 90 fail correct quotes on garbled scans?"*
Not more often in this run. **[post-hoc, A8]** Not-found quotes were 27 of 155 evidence items in digital letters (17.4%) and 19 of 134 in OCR letters (14.2%). 45 of the 46 misses are quotes joined with "...", which is not OCR damage. One caveat runs the other way: the model is told not to quote garbled text, so in the scanned letter OL10 it answered "none" for E01, E02 and R01, where the labels say the clauses are present (`answers.json`; `gold_labels.json`).

**Q3 [clarify]** *"Test coverage for lac, crore, per-month amounts and the TCS backtick?"*
The tests cover "Rs.3 lacs", "3.5 lakhs", "2 crore", Indian grouping (3,36,877 and 20,00,000), amounts in words, and the backtick both as an amount and in quote matching (`Phase3_M5/tests/test_m5.py`, `test_money`, `test_exact_and_rupee_sign`). Per-month amounts have no test, and the parser has no per-month conversion: it returns the number and ignores the period.

**Q4 [clarify]** *"How many answers failed on the consistency rule alone?"*
Zero. The only consistency rule coded is for E04, and no answer failed it. **[post-hoc, A8]** The failure list in `answers.json` contains only quote, value and evidence failures.

---

## Slide 13: Labels

**Q1 ★ [challenge]** *"Every reference point is from Claude agents. What stands for ground truth, and how should 77.8% be read?"*
Nothing stands for ground truth. Read 77.8% as "Gemini Flash-Lite agrees with labels that Claude agents wrote under a written protocol in 77.8% of rows". Two things make it more than self-agreement: the two systems come from different model families, and the labellers never saw the model's answers, working from masked text with a written guide. But the agent audit (58/60) and the AGENT-A/B κ (0.90) measure consistency within one model family, not correctness, and shared LLM habits could bias both sides the same way. The 60-row human audit, about 2 to 3 hours of work, is what would turn this into an accuracy estimate.

**Q2 [challenge]** *"40% of rows were propagated. Was any propagated row checked independently?"*
Not by a second labeller: AGENT-B labelled only the 7 reference letters. Propagation copied a row only when every evidence unit matched exactly or at fuzzy ratio ≥ 90, and sent 103 rows back for hand labelling (`propagation_report.json`). **[post-hoc, A9]** The agent audit happened to include 13 propagated rows, and 12 agreed. The one disagreement was OL30 E15. Propagation also caused the Wipro E08/E16 inconsistency (slide 16).

**Q3 [clarify]** *"Label distributions behind κ = 0.90? How was the 60-row sample stratified?"*
**[post-hoc, A9]** On the 217 rows, before adjudication: AGENT-A gave N 129, A 63, B 25, and AGENT-B gave N 130, A 66, B 21. Observed agreement is 94.5% and chance agreement 0.456, which reproduces κ = 0.898. About 60% of rows are "not addressed", and κ corrects for that. Per question, κ was low on E08 (0.22) and on E16 and E19 (0.56) (`label_agreement.json`). The audit sample has 30 rows where the labels gave a real answer and 30 "not addressed" rows, drawn round-robin over templates with seed 2026 (`audit_sample.py`). It covers T01 8, T03 11, T05 9, T08 11, T09 11 and T12 10 rows.

**Q4 [clarify]** *"Did anything learned in labelling feed back into the pipeline before the freeze?"*
The bank was frozen on 20 Nov, before labelling, and was not changed. The labels were finalised at 14:46 on 21 Nov and the freeze came at 19:18 (file times), so the labels could have been seen. The prompt hash changed between the pilot (13:42) and the 18:49 format check. One known cause is the `SYSTEM_NO_BANK` text added after the pilot, which the hash covers; other prompt edits are not itemised (Report §3.5). No development evaluation file exists. **[Team to answer: confirm that no one used the labels when editing the prompt or checks.]**

---

## Slide 14: Freeze

**Q1 [challenge]** *"With no development pass, is this an evaluation or a smoke test?"*
It is a held-out evaluation of an untuned configuration. The pipeline was frozen and hashed, the test templates were disjoint, the test set was scored once with baselines, and a freeze check matched. It is weaker than planned: nothing was tuned, and there is no development estimate to compare against, so we cannot say how much tuning would help. "Smoke test" is too harsh, but "untuned" must be said every time, as slide 14 does.

**Q2 [clarify]** *"Was the exact model version recorded? Aliases can change."*
Partly. All 17 raw calls report `model_version: gemini-3.5-flash-lite` (Report §8.3). That is the served name, not a dated snapshot. We saw aliasing ourselves: `gemini-3.5-flash` was served by `gemini-3.6-flash` (findings log). So an exact rerun later is not guaranteed. A side note: adding code comments on 22 Nov changed `code_hash` to `6b5d32e6c067`, although the code's syntax tree is unchanged (`docs/findings_local.md`).

**Q3 [extend]** *"Would a labelled post-hoc development run help?"*
Yes. The 10 development letters already have 310 agent labels, and combined mode with k = 1 needs only 10 calls. It would give a development figure to set against the test figure, and a base for tuning version 0.2. It cannot change the test result, and it must be labelled post-hoc.

---

## Slide 15: RQ2

**Q1 ★ [challenge]** *"Where is the trivial baseline (majority class, 'always none')?"*
It was missing from the deck. **[post-hoc, A1]** Answering "none" to every question gives 39.8% exact agreement and 53.5% risky agreement. The majority option per question, taken from the development labels, gives 50.3% exact and 64.2% risky. Even a fixed answer per question chosen from the test labels themselves, which is a ceiling and not a baseline, reaches only 65.6%. The model's 77.8% is above all of these. On the template mean, "always none" scores 58.6% against the model's 73.5%, and it beats the model on T01 and T05.

**Q2 ★ [challenge]** *"Pooled 77.8% vs a template mean of about 73.5%. Which is right when the template is the unit?"*
When the template is the unit, the template mean is the more faithful summary. Pooling lets Wipro carry 53% of the weight. **[post-hoc, A2]** Template means: model 73.5%, keyword rules 71.2%, TF-IDF 69.0%, always-none 58.6%. The lead over keyword rules falls from +17.0 points pooled to +2.3 points. Per template, the model wins on T03, T08 and T12, roughly ties T09, and loses on T01 and T05. We should report both figures, and say that the case for beating keyword rules rests mainly on Wipro.

**Q3 [challenge]** *"Six templates allow only 462 distinct bootstrap resamples. Why not a permutation test?"*
Correct: there are C(11, 6) = 462 distinct multisets. **[post-hoc, A3]** An exact paired sign-flip test over the 6 per-template differences (64 sign patterns, one-sided, on the template mean) gives p = 0.44 against keyword rules, 0.31 against TF-IDF, 0.19 against always-none and 0.016 against the development majority. With six templates, 1/64 = 0.016 is the smallest p-value possible. So it confirms the deck: the lead over the trained baselines is not established.

**Q4 [clarify]** *"Both baselines top out at exactly 80.7%. Coincidence? What is the denominator for the 57.5% value score?"*
It is a coincidence of the bootstrap. **[post-hoc, A4]** 80.65% is 25/31. For both baselines, the 97.5th-percentile draw is made only of 31-row templates, with no Wipro, for example {T01, T01, T05, T12, T12, T12}. Both baselines score 90.3% on T05 and 71.0% on T12, and 335 of the 1,000 draws contain no Wipro. It is unrelated to the model's 80.69% risky agreement, which is a different metric that rounds to the same figure. The value score is 73 matches out of 127 non-null label values (FINAL `values_in_gold`). The baselines extract no values.

---

## Slide 16: By template

**Q1 [challenge]** *"Scanned Wipro letters also have noisier labels (90 relabelled rows). How do you separate input noise from label noise?"*
We cannot fully separate them. **[post-hoc, A10]** On 5 questions the scanned and digital Wipro labels differ: E05, E08, E12, E14 and E16. Leaving those out, digital letters agree 90.8% (130 rows) and scanned letters 88.0% (100 rows). The gap shrinks from 9.8 to 2.8 points. Scanned rows marked `unclear` (20 rows) agree only 25%. So most of the gap sits where the labels differ. That difference could be label noise, or real differences caused by garbled text. A person labelling those rows from the PDFs would settle it.

**Q2 [challenge]** *"Without T05 the headline is about 80.3%. Why not report both?"*
We should. **[post-hoc, A2]** Without T05, pooled agreement is 80.3% (492 rows) and the template mean is 80.5%. Counting only parsed answers gives 81.7% (498 rows). T05 is a format failure: 18 of 31 answers were malformed and scored as wrong. Both figures belong on the slide, with the malformed count beside them.

**Q3 [clarify]** *"Is the employer/employee gap caused by defaulting to 'none'?"*
No. See slide 8, Q1. **[post-hoc, A5]** Always-none gets only 41.1% on employer rows. The gap comes from absent-mode questions (93.4%). Employer questions about clause wording score 74.2%, close to the employee side's 72.0%.

---

## Slide 17: RQ3

**Q1 ★ [challenge]** *"The checks flagged 3 of 91 wrong parsed answers (about 3% recall). Is the review stage worth anything? Why are the 25 malformed answers left out?"*
The figure is right. **[post-hoc, A8]** Of 498 parsed answers, 91 disagree with the labels, and the checks flagged 3 of them (3.3%). The 25 malformed answers were all routed to review ("no valid run"). They are left out of the split because they have no option to compare. Counting them, 28 of 116 disagreements were flagged (24%), but those are format failures any parser catches. As built, the review stage catches format faults and joined-up quotes, not wrong readings. The designed confidence signal was agreement across k = 3 runs, and it was never run.

**Q2 [clarify]** *"How many risky answers had no quote at all?"*
**[post-hoc, A8]** None of the answers that rest on clause text: all 155 risky answers to "present" questions cite at least one quote. The other 59 risky answers are on absent-mode questions, where the risk is silence and no quote is possible. Of all 287 answers other than "none", one has no evidence (OL38 R01, flagged `evidence_missing`).

**Q3 [challenge]** *"Why 315 rows, and what counts as 'also cites'?"*
315 rows have at least one label evidence unit and an evidence list in the model's answer. That includes 10 malformed answers that kept a list, and 43 rows where the list is empty. **[post-hoc, A8: reproduced 315 and 77.8%]** "Also cites" means at least one cited unit ID is among the label's evidence units (`metrics.evidence_overlap`). It is a unit-level overlap. It does not show that the quote supports the answer, and the FINAL file says so.

**Q4 [extend]** *"Would an entailment check catch wrong answers?"*
Some, probably, but it was not tested. Many errors have the right quote and a debatable option. In OL26 E12, "clearing the required training assessments" fits both "no stated standard" and "objective criteria". An entailment model cannot fix a question that is itself ambiguous. It could be tried post-hoc on the saved answers with a local NLI model, with no API calls.

---

## Slide 18: RQ4

**Q1 ★ [challenge]** *"Is T05's employee score of 0 an artefact of malformed answers treated as 'none'? If so, every ρ includes it."*
The premise needs correcting. Malformed answers are not treated as "none": `scoring.py` skips any row with no answer, removing it from both numerator and denominator. **[post-hoc, A6]** T05's employee score is computed on the 6 parsed employee answers, all of them not risky, and the label-based score is also 0, because the labels mark none of OL16's 19 employee questions as risky; the agent ranking puts T05 last as well. **[post-hoc, A6]** Without T05 (n = 5), ρ is 0.90 for the employee and 0.60 for the employer on the model's weighted scores. The malformed rows do distort T05's *employer* score: 89.5 computed on 7 of 12 questions, against 61.3 from the labels.

**Q2 [challenge]** *"On reference labels weighting changes ρ. Which claim stands?"*
The claim that stands is the narrow one: on the model's answers, the weights changed no ranking, in 0 of 54 one-step variations (FINAL `rq4`). On the labels, weighting moved ρ in opposite directions: employee 0.94 → 0.77 (worse), employer 0.85 → 1.00 (better). So there is no consistent evidence that weighting brings the ranking closer to the reference. The reference is an agent, and n = 6. RQ4's weighting question is unresolved.

**Q3 [clarify]** *"0.85 is impossible for six untied ranks. How were ties handled? How were the 54 weight changes counted?"*
Ties get average ranks (`scoring.spearman`). **[post-hoc, A11]** The label-based unweighted employer scores have two ties, T01 = T05 = 58.33 and T09 = T12 = 50.00, which gives ρ = 0.853. The agent's ranking has no ties, because its sheet forbids them. The count is 54 = 33 + 21. Each question's weight moves ±0.25 unless that would leave [0.25, 1.0]. The employee side has 4 questions at 1.0 and 1 at 0.25, so 38 − 5 = 33. The employer side has 2 at 1.0 and 1 at 0.25, so 24 − 3 = 21.

**Q4 [challenge]** *"Identical weighted and unweighted ρ. Do the weights add nothing?"*
For ranking these six templates, yes. **[post-hoc, A11]** Dropping L as well leaves the model's ranking unchanged. The ranking is driven by which questions come out risky, and the templates are far apart: Wipro scores 62.4 for the employee, every other template 44.4 or less. The weights still change the score levels, for example OL04 at 58.0 weighted against 57.4 unweighted (Report §9.1). This is not evidence that weights are useless in general, only that six well-separated templates leave them no room to act.

---

## Slide 19: Worked example

**Q1 [clarify]** *"Show the arithmetic from 13/19 risky answers to 58."*
All 19 employee questions are answered for OL04. Σw = 12.5. The 13 risky ones contribute w × L as follows: E01 1.0×0.4, E02 0.75×0.6, E03 1.0×0.8, E05 0.75, E06 0.5, E07 1.0×0.7, E09 0.75, E11 0.5, E13 0.5, E15 0.5, E16 0.5×0.8, E17 0.75×0.8, E18 0.5×0.8. These sum to 7.25. R = 100 × 7.25 / 12.5 = 58.0 (**[post-hoc, A7]**, from `answers.json` and `bank_0.1.json`). So 13 of 19 risky answers does not mean 68%: the weights and L lower it.

**Q2 [challenge]** *"Is E01 right for a clause about clients? Are the 1980 and 2006 cases enough without later High Court decisions?"*
It is arguable. The labelling agent itself marked OL04 E01 as `unclear` (`gold_labels.json`). The clause bars joining a client for six months after leaving, which restrains employment after exit, but it is narrower than a full non-compete. The model also answered E02 (non-solicitation) as risky. The legal library holds only Supreme Court cases (Golikari 1967, Krishan Murgai 1980, Percept 2006). An agent noted that the Krishan Murgai majority "expressly did not decide s.27" (findings log). E01's basis has no human review. **[Team to answer: later High Court decisions on client non-hire or non-compete clauses, if any are to be cited.]**

**Q3 [clarify]** *"Was the example cherry-picked? Show a typical wrong answer."*
The files do not say why OL04 was chosen. It is one of the best letters (90.3%, digital) (Report §4.3). **[Team to answer: why OL04 was picked.]** A typical error is OL26 E12. Unit U005 reads "On successful completion of the probation period, clearing the required training assessments…". The model chose B (stated objective criteria), and the label is A (no standard stated). Both readings are defensible. E12 has the lowest F1 (0.11; FINAL) and, **[post-hoc, A9]**, the most disagreements (12).

---

## Slide 20: Errors

**Q1 [challenge]** *"Who judged the 46 quotes to be 'paraphrases of correct readings'?"*
No one, on record, and the word "paraphrase" is wrong. **[post-hoc, A8]** 45 of the 46 not-found quotes join two real passages with "...", so they are stitched fragments, not paraphrases. All 46 answers agree with the labels on the option. Their best fuzzy match to the cited unit is between 68 and 88. The slide should say "quotes joined with '...'". The fix is easy: split on the ellipsis and check each fragment verbatim.

**Q2 [clarify]** *"Should the ambiguous questions be reported separately?"*
Yes. **[post-hoc, A9]** On the 472 rows the labellers did not mark `unclear` or `adjudicated`, the model agrees 83.3%, keyword rules 62.7% and TF-IDF 51.9%. On the 51 unclear or adjudicated rows, the model agrees 27.5%. Errors cluster on E12, E18, R06, E08 and E16.

**Q3 [extend]** *"Does accepting paraphrase weaken RQ3's 'evidence is real'?"*
Accepting it silently would. Since 45 of the 46 misses are stitched fragments, the better fix keeps the standard strict: verify each fragment word for word. Slide 20 now says exactly that (corrected 22 Nov).

---

## Slide 21: Demo

**Q1 [challenge]** *"At about 78% agreement, what stops users treating it as legal advice? Any user testing?"*
Only wording and design. The page says it is a research measure, not legal advice, and each card shows "what needs a person's check" (Report §9.1). No user testing is recorded in the files. **[Team to answer: whether any informal user testing was done.]** The fix is to show the per-question agreement figures, mark the ambiguous questions, and run a small user study before anyone outside the course sees it.

**Q2 [clarify]** *"Which citations go to official sites, and which only to Indian Kanoon?"*
These link to official sites: India Code for the Contract Act, the Code on Wages, the Arbitration Act, the Karnataka Shops Act and the IR Code, and the Supreme Court site for Krishan Murgai. Golikari and Percept D'Mark link only to Indian Kanoon (`Phase3_M4/sources/legal_library.json`; host list in A12). Indian Kanoon is not an official site, though the code's `OFFICIAL` list includes it (`build_static.py`). We concede the wording; the IK badge at least tells users which source it is. The DPDP Act, the Copyright Act and the labour-code commencement notices have no official link and show as plain text. India Code links timed out when checked on 21 Nov.

**Q3 [extend]** *"Could the demo show uncertainty or check status per note?"*
Check status is shown already: review reasons appear on each card. Uncertainty is not, because with k = 1 there is no run-to-run agreement to show. Two cheap additions: each question's test agreement or F1, and a marker on the 8 questions the adjudicator found ambiguous.

---

## Slide 22: Who did what

**Q1 [challenge]** *"What intellectual work can each member defend?"*
The files attribute decisions to "the user" and the code to Claude Code, directed by the team. They do not split work by member. **[Team to answer: for each of Khushi V, Mehak, Akash and Sairaj Bhise, the decisions they made and the parts they can explain in detail, e.g. split design, bank design, weight rule, evaluation design, demo.]** Be ready for follow-ups on the template split, the weight rule and the bootstrap.

**Q2 ★ [challenge]** *"Is reviewer 'K.V.' team member Khushi V? Qualifications? Independence?"*
The files identify the reviewer only as "K.V.", with 8 questions reviewed (E07–E13, R05) and 166 minutes recorded (`human_review_sheet.json`). **[Team to answer: who K.V. is; whether K.V. is a team member; K.V.'s legal qualifications or training; and whether K.V. saw model outputs or scores before reviewing.]** If K.V. is on the team, say plainly that the review is not independent.

**Q3 [clarify]** *"Why were the human audit and expert ranking skipped, when they were the only label checks?"*
The files record only that the user skipped them on 21 Nov (findings log; CLAUDE.md §7). No reason is given. **[Team to answer: the reason.]** Whatever the reason, the consequence stands: no figure in the project is checked against a person. The audit was estimated at 2 to 3 hours of one person's time (Report §5).

---

## Slide 23: Limitations

**Q1 [challenge]** *"How many questions would change their risky option under the pre-2025 Acts?"*
Not counted in the files. The options describe the letter's wording, not the law, so on our reading no risky option changes. What changes is the legal basis and L. Five questions carry a real predecessor note (E04, E07, R04, R06, E17), and R12 relies on the DPDP Act, which is not yet in force (`bank_0.1.json`). **[Team to answer: confirm with K.V. that no option or risky flag depends on which Act applies.]**

**Q2 [clarify]** *"Square 'no human-verified figure' with the human review."*
Both are true. No result is measured against human-made labels, so no agreement figure is human-verified. The only human input is K.V.'s legal review of 8 questions. It changed L on 7 of them, it was used only in the RQ4 supplement, and it changed no ranking (`rq4_human_factors_supplement.json`). It checks legal bases, not labels.

**Q3 [extend]** *"Which one missing experiment matters most?"*
The 60-row human audit of the labels. Every figure for RQ2, RQ3 and RQ4 rests on agent labels, the sample and sheet are ready (`Phase3_M6/audit/audit_sheet.json`), and it takes about 2 to 3 hours. Second is the no_bank ablation, which tests the central claim of slide 9.

---

## Slide 24: Conclusion

**Q1 [challenge]** *"Is 'answers a reader can verify' supported, given 20% of quotes are not verbatim and the checks catch about 3% of wrong answers?"*
Only in the narrow sense. 79.6% of quotes are verbatim (FINAL). **[post-hoc, A8]** Every risky answer based on clause text carries a quote (155 of 155), and 45 of the 46 misses are stitched fragments. So a reader can check the words. A matching quote does not make the answer right, though: the checks caught 3 of 91 wrong parsed answers. The sentence should read "answers come with quotes a reader can check", not "answers a reader can verify".

**Q2 [challenge]** *"Isn't the bank's wording as big a cause of errors as text quality and parsing?"*
Yes, and the conclusion should say so. **[post-hoc, A12]** Of the 116 disagreements, 25 are format failures, 34 fall on rows the labellers marked unclear or adjudicated, and 57 are other errors, 16 of them on OCR letters. Ambiguous wording accounts for more errors than OCR does. Bank 0.2 belongs in "what comes next", and slide 20 already lists the candidates.

**Q3 [extend]** *"How many templates would be needed to detect a 17-point gap?"*
**[post-hoc, A12; rough, normal approximation]** The per-template difference between the model and keyword rules has a standard deviation of about 30 points with T05, and 16 without. For a paired test at α = 0.05 (two-sided) with 80% power, n ≈ (2.8 σ / Δ)². For Δ = 17 that gives about 24 test templates if T05-like failures recur, and about 7 if they do not. But the template-mean gap we observed is only 2.3 points, and detecting that would need over a thousand templates (about 1,350). The 17 points is mostly Wipro.

---

## The professor's five overall concerns

**1. No independent ground truth.**
We agree. Every result is agreement with labels written by Claude agents. The audit and the second labeller measure consistency within one model family. The human audit and expert ranking were skipped. The mitigations are real but partial: the model and the labellers are different families, the labellers were blind to model output, and the protocol is written down. The fix is a 60-row human audit (sheet ready, 2 to 3 hours) and a human ranking of six templates. Until then, read 77.8% as agreement, not accuracy.

**2. Missing floors and controls.**
We concede the gaps and have now added the floors post-hoc. **[post-hoc, A1–A3]** Always-none scores 39.8% and the development majority 50.3%; the model's 77.8% clears both. On template means the lead over keyword rules is only 2.3 points, and an exact sign-flip test gives p = 0.44. The no-bank ablation and repeated runs were not done, so "the bank does the specialising" and run-to-run stability are unsupported. **[post-hoc, A5]** The employer lead is not an artefact of defaulting: always-none scores 41% on employer rows. It comes from the easier absent-mode questions. T05 is a format failure, and its employee score of 0 matches the labels. Fixes: no_bank and k = 3 runs, reported as post-hoc.

**3. Six templates, with Wipro at 53% of rows.**
We agree this is the binding limit. The intervals resample templates, but the headline is pooled. **[post-hoc, A2, A12]** We will report the template mean (73.5%) and the figure without T05 (80.3%) beside the pooled 77.8%. Detecting a 17-point gap needs roughly 7 to 24 test templates, so the fix is more templates from other sources, not more letters from Wipro.

**4. The checks barely work.**
We agree for wrong readings. **[post-hoc, A8]** 3 of 91 wrong parsed answers were flagged. The checks do two things well: they catch malformed output, and they confirm that quotes exist. **[post-hoc, A8]** 45 of the 46 failed quotes are fragments joined with "...", which a simple fragment check would handle. To catch wrong readings, the planned agreement across k = 3 runs, an entailment test, or flags on ambiguous questions are needed. None was run. Nobody reviewed the 83 flagged answers.

**5. Legal validity.**
We agree on all three points. Letters from 2019 to 2022 are scored under law as of 20 Nov 2026. This affects the legal basis and L for about 5 questions, not the options. L = 0.4 for a void restraint is an agent judgement encoding a chilling effect, it is not justified by evidence, and L is poorly defined for absent-mode questions. R01 (0.8) and E01 (0.4) also disagree for the same restraint. 23 of 31 bases have no human review, and K.V.'s 8 reviews are not in bank 0.1. The fix is human review of every basis and a bank 0.2 with consistent L.

---

## Appendix: post-hoc computations

**Every figure in this appendix is post-hoc, computed from saved files, and not part of the frozen evaluation.** No API was called. `evaluate.py`, `freeze.py` and `run_stage45.py` were not run, and nothing in the project was modified. The scripts were run outside the project folder with `PYTHONUTF8=1` and the project's `.venv` Python. They import only the read-only helpers in `Phase3_M7/code` (`common.py`, `baselines.py`, `scoring.py`, `bootstrap.py`) and `Phase3_M5/code/check.py`.

**Validation.** Re-computing the two baselines with the project's own `baselines.rules_baseline` and `baselines.tfidf_baseline` reproduces FINAL exactly: keyword 60.80% and TF-IDF 49.33%. The main arm reproduces 77.82%, the per-template figures, κ = 0.898 and the 315-row overlap of 77.78%. This supports the join used below.

### A0. Common setup

```python
ctx = C.load(ROOT); Q = ctx["Q"]                                  # Phase3_M7/code/common.py
gold = json.load(open("Phase3_M6/labels/gold_labels.json"))
test = [g for g in gold if g["set"] == "test"]; dev = [g for g in gold if g["set"] == "development"]   # 523 / 310 rows
ans  = {(a["letter"], a["qid"]): a for a in json.load(open("Phase3_M5/runs/test_k1_lite/answers.json"))}
main = {k: v.get("option") for k, v in ans.items()}               # malformed answers have option None = wrong
acc  = lambda arm, rows: sum(arm.get((g["letter"], g["qid"])) == g["option"] for g in rows) / len(rows)
```

### A1. Trivial baselines

```python
always_none  = {(g["letter"], g["qid"]): Q[g["qid"]]["none_key"] for g in test}
devmaj       = {q: Counter(g["option"] for g in dev  if g["qid"] == q).most_common(1)[0][0] for q in Q}
testmaj      = {q: Counter(g["option"] for g in test if g["qid"] == q).most_common(1)[0][0] for q in Q}  # uses test labels: a ceiling
```

| Arm | Exact (pooled) | Risky agreement |
|---|---|---|
| main | 77.8% | 80.7% |
| always "none" | 39.8% | 53.5% |
| majority option per question, from dev labels | 50.3% | 64.2% |
| fixed answer per question from test labels (ceiling, not a baseline) | 65.6% | 74.0% |

Test label distribution: A 243, N 208, B 72; "none" is 39.8% of rows.

### A2. Template mean, without T05, parsed only

Per-template exact agreement (T01, T03, T05, T08, T09, T12):

| Arm | T01 | T03 | T05 | T08 | T09 | T12 | Template mean | Mean without T05 | Pooled without T05 |
|---|---|---|---|---|---|---|---|---|---|
| main | 83.9 | 82.2 | 38.7 | 71.0 | 75.0 | 90.3 | **73.5** | 80.5 | **80.3** (492 rows) |
| keyword | 90.3 | 48.4 | 90.3 | 54.8 | 72.6 | 71.0 | 71.2 | 67.4 | 58.9 |
| TF-IDF | 83.9 | 25.5 | 90.3 | 71.0 | 72.6 | 71.0 | 69.0 | 64.8 | 46.8 |
| always none | 90.3 | 14.2 | 87.1 | 19.4 | 69.4 | 71.0 | 58.6 | 52.8 | 36.8 |

Template mean = unweighted mean of the six per-template rates. Parsed answers only: 407 of 498 = 81.7%.

### A3. Exact sign-flip test and resample count

```python
d = [acc(main, rows_t) - acc(base, rows_t) for rows_t in per_template]       # 6 differences
obs = mean(d); p = sum(mean(s*x for s, x in zip(signs, d)) >= obs for signs in product([1, -1], repeat=6)) / 64
len(list(combinations_with_replacement(templates, 6)))                       # 462
```

| Comparison | Per-template differences (points) | Mean | One-sided p |
|---|---|---|---|
| main − keyword | −6.5, +33.8, −51.6, +16.1, +2.4, +19.4 | +2.3 | 28/64 = 0.44 |
| main − TF-IDF | 0.0, +56.7, −51.6, 0.0, +2.4, +19.4 | +4.5 | 20/64 = 0.31 |
| main − always none | −6.5, +68.0, −48.4, +51.6, +5.6, +19.4 | +15.0 | 12/64 = 0.19 |
| main − dev majority | +67.7, +17.5, +25.8, +3.2, +40.3, +51.6 | +34.4 | 1/64 = 0.016 (minimum possible) |

### A4. Why both baselines' upper bound is 80.65%

The bootstrap draws were replayed with `bootstrap.draw` and `random.Random(2026)`, B = 1000, the same as FINAL. The 97.5th-percentile value is 0.8065 (= 25/31) for both baselines. The draws at that value contain no T03. Examples: keyword {T01, T01, T05, T12, T12, T12}; TF-IDF {T05, T05, T05, T08, T08, T12}. 335 of 1,000 draws contain no T03. The replayed intervals match FINAL: keyword [51.93, 80.65], TF-IDF [33.83, 80.65], main [63.44, 82.33].

### A5. Party and risk-mode breakdown

```python
for mode in ("absent", "present_variant"):
    rs = [g for g in test if Q[g["qid"]]["party"] == "employer" and Q[g["qid"]]["risk_mode"] == mode]
```

| Rows | n | Labels "none" | Model "none" | Model agreement | Always-none |
|---|---|---|---|---|---|
| Employer, absent mode | 136 | 56 | 59 | 93.4% | 41.2% |
| Employer, present mode | 66 | 27 | 26 | 74.2% | 40.9% |
| Employer, all | 202 | 83 (41.1%) | 85 (42.1%) | 87.1% | 41.1% |
| Employee, all | 321 | 125 | 129 (40.2%) | 72.0% | 38.9% |

### A6. T05 (OL16) and ρ without T05

OL16 has 18 malformed answers: employee E01–E04, E07–E13, E15 and E19 (13), and employer R01, R04, R05, R07 and R11 (5). Its 6 parsed employee answers (E05, E06, E14, E16, E17, E18) are all non-risky. Its labels have 0 of 19 employee questions risky. `scoring.letter_scores` skips rows whose risky value is None, so malformed rows are excluded from both sums. The employer score is computed on R02, R03, R06, R08, R09, R10 and R12 only.

Spearman against the agent ranking without T05 (n = 5), using `scoring.spearman`:

| Scores | Employee | Employer |
|---|---|---|
| model, weighted | 0.90 | 0.60 |
| model, unweighted | 0.90 | 0.60 |
| labels, weighted | 0.60 | 1.00 |
| labels, unweighted | 0.90 | 0.82 |

### A7. OL04 employee score

```python
for q in employee_qids:                       # all 19 answered
    w, L = Q[q]["weight"], Q[q]["legal"]["factor"]; r = C.risky(Q[q], ans[("OL04", q)]["option"])
    num += w * r * L; den += w                # num = 7.25, den = 12.5 → 58.0; 13 risky
```

Unweighted (w = 1, L kept): 57.4.

### A8. Checks and quotes

```python
parsed = [g for g in test if main[(g["letter"], g["qid"])] is not None]          # 498
wrong  = [g for g in parsed if main[(g["letter"], g["qid"])] != g["option"]]     # 91
caught = [g for g in wrong if ans[(g["letter"], g["qid"])]["review"]]            # 3
# re-run the frozen quote checker on every saved quote
s, _, score = check.find_quote(e["quote"], units_of_letter, e["unit_id"])
```

- The 3 caught: OL07 E11 (value not in quote), OL31 E11 (value unparseable) and OL38 R01 (evidence missing). Flagged parsed answers: 58, of which 55 agree with the labels.
- Failure counts over all 527 answers: quote_not_found 46; value_not_in_quote 6; value_unparseable 9; evidence_missing 1. No consistency failure.
- Quote status by read mode: digital: exact 108, normalised 12, fuzzy 8, not found 27 (of 155). OCR letters: exact 108, normalised 2, fuzzy 5, not found 19 (of 134).
- Not-found quotes: 46, of which 45 contain "..." and 46 of 46 answers agree with the label. Best `partial_ratio` per miss: 68 to 88 (23 at 80 or above, 18 at 70–79, 5 below 70).
- Risky answers: 214. Of these, 155 are present-mode, all with at least one quote; 59 are absent-mode, with no quote by design. Answers other than "none": 287, of which 1 has no evidence.
- Evidence overlap: rows where the label has evidence units and the answer has an evidence list = 315 (10 of them malformed, 43 with an empty list). Share citing a label unit = 77.78%.

### A9. Labels

- κ reproduction: AGENT-A's options were restored to their pre-adjudication values from `adjudication_queue.json`, because `apply_adjudication.py` had overwritten them in AGENT-A's sheets. Over 217 rows: p_o = 0.9447, p_e = 0.4556, κ = 0.898. AGENT-A gave N 129, A 63, B 25; AGENT-B gave N 130, A 66, B 21; 12 rows disagree on the option.
- Agent audit composition (60 rows; `audit_agent/audit_key.json` joined to `gold_labels.json`): agent 39, propagated 13, adjudicated 4, unclear 4. Templates: T01 8, T03 11, T05 9, T08 11, T09 11, T12 10. Disagreements: OL30 E15 (a propagated row) and OL01 R05 (an adjudicated row). So 12 of 13 propagated rows agreed.
- Model agreement by label status: agent 83.6%, propagated 82.9%, adjudicated 35.7% (14 rows), unclear 24.3% (37 rows). Without unclear and adjudicated rows (472): main 83.3%, keyword 62.7%, TF-IDF 51.9%. On those 51 rows: 27.5%.
- Most disagreements by question: E12 12, E18 10, R06 9, E08 7, E16 7.

### A10. Wipro: input noise against label noise

The label options were compared per question between digital Wipro letters (OL04, OL07, OL11, OL12, OL13) and scanned ones (OL03, OL05, OL08, OL10). They differ on E05, E08, E12, E14 and E16. On the remaining questions: digital 90.8% (130 rows), scanned 88.0% (100 rows). Scanned rows by label status: agent 92.4% (66), propagated 76.5% (34), unclear 25.0% (20).

### A11. RQ4 variants

`scoring.letter_scores` and `template_scores` were run with every L set to 1.0. Model, weighted, without L: ρ = 0.943 employee and 0.771 employer, unchanged. Labels, unweighted: employer scores T01 = T05 = 58.33 and T09 = T12 = 50.00, giving ρ = 0.853 with average ranks. Weights in the bank: employee 1.0 ×4, 0.75 ×5, 0.5 ×9, 0.25 ×1; employer 1.0 ×2, 0.75 ×4, 0.5 ×5, 0.25 ×1. One-step variations: 38 − 5 = 33 for the employee and 24 − 3 = 21 for the employer.

### A12. Error breakdown, power and citation hosts

- The 116 disagreements (523 × 22.2%) split into 25 malformed answers, 34 parsed answers on rows labelled unclear or adjudicated, and 57 other errors. Of the 57 others, 16 are on OCR letters (OL03, OL05, OL08, OL10, OL21, OL38).
- Power, rough and post-hoc: σ of the main − keyword per-template differences is 29.9 points (6 templates) or 15.6 (without T05). With n ≈ (2.8 σ / Δ)², a 17-point gap needs about 24 templates (σ = 29.9) or about 7 (σ = 15.6). The observed template-mean gap of 2.3 points would need about 1,350 templates. This uses a normal approximation; a t-based calculation would need slightly more.
- Citation hosts in `Phase3_M4/sources/legal_library.json`:
  - L02 Golikari: indiankanoon.org (plus law-firm sites).
  - L03 Krishan Murgai: api.sci.gov.in.
  - L04 Percept: indiankanoon.org (plus manupatra).
  - L01, L05, L12, L13, L18, L20, L21: indiacode.nic.in.
  - L06 to L11 and L14 to L17, L19: no official host. Statute entries reuse their Act's India Code page where one exists (`build_static.py`).
