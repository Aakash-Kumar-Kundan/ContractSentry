# ContractSentry Phase 2: guide

Phase 2 builds the **decision layer**: for each party's question bank (employee, employer), a model answers every question about every paragraph of a contract, and the answers are combined into one calibrated probability per (contract, question), with the evidence paragraph attached. Phase 3 turns that file into party risk scores and plain-language intimation.

> **Read this first.** Everything in the box that looks like data is **synthetic**: 30 template-generated contracts, with annotations that were *simulated from the templates*, not made by a person. They exist so you can run every notebook today and see what each output looks like. **No number produced from them is a finding.** Every notebook prints a SAMPLE DATA banner while the sample annotations are in use. To work on your real contracts, run `python reset_project.py` (section 3).

---

## 1. Quick start (CPU only, about ten minutes)

```
pip install -r requirements_phase2.txt
python p2_selftest.py            # 36 checks (35 if CUAD is not downloaded), a few seconds
jupyter lab                      # open P2_00_prepare_text.ipynb and run the notebooks in order
```

The sample project is pre-annotated, so you can run P2_00 to P2_08 straight through. To avoid the 90 MB MiniLM download, run only the smallest arm:

* macOS / Linux: `export CS_ARMS=tfidf`
* Windows PowerShell: `$env:CS_ARMS="tfidf"`
* or edit `CONFIG["ARMS"]` in `p2_common.py`

Measured on **one CPU core**, with `tfidf` and `minilm`: P2_00 about 45 s (it OCRs three scanned PDFs), P2_01 to P2_05 a few seconds each, P2_06 about 30 s, P2_07 about 20 s, P2_08 about 2 s. Laya arms are slower and are described in section 4.

The folders `executed_sample_run/` (the nine notebooks with their outputs) and `sample_results/` (the tables, figure and `decision_layer.json` from that run) show what you should see.

## 2. The nine notebooks (run in order)

| Notebook | Sub-phase | What it does | What you do |
|---|---|---|---|
| `P2_00_prepare_text` | 2.0 | extracts text, **OCRs scanned pages in the notebook**, cleans (Phase 1 pipeline), gives each contract a stable id (`IN01` ...) | check `results/ocr_amounts_to_check.csv` against the page images |
| `P2_01_units_and_candidates` | 2.0 | splits each contract into numbered paragraph units (`U001` ...); optionally runs your trained extractor to get candidate spans | nothing, but **never regenerate units after annotating** |
| `P2_02_party_alias_resolution` | 2b | rule-based finder of parties and defined terms; scores it against your annotated aliases (RQ1) | fill `annotations/gold_aliases.csv` from the contract text |
| `P2_03_question_banks` | 2c | validates the JSON banks, writes the legal review sheet and the annotation guide, freezes the banks | review the questions and the legal basis, then freeze |
| `P2_04_annotation_kit` | 2d | annotation sheet, numbered reading files, validation, class balance, two-annotator agreement | **annotate** (the human step) |
| `P2_05_build_training_data` | 2e | turns annotations into training rows; splits contracts into folds | nothing |
| `P2_06_train_and_score` | 2e | trains each arm per fold, scores held-out contracts, trains final models | nothing (GPU advised for Laya arms) |
| `P2_07_evaluate_calibrate` | 2f | arms vs baselines, candidate strategies, per-question table, calibration, review threshold, attribution | read the tables and caveats |
| `P2_08_run_decision_layer` | 2f | writes `decision_layer.json`, the hand-off to Phase 3; try a new contract | nothing |

## 3. Switch to your real contracts

1. `python reset_project.py` moves the sample contracts, simulated annotations and all generated artifacts into a timestamped backup folder. It leaves any file in `data/indian_contracts/` that is not named `SAMPLE_*`, and **refuses to run if it finds annotations by a human annotator** (override with `--force`).
2. Copy your contracts (PDF, DOCX, TXT, HTML, or scanned PDF/image) into `data/indian_contracts/`.
3. Run **P2_00**. Ids are stable: adding a file later gives it a new id and never renumbers the others.
4. Run **P2_01**. If you have the Stage 1 extractor, set `CS_EXTRACTOR_DIR` to its `final_model` folder first (optional; without it the extractor ablation is simply left out).
5. Run **P2_02**, fill `gold_aliases.csv` **from the contract text** (not by copying the extractor's output), re-run its last cells.
6. Run **P2_03**. Do the legal self-check below, adjust questions if you must, then run the freeze cell. Do not edit a bank after this; if you must, re-freeze and re-annotate that question.
7. **Annotate** in `annotations/gold_decisions.csv` using the numbered files in `annotations/read/` and `annotations/ANNOTATION_GUIDE.md`. Annotate before looking at any model output. Have a second person independently annotate about six contracts into `gold_decisions_second.csv`. Re-run P2_04 after each session: it validates and tells you what is wrong. My guess is 20 to 25 minutes per contract (10 to 12 person-hours in total for 26 contracts plus the second pass); that is untested, so time your first two contracts. Rows you leave blank are *excluded*, never treated as "not addressed", so you can start with the questions marked `core` and add the rest later.
8. Run **P2_05** to **P2_08**.

**Legal self-check (no lawyer needed, but be honest in the report).** The legal basis for each question is team-drafted and marked `"verify": true`. P2_03 writes `results/legal_review_sheet.csv`. For each row, look up the cited section on **indiacode.nic.in** (Indian Contract Act 1872 ss.23, 27, 28, 62, 74, 124, 125; Copyright Act 1957 ss.17 and 19; the wages statute in E07), confirm it says what the row says, find the two cited cases (E01, E02) in a law reporter or the Supreme Court site and confirm the holding or delete the case name, and check which wages law is currently in force. Then write your name in `reviewed_by` and set `"verify": false` in the JSON. Until then, the report should say the legal bases are team-drafted and unreviewed.

## 4. Choosing your model

Every "arm" is just something that answers the question banks. The notebooks compare whichever arms you enable.

| Arm | Footprint | Needs |
|---|---|---|
| `tfidf` | a few MB, CPU, seconds to train | nothing |
| `minilm` | about 90 MB download, CPU | `torch`, `transformers` |
| `laya_zero` | Laya as downloaded | the Laya model |
| `laya_s2` | Laya fine-tuned on your annotations | Laya, a GPU advised |
| `laya_s1s2` | Laya warmed up on CUAD-derived decisions, then fine-tuned on your annotations | same |

**Laya checkpoints.** `CS_LAYA_BASE` (or `CONFIG["LAYA_BASE"]`) is `typed-decisions` (the default: 421M parameters, 1,024-token context), `multilingual` (322M parameters, the smallest Laya) or `english`, or a local folder. To download once and use it offline:

```python
from huggingface_hub import snapshot_download
snapshot_download("convaiinnovations/laya", allow_patterns=["typed-decisions/*"], local_dir="laya_models")
```
then `CS_LAYA_BASE=laya_models/typed-decisions` (PowerShell: `$env:CS_LAYA_BASE="laya_models/typed-decisions"`). Use `multilingual/*` for the smaller one; **I have not run the multilingual checkpoint**.

**What I measured about footprint** (on a one-core, 3 GB machine): the `typed-decisions` checkpoint is an 843 MB file; it loaded for CPU inference with a peak of about 3.0 GB of RAM and answered a single question in about 0.7 s. With its real tokenizer every question in the banks fits Laya's option budget (the longest uses 86 of 256 tokens) and the sample paragraphs are at most about 100 tokens, so sequences are short. You can set `CONFIG["MAX_LEN"] = 512` without losing anything for these inputs. **Training memory I did not measure.** My own rough estimate for fine-tuning a 421M-parameter model with AdamW in fp32 is about 7 GB before activations, so a 16 GB GPU should be enough; treat that as an estimate, not a result.

**Any other model.** An arm only needs a `predict_batch(states, questions)` method that returns, for each state, `{"answers": {qid: {"probabilities": {option_key: p}}}}`. `LightDecider` in `p2_common.py` is a 40-line example. Add your class, register it in `ARM_INFO`, and give it a training branch in P2_06 modelled on `run_light`.

**Laya warnings matter.** Laya's trainer reports when predictions have *collapsed to the class prior* (the model learned nothing). P2_06 prints and saves these, and P2_07 flags such an arm and excludes it from the automatic choice. In my smoke test, with an untrained stand-in model, every Laya run raised this warning, and P2_07 showed AUROC 0.48 (chance), so the guard works. Do not report a flagged arm.

## 5. What the main outputs mean

* `results/phase2_arms.csv`: every arm and two baselines (`majority`, `rules`) on held-out contracts: AUROC, Brier, ECE, accuracy, F1, exact-answer accuracy, evidence hit rate, with 95% intervals that resample **contracts** (not rows).
* `results/phase2_strategies.csv`: scoring every unit vs only keyword matches vs only the extractor's candidates.
* `results/phase2_per_question.csv`: per question. `n_risky` tells you when AUROC is meaningless (one class only).
* `results/phase2_calibration.json`: the temperature and review threshold P2_08 uses. Calibration is **cross-fitted**: each contract is calibrated by a temperature fitted on other contracts.
* `results/phase2_attribution.csv`: who-is-bound and kind-of-rule accuracy on the gold evidence unit.
* `artifacts/outputs/decision_layer.json`, for each contract: `parties`, `reports.employee[]` and `reports.employer[]`, and `party_score_preview`. Each item has `qid`, `title`, `p_risky_raw`, `p_risky_calibrated`, `confidence`, `needs_review`, `predicted_option`, `option_text`, `evidence {unit_id, text, start, end}` (null when no clause was found), `bound_agent`, `deontic`, `weight`, `legal_factor`, `legal_basis`, `legal_basis_verified`, `intimation_template`.

**How P(risky) is defined.** *Present-variant* question: the highest probability on a risky option over all units. *Absent* question (for example "no confidentiality clause"): 1 minus the highest probability of the protective option over all units. Weights and legal factors in the banks are starting values for Phase 3 to tune.

## 6. What was tested, and what was not

**Tested** (all on synthetic data): every notebook P2_00 to P2_08 end to end with the `tfidf` and `minilm` arms, including OCR of three scanned PDFs (mean confidence 98.7 to 99.2); the Laya arms through P2_05 to P2_08 using a tiny random stand-in checkpoint (this exercises my integration with Laya's own trainer, resume logic, scoring and hand-off, not model quality); the extractor branch of P2_01 and its ablation in P2_07 using an untrained base model; the reset script's safety rules; the self-test; Laya's real tokenizer against every bank question; real `typed-decisions` loading and answering on CPU.

**Not tested**: fine-tuning the real Laya model (I had no GPU; the trainer only ever ran on the tiny stand-in, which collapsed and said so); the `multilingual` checkpoint; the extractor with your real trained Stage 1 model; real contracts, and OCR on real scans (my scans are clean synthetic renders, yours will be harder); Windows; any GPU run. A ten-clause zero-shot probe of the real model scored 5 of 10: risky clauses got P(risky option) 0.50 to 0.66 and others 0.11 to 0.44, and the model never chose "not addressed". That is an anecdote, which is why P2_05 builds explicit negatives and the `laya_zero` arm will measure it properly.

## 7. Where this differs from the report, and what to edit

* **Units, not 512-token chunks.** The decision layer scores every paragraph unit (about 20 per sample contract; real contracts will have more). This lines up exactly with annotation. The report's "recall safeguard" paragraph should say units.
* **The extractor is an ablation, not a required stage.** P2_07 measures scoring all units vs only the extractor's candidates. Report whichever it shows.
* **Calibration at the reported level.** Laya's trainer fits temperatures on a 10% item-level slice. The number the risk score uses is the contract-level P(risky), calibrated with a cross-fitted one-parameter temperature. Step 3 of the protocol should say so.
* **Two extra CPU arms** (`tfidf`, `minilm`) were added as low-footprint models and as baselines for Laya.
* **Base checkpoint.** The default is `typed-decisions` (1,024-token context), not the English checkpoint the report describes (512 tokens).
* **Stage 1** is paragraph-level "does this text contain X?" decisions from CUAD's clause labels (10 categories), a warm-up whose value P2_06 and P2_07 measure by comparing `laya_s2` with `laya_s1s2`.

## 8. Troubleshooting

* *"scanned page(s) NOT read"*: install `rapidocr` and `onnxruntime`, then re-run P2_00.
* *"cleaned text changed since its units were created"*: P2_01 keeps the old units so annotations stay valid. For the shipped OCR'd samples a tiny difference on another machine is possible and harmless.
* *"question banks changed after they were frozen"*: you edited a bank after freezing. Revert it, or re-freeze and re-annotate.
* *"predictions collapsed to the class prior"*: the model learned nothing. Check the label balance in P2_05, whether the annotations are consistent (P2_04 agreement), and compare with `tfidf`; add data or epochs.
* *"too few of one class"*: a question where almost every contract has the same answer cannot be evaluated; say so in the report.
* *Laya cannot download*: download once (section 4) and set `CS_LAYA_BASE` to the local folder.
* *`CS_SMOKE_TEST=1`* shrinks everything for plumbing checks. Never use it for real results.

## 9. Limits to state in the report

The legal bases are team-drafted and unreviewed; with about 26 contracts each fold holds five or six, so intervals are wide and most differences between arms will not separate; Laya's published benchmarks are its authors' own; Laya can be steered by adversarial text, a real concern when one party drafted the contract; the question banks were written by us, and different questions would give different results.

## Folder map

```
README_PHASE2_GUIDE.md   requirements_phase2.txt
P2_00 ... P2_08 .ipynb   the nine notebooks
p2_common.py             shared code (units, aliases, banks, scoring, calibration, light models)
p2_selftest.py           python p2_selftest.py
p2_sample_data.py        regenerates the synthetic sample set
extractor_utils.py       the tested CUAD extractor code, used by P2_01 only
reset_project.py         sample data -> your data
question_banks/          employee.json, employer.json, attribution.json, stage1_cuad.json
data/indian_contracts/   30 SAMPLE_* contracts (synthetic)
annotations/             simulated gold files (synthetic)
artifacts/units/         sample unit files, shipped so the sample annotations always line up
artifacts/synthetic_truth.json   the generator's ground truth for the sample set
executed_sample_run/     the notebooks with outputs from a full sample run
sample_results/          tables, figure and decision_layer.json from that run
```
