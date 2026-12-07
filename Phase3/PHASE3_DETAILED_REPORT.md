# ContractSentry Phase 3: detailed technical report (milestones M1 to M8)

**Team:** Khushi V, Mehak, Akash, Sairaj Bhise
**Date:** 21 November 2026
**Course:** DATA802 (data science and law, natural language processing)
**Scope:** everything inside the project folder `contractsentry_phase3/` (SAFE package: masked text only). Every figure below names the file it comes from. Where something was not done, the report says "not done". Where a figure was recomputed for this report rather than read from a stored report file, that is said explicitly.

## Abstract

ContractSentry Phase 3 is a pipeline that reads Indian IT campus offer letters (27 letters, 12 shared templates, all personal data masked before any model sees the text) and answers a frozen 31-question "question bank" for each party: 19 questions that protect the employee and 12 that protect the employer. Each answer comes with an exact quote and extracted values, passes automatic checks (quote found in the cited unit, values parsed and found in the text, option consistent with the values), and feeds a weighted party risk score R(p) = 100 · Σ w·P·L / Σ w. The evaluated model was `gemini-3.5-flash-lite` (free tier of the Gemini API), run once per letter at temperature 0, with all 31 questions in one call. The 17 test letters (6 templates) were scored once, on 21 November 2026, against labels made by Claude model agents, not by people.

**Headline result:** agreement with agent-made provisional labels on 523 test rows was **77.8%, 95% template-bootstrap interval [63.4%, 82.3%]** (B = 1000 resamples of the 6 test templates, seed 2026). The keyword-rule baseline reached 60.8% and the TF-IDF baseline 49.3%. Every paired difference against the main arm on the option metrics has an interval that includes 0 (source: `Phase3_M7/reports/m7_results_test_FINAL.json`). This is not accuracy: no person labelled any row. The only check on the labels is a 60-row re-labelling by another Claude agent (58 of 60 agree, Wilson 95% interval [0.886, 0.991]; source: `Phase3_M6/reports/agent_audit/audit_report.json`). The human audit and the human expert ranking were skipped by the user's decision, RQ1 (assisted versus manual drafting) was not measured, and no tuning on the development letters was done.

---

## 1. Overview

### 1.1 Aims

Phase 3 turns the Phase 2 question banks (two party banks, 8 of 18 questions evaluable in Phase 2, per `Phase3_M8/DECK_OUTLINE.md`) into a full pipeline for one document type, the IT campus offer letter. It has five aims:

1. Build the question bank once, from the corpus (clause inventory, M3) and from law (legal library, M4), and freeze it with a hash so that every later result ties to one version.
2. Answer every question for every letter with a hosted language model, with a quote and values for each answer (M5, stage 4).
3. Check every answer automatically and route doubtful answers to review (M5, stage 5).
4. Score each letter for each party with a written weight rule, then evaluate against labels (M6, M7).
5. Show the result in a demo that works offline on masked text (M8).

### 1.2 The four research questions

The exact wording of the research questions is in the design document, which is not in this folder. The table below gives what each question measures as the code and reports in this folder implement it.

| RQ | What it asks (as implemented) | Measure in the code | Status (21 Nov 2026) |
|---|---|---|---|
| RQ1 | Does model-assisted drafting of the question bank save time without losing quality, compared with manual drafting? | Minutes per question (`Phase3_M4/code/timing.py`), blind ratings of assisted and manual versions on clarity, legal correctness and usefulness, 1 to 5 (`Phase3_M4/rq1/blind_rating_form.json`) on a matched subset of 6 questions (E12, E15, E16, E17, R09, R12; `Phase3_M4/rq1/matched_subset.json`) | **Not measured.** It needs a human manual drafter and a human blind rater; none exists. `Phase3_M4/reports/m4_summary.json` states that "a model cannot be the manual baseline or an independent blind rater of its own drafts. Minutes were not measured for agent runs." |
| RQ2 | Does the bank-guided model answer the questions correctly, compared with simple baselines and with ablations? | Exact-option agreement, macro-F1, risky-versus-not agreement and value agreement on evaluable questions; intervals by resampling templates; paired differences against the main arm (`Phase3_M7/code/evaluate.py`) | **Measured against agent-made provisional labels** (Section 4.1). The ablation arms (no headings, no bank) and the three-run arm were **not run**. |
| RQ3 | Do the automatic checks make answers trustworthy (quotes really in the letter, errors caught)? | Quote verbatim rate, quote not-found count, JSON validity, overlap of cited units with label evidence units, accuracy of accepted versus sent-to-review answers | **Measured** (Section 4.4). "Does the quote support the answer" needs a person and was **not measured** beyond the overlap proxy. |
| RQ4 | Does the weighted risk score rank templates the way an expert would, and do the weights matter? | Spearman correlation between the template ranking from the score and an expert ranking of the 6 test templates, per party; weighted versus unweighted; one-step weight sensitivity | **Measured against a Claude agent's ranking, not a human expert's** (Section 4.5). With n = 6 templates the result is indicative only. |

### 1.3 Who did the work

Most of the work that the design assigned to people was done by Claude model agents. The user made the main decisions (free tier, batched calls, model, k = 1, skipping the human audit and the human expert ranking). One person, identified in the files only as "K.V.", reviewed the legal basis of 8 questions. No person labelled letters, rated the hierarchy, drafted questions manually, audited labels or ranked templates. Section 5 sets this out task by task.

---

## 2. The pipeline

### 2.1 Diagram

```mermaid
flowchart LR
    A["M1 Read<br/>PDF to text, OCR<br/>p3_read.py"] --> B["M2 Mask<br/>rules + spaCy NER<br/>mask.py"]
    B --> C["M2 Segment<br/>numbered units with headings<br/>segment.py"]
    C --> D["M3 Clause inventory<br/>TF-IDF + SVD + clustering<br/>development letters only"]
    D --> E["M4 Question bank 0.1<br/>built once, frozen<br/>hash a7e27eb2ff0ea5da"]
    E --> F["M5 Stage 4 Reason<br/>Gemini, all 31 questions per call<br/>run_stage45.py"]
    C --> F
    F --> G["M5 Stage 5 Check<br/>quote, values, consistency<br/>check.py, parsers.py"]
    G --> H["Score<br/>R(p) = 100 Σ w·P·L / Σ w<br/>scoring.py"]
    G --> I["M6 Labels (agents)<br/>M7 Evaluate, scored once<br/>evaluate.py"]
    H --> I
    G --> R["Review queue<br/>review_queue.json"]
    H --> J["M8 Demo<br/>demo.html, offline"]
    G --> J
```

The same diagram in plain text, for viewers without Mermaid:

```
 M1 READ            M2 MASK             M2 SEGMENT            M3 CLAUSE INVENTORY
 PDF -> text   -->  rules + spaCy  -->  numbered units   -->  TF-IDF + SVD + average-linkage
 PyMuPDF/OCR        [CANDIDATE] etc.    [U012] + heading      (development letters only)
                                             |                       |
                                             |                       v
                                             |               M4 QUESTION BANK 0.1 (built once)
                                             |               31 questions, frozen, hash a7e27eb2ff0ea5da
                                             |                       |
                                             v                       v
                                   M5 STAGE 4 REASON  (Gemini; letter first, then 31 questions; JSON)
                                             |
                                             v
                                   M5 STAGE 5 CHECK   (quote in cited unit, values parsed, option vs values)
                                        |         |                         |
                                        v         v                         v
                                     SCORE     REVIEW QUEUE        M6 LABELS (Claude agents, provisional)
                         R(p)=100*sum(w*P*L)/sum(w)                         |
                                        |                                   v
                                        +----------------------->  M7 EVALUATE (test set scored once)
                                        |
                                        v
                                   M8 DEMO (demo.html: marked-up letter, score, citation tags)
```

### 2.2 Stage by stage

| Stage | Input | Algorithm | Output files | Key parameters |
|---|---|---|---|---|
| Read (M1) | One 289-page PDF compilation (NAAC/DVV) | PyMuPDF text layer; RapidOCR for pages with under 25 characters of text that hold images or more than 50 vector drawings; rupee-sign repair on OCR pages; line re-joining; NFKC cleaning | `manifest.json`, `templates.json`, `split.json`, `clause_variability.json`, `values.json` (letters and text are in the PRIVATE package, not here) | `OCR_DPI` 200, `OCR_MIN_LONG_SIDE` 2300, `OCR_MIN_CHARS_PER_PAGE` 25, `OCR_MIN_DRAWINGS` 50 (`Phase3_M1_offer_letters/code/p3_read.py`) |
| Mask (M2, stage 1) | Clean text per letter | Names seeded from header and salutation, spaCy `en_core_web_md` NER with shape, vocabulary, place and position filters, sweep of every seeded name, regexes for e-mail, URL, phone, PAN, Aadhaar, date of birth, IDs, colleges; fuzzy sweep (edit distance 1) for OCR damage; survival check | `Phase3_M2/masked/OLxx.txt`, `reports/mask_report.json` | Placeholders `[CANDIDATE] [PERSON] [EMAIL] [URL] [PHONE] [ADDRESS] [COLLEGE] [ID] [REF] [PAN] [AADHAAR] [DOB]`; `address_block_max_lines` 10, `college_header_lines` 16 (`config/offer_letter/mask_config.json`) |
| Segment (M2, stage 2) | Masked text | Drop page furniture (browser headers, lines repeated 3 or more times); detect headings by layout rules; merge short pieces; split long pieces at sentence ends; number units `U001...`; provisional keyword clause labels | `Phase3_M2/units/OLxx.json`, `reports/segment_stats.json` | `UNIT_MAX_CHARS` 900, `UNIT_MIN_CHARS` 40 (`code/segment.py`) |
| Clause inventory (M3) | Units of the 10 development letters | Deduplicate identical units; TF-IDF (1 to 2 grams) with the heading repeated twice; truncated SVD to 80 dimensions; L2 normalisation; agglomerative clustering, average linkage, cosine distance; clusters named by reading | `Phase3_M3/inventory.json`, `unit_assignments.json`, `cluster_names.json` | k = 45, `min_df` 2, `max_df` 0.4, SVD seed 2026 |
| Question bank (M4) | Phase 2 banks, M3 clause types, legal library | Reuse or update Phase 2 questions, draft new ones per clause type, add hierarchy (S, E) consensus and legal factor L, derive weight and tier, validate with JSON schema plus rules, hash and freeze | `Phase3_M4/bank/bank_0.1.json` | w = (S+E)/4; tiers from S and E; `law_as_of` 2026-11-20 |
| Reason (M5, stage 4) | Masked units, bank | One call per letter answers all 31 questions; letter first, then questions; JSON mode without a schema | `Phase3_M5/runs/<run>/raw_calls/`, `raw/` | Model `gemini-3.5-flash-lite`, temperature 0.0, k = 1, `thinking_level` LOW, `max_output_tokens` 16384 (`config/m5_config.json`) |
| Check (M5, stage 5) | Raw replies | Parse JSON; quote check (exact, normalised, other unit, fuzzy); value parsing and location; option-versus-value consistency; threshold flags; agreement across runs; review routing | `answers.json`, `review_queue.json`, `m5_*_report.json` | fuzzy threshold 90, quote at most 40 words, agreement threshold 0.66 |
| Score (M7, M8) | Checked answers, bank weights and L | R(p) = 100 · Σ w·P·L / Σ w per letter and party; template score = mean over letters | inside `m7_results_test_FINAL.json` (`rq4`) and `demo.html` | P = 1 for a risky answer, else 0 |
| Labels and evaluation (M6, M7) | Masked units; answers | Agent labelling with propagation inside a template; agreement; finalisation; evaluation with template bootstrap, baselines, RQ3, RQ4 | `Phase3_M6/labels/gold_labels.json`, `Phase3_M7/reports/m7_results_test_FINAL.json` | B = 1000, seed 2026 |
| Demo (M8) | One run's `answers.json`, bank, units, legal library | Static HTML generator | `Phase3_M8/demo/demo.html` | default run `test_k1_lite` |

Each stage is described in more depth, with code, in Section 3.

---

## 3. Milestone by milestone

### 3.1 M1: offer letters, templates and the split

**Goal.** Read the source compilation, find the letters in it, decide which belong to the running example, group letters into templates, and fix a development/test split before any model is run.

**What was built.** `Phase3_M1_offer_letters/code/p3_read.py` (the Phase 2 reader ported into a module, 232 lines), `code/letters_def.py` (hand-set letter boundaries by page), `code/make_split.py` (the split), and the data files `manifest.json`, `templates.json`, `split.json`, `clause_variability.json`, `values.json`, `summary.json`. The PDFs (`letters/`) and extracted text (`text/`) are in the separate PRIVATE package and were not opened for this report.

**How it works.**

- *Reading.* PyMuPDF extracts the text layer. A page is sent to RapidOCR when its text layer has fewer than 25 characters and it carries images or more than 50 vector drawings. The vector-drawing rule is a Phase 3 change: "pages whose text is drawn as vector outlines (no image, no text layer) are now OCR'd; the Phase 2 rule would have left 35 such pages empty in this file" (`summary.json`). OCR output is re-ordered into lines by grouping boxes whose vertical centres lie within 0.6 of the line height. On OCR pages, a rupee-sign repair restores the sign before amounts. Hard-wrapped lines are re-joined into paragraphs when the next line starts lower-case or the previous line reaches 80% of the 90th-percentile line length.
- *Pages handled by hand.* Thirteen pages are listed in `summary.json` with the reason (for example pages 174 to 180 "text layer incomplete (right side of lines missing); OCR used instead", and page 263 "photo of the page rotated 90 degrees; image turned 90 degrees before OCR").
- *Letter boundaries.* `letters_def.py` lists each document's first and last page, employer, industry and kind (`full_letter`, `short_letter`, `partial_letter`, `letter_of_intent`, `email_notice`, `certificate`, `blank_template`), "set by reading the first lines of every page". The file does not say who read them.
- *Templates.* "word 5-gram containment between letters (overlap divided by the smaller letter's 5-grams); letters joined when containment >= 0.5, then grouped by connected components" (`templates.json`). Containment of letters a and b is |G5(a) ∩ G5(b)| / min(|G5(a)|, |G5(b)|).
- *Split.* Templates, not letters, are assigned. Among all ways to put 6 of the 12 templates into test, the script keeps only splits in which every clause type found in 2 to 11 templates by the keyword screen appears on both sides and test holds 12 to 19 letters, then draws one at random with seed 2026.

*`Phase3_M1_offer_letters/code/make_split.py`, lines 11 to 21:*

```python
need = {ck: set(e["it_templates"]["templates"]) for ck, e in cl.items() if 2 <= e["it_templates"]["templates_with"] < len(temps)}
SEED = 2026
valid = []
for test in itertools.combinations(temps, len(temps) // 2):
    test = set(test); dev = set(temps) - test
    if not all(s & test and s & dev for s in need.values()): continue   # every varying clause type is present in both sets
    n_test = sum(len(T[t]) for t in test)
    if not 12 <= n_test <= 19: continue                                    # letters roughly balanced
    valid.append(sorted(test))
pick = random.Random(SEED).choice(valid)
test = set(pick); dev = set(temps) - test
```

**Results.**

| Item | Value | Source |
|---|---|---|
| Pages in the compilation | 289 | `summary.json` |
| Pages read by OCR | 75 (mean OCR confidence 96.0) | `summary.json` |
| Documents found | 51 (28 full letters, 10 short letters, 4 partial letters, 2 letters of intent, 4 e-mail notices, 2 certificates, 1 blank template) | `summary.json` |
| Analysable offer letters | 44 | `summary.json` |
| Employers | 20 (15 IT services) | `summary.json` |
| Running example (IT services or semiconductors) | 27 letters, 12 employers, 12 templates | `summary.json` |
| Dropped on 2026-11-19 | OL28, OL29, OL33, OL37 (first page only) | `split.json` |
| Valid splits considered | 230 | `split.json` |
| Development set | 10 letters, 6 templates: T04 TCS (OL14, OL15, OL23, OL34), T06 Amdocs (OL17), T07 Capgemini (OL18, OL22), T10 LTI (OL27), T11 DXC Technology (OL36), T15 Intel (OL49) | `split.json` |
| Test set | 17 letters, 6 templates: T01 Zifo (OL01), T03 Wipro (OL03, OL04, OL05, OL07, OL08, OL10, OL11, OL12, OL13), T05 NRI Fintech (OL16), T08 CBNITS (OL21), T09 Cognizant (OL24, OL26, OL30, OL31), T12 Sopra Steria (OL38) | `split.json` |

Letters read mainly by OCR in the running example, from `manifest.json` (`ocr_pages` against `n_pages`; the runner calls a letter `ocr` when at least half its pages were OCR'd): OL03, OL05, OL08, OL10 (scanned Wipro, OCR confidence 95.5, 95.1, 95.3, 94.5), OL21 (CBNITS, "text layer incomplete; all pages read by OCR") and OL38 (Sopra Steria, one scanned page). The manifest note on OL10 reads "scanned; some OCR lines are garbled by a watermark".

**The key finding of M1.** `summary.json` (`variability_check`) reports that "clause presence varies between templates, not between letters of one template", so "the effective sample is 12 templates, not 31 independent letters". This decided the split by template and the template bootstrap used in M7. It also corrected the design document: "about 51 documents, of which 44 are analysable offer letters", 12 employers rather than about 10, and the design document's clause counts "came from a keyword count over the supplied markdown and do not hold".

**Problems and fixes.**
- Vector-outline pages would have been empty under the Phase 2 rule; the drawing count rule was added.
- Four first-page-only letters were dropped on 2026-11-19 "no template lost, so the template assignment is unchanged" (`split.json`, `updated`).
- `templates.json` groups the CBNITS letter (OL21) with ten one-page Hearing Plus letters under T08 (containment threshold 0.5). Only OL21 is in the running example, so the test template T08 is one letter. This grouping is not discussed in the files; it is reported here as found.

**Decisions.** Split by template, seed 2026, fixed 2026-11-19; the 12-template limit is accepted and must be stated (`summary.json`, `decision_2026_11_19`; CLAUDE.md section 4). The files do not name who made this decision.

### 3.2 M2: masking and segmentation (stages 1 and 2)

**Goal.** Remove personal data before any text reaches a model, and cut each letter into numbered units that keep their section heading, so that answers can cite unit ids.

**What was built.** `Phase3_M2/code/mask.py` (232 lines), `code/segment.py` (116 lines), `code/run_m2.py` (runner), `config/offer_letter/mask_config.json` and `clause_rules.json`, outputs `masked/` (27 files), `units/` (27 files), `reports/m2_summary.json`, `reports/mask_report.json`, `reports/segment_stats.json`. The audit file with the removed strings (`mask_audit.LOCAL_ONLY.json`) is in the PRIVATE package and was not opened.

**How masking works.** The `Masker.mask` method runs in a fixed order: (1) seed candidate names from fixed positions (`Dear X`, `Name:`, honorific lines, the line after `To,`); (2) run spaCy NER and keep only PERSON entities that pass all tests in `accepted_persons` (two or more tokens of 3+ letters, capitalised shape, not a common lower-case word in the corpus, not a place word, on a short line or next to a designation word); (3) line rules for address blocks, college lines, reference numbers and signatory names; (4) regexes for e-mail, URL, IDs, PAN, Aadhaar, date of birth, phone and colleges; (5) sweep every seeded name token through the whole letter; (6) a fuzzy sweep that replaces words within Levenshtein distance 1 of a long name token (OCR damage); (7) collapse adjacent placeholders.

*`Phase3_M2/code/mask.py`, lines 152 to 176:*

```python
    def mask(self, text):
        cfg, ph = self.cfg, self.cfg["placeholders"]; counts = Counter()
        text = re.sub(r"\bDear(?=[A-Z]{2,})", "Dear ", text)       # OCR glued 'DearNAME'
        lines = text.split("\n")
        cand = seed_names(lines, cfg)
        cand_tokens = {t for toks in cand for t in toks if len(t) >= 3}
        ents = self.ner(text) if self.ner else []
        persons = accepted_persons(ents, text, cfg, self.vocab)
        lines, n = mask_lines(lines, cfg); counts.update(n)
        t = "\n".join(lines)
        for key, rx in (("email", EMAIL), ("url", URL)):
            t, k = rx.subn(ph[key], t); counts[key] += k
        t, k = re.subn(r"(?i)\b(" + cfg["id_labels"] + r")\s*(?:id|no\.?|number|#)\s*([:\-–#]?)\s*([A-Z0-9][A-Z0-9/\-]{3,})",
                       lambda m: m.group(1) + " ID" + (" " + m.group(2) if m.group(2) else "") + " " + ph["id"], t); counts["id"] += k
        t, k = PAN.subn(ph["pan"], t); counts["pan"] += k
        t, k = AADHAAR.subn(ph["aadhaar"], t); counts["aadhaar"] += k
        t, k = DOB.subn(lambda m: m.group(1) + ph["dob"], t); counts["dob"] += k
        t, k = PHONE.subn(ph["phone"], t); counts["phone"] += k
        for rx in (_INST_T, _INST_U):                                  # the student's college, wherever it is named in the letter
            t, k = rx.subn(ph["college"], t); counts["college"] += k
        t, k = _sweep(t, cand_tokens, ph["candidate"]); counts["candidate"] += k
        ner_tokens = {x for s in persons for x in s.split() if len(x) >= 3}
        for s in sorted(persons, key=len, reverse=True):
            t, k = re.subn(r"(?<![A-Za-z\[])" + r"\s+".join(map(re.escape, s.split())) + r"(?![A-Za-z\]])", ph["person"], t, flags=re.I); counts["person"] += k
        t, k = _sweep(t, ner_tokens - cand_tokens, ph["person"]); counts["person"] += k
```

The survival check is the proof step. It fails a letter if a seeded name, an e-mail, URL, phone, PAN or Aadhaar pattern, a named college or an honorific plus a capitalised word survives, or if any rupee amount changed; findings marked `review` (a placeholder glued to a word, or NER still finding a likely person) need a person's eye but do not fail the letter.

*`Phase3_M2/code/mask.py`, lines 213 to 232:*

```python
def survival_check(masked, original, audit, cfg, ner=None, vocab=None):
    """Proof that nothing personal is left. Returns (passed, findings). 'review' findings need a person's eye."""
    f = []
    for t in audit["candidate_name_parts"]:
        if re.search(r"(?<![A-Za-z])" + re.escape(t) + r"(?![A-Za-z])", masked, re.I):
            f.append({"check": "seeded name survives", "token_length": len(t)})
    for name, rx in (("email", EMAIL), ("url", URL), ("phone", PHONE), ("pan", PAN), ("aadhaar", AADHAAR)):
        if rx.search(masked): f.append({"check": f"{name} pattern survives"})
    glued = re.findall(r"\[[A-Z]+\][A-Za-z]|[A-Za-z]\[[A-Z]+\]", masked)
    if glued: f.append({"check": "a placeholder is glued to a word (possible over-masking)", "count": len(glued), "severity": "review"})
    if _INST_T.search(masked) or _INST_U.search(masked):
        f.append({"check": "a named college or institute survives"})
    if re.search(r"\b(?:Mr|Ms|Mrs|Miss|Shri|Smt)\.?\s+[A-Z][a-z]{2,}", masked):
        f.append({"check": "honorific followed by a capitalised word survives"})
    if ner:
        left = accepted_persons(ner(masked), masked, cfg, vocab or set())
        if left: f.append({"check": "NER still finds a likely person in the masked text", "count": len(left), "examples": left[:5], "severity": "review"})
    a0, a1 = Counter(AMT.findall(original)), Counter(AMT.findall(masked))
    if a0 != a1: f.append({"check": "amounts changed by masking", "lost": sum((a0 - a1).values()), "gained": sum((a1 - a0).values())})
    return (not [x for x in f if x.get("severity") != "review"]), f
```

**How segmentation works.** Lines that are page furniture (browser print headers with timestamps and `[URL]`, "page n of N", or any normalised line of 40+ characters that repeats 3 or more times) are dropped. A line is a heading if it is short (at most 90 characters, at most 12 words), carries no placeholder, amount or bullet, does not end in sentence punctuation, and is upper case, ends in a colon, is numbered, starts with Annexure/Schedule/Appendix, or is title case and followed by a much longer line. Pieces under 40 characters without final punctuation are merged into the next one; pieces over 900 characters are split at sentence boundaries, then at spaces.

*`Phase3_M2/code/segment.py`, lines 34 to 52:*

```python
def is_heading(line, nxt):
    s = line.strip()
    if not s or len(s) > 90 or len(s.split()) > 12: return False
    if re.search(r"\[[A-Z]+\]", s) or "\u25a1" in s or "\u2610" in s: return False          # placeholders, tick boxes
    if _BULLET.match(s) or _FORM_LABEL.match(s) or _TITLE.search(s): return False          # bullets, form labels, signatory titles
    if re.search(r"(?i)\bRs\.?|\bINR\b|\u20b9|`|\d{2},\d{3}", s): return False           # lines carrying amounts
    if _NUM_HEAD.match(s) and (len(s.split()) > 8 or _AUX.search(s)): return False         # numbered sentences
    if _NOT_HEAD.match(s) and not (s.upper() == s or _NUM_HEAD.match(s)): return False
    if re.match(r"(?i)^(?:dear|yours|regards|sincerely)\b", s): return False
    if _is_numeric_line(s) or s.startswith("[") and s.endswith("]") and len(s) < 14: return False
    if re.search(r"[.;!?]$", s) and not _NUM_HEAD.match(s): return False
    if nxt is None or not nxt.strip() or _is_numeric_line(nxt): return False
    letters = re.sub(r"[^A-Za-z]", "", s)
    if not letters: return False
    upper = s.upper() == s and len(letters) >= 4
    words = re.findall(r"[A-Za-z][A-Za-z'&/\-]*", s)
    titled = len(words) >= 1 and sum(w[0].isupper() for w in words) >= max(1, int(0.7 * len(words)))
    colon = s.endswith(":") and len(s) <= 60
    return bool(upper or colon or _NUM_HEAD.match(s) or _ANNEX.match(s) or (titled and len(nxt.strip()) > len(s) + 20))
```

Each unit is stored as `{"id": "U012", "heading": ..., "text": ..., "start": ..., "end": ..., "clause_labels": [...]}` with the letter's `masked_text_sha256` (`run_m2.py`). The clause labels come from the provisional keyword rules in `clause_rules.json` (version 0.1) and are superseded by the M3 inventory.

**Results.**

| Item | Value | Source |
|---|---|---|
| Letters masked; all survival checks passed | 27; yes | `reports/m2_summary.json` |
| Replacements | candidate 152, URL 195, address 40, e-mail 35, person 30, phone 29, college 19, ref 8, id 6, aadhaar 1, pan 0, dob 0, fuzzy 0 | `m2_summary.json` |
| Units, headings, furniture lines dropped | 2,819; 863; 158 | `m2_summary.json`, confirmed by `verify.py` |
| Units with a provisional clause label | 457 | `m2_summary.json` |
| Units without a heading | 132 | `m2_summary.json` |
| Longest unit | 894 characters | `m2_summary.json` |
| Lowest text coverage of any letter | 0.965 | `m2_summary.json` |
| Masked text size | 607,147 characters, about 151,786 tokens at 4 characters per token; longest letter OL11, about 9,592 tokens | `m2_summary.json` |

**Problems and fixes.**
- Version history from `m2_summary.json`: "v3 (19 Nov 2026): v2 plus (1) a whole-letter college and institute sweep, found when clustering showed the student's college still named in the body of OL14, OL15, OL16, OL23, OL27 and OL34, and (2) a date-of-birth rule that now requires a real date, because the first rule ate the words 'at the t' of the retirement clause in OL21 and OL36; a check now flags any placeholder glued to a word."
- The four scanned Wipro letters: "about 20% of their units (32 to 38 of about 160) contain garbled text, including parts of the non-compete clause ... OCR at 300 dpi instead of 200 did not help (tested on one page)". No repair was attempted (CLAUDE.md section 4).
- In OL14, OL30 and OL31 the table label "Designation" was masked as a person name, a harmless side effect; "HRA @60%" in OL26, OL30 and OL31 is not an e-mail and `verify.py` skips it explicitly (CLAUDE.md section 9).
- M2 cannot be re-run from this folder: it needs the unmasked letters. `verify.py` instead checks the shipped totals and scans the masked text for e-mail, URL, phone and honorific-plus-name patterns.

### 3.3 M3: clause inventory (stage 3a)

**Goal.** Let the development letters, not a fixed list, decide which clause types the bank must cover.

**What was built.** `Phase3_M3/code/inventory.py` (loading, vectorising, choosing k), `code/build_inventory.py` (clustering and the inventory), `code/embed_units.py` (an optional MiniLM embedding run), outputs `inventory.json`, `unit_assignments.json`, `cluster_names.json`, `summary.json`.

**How it works.** Only the 10 development letters are read. Units are normalised (lower case, digits to `#`, spaces collapsed) and deduplicated, so the four TCS letters do not dominate. Each unit becomes the document "heading . heading . text" (the heading counted twice), vectorised with TF-IDF over 1- and 2-grams (sublinear tf, English stop words, `min_df` 2, `max_df` 0.4), reduced to 80 dimensions with truncated SVD (seed 2026), normalised, and clustered by agglomerative clustering with average linkage on cosine distance. `choose_k` scans k from 20 to 60 in steps of 5 by silhouette score; the run uses k = 45.

*`Phase3_M3/code/inventory.py`, lines 40 to 52:*

```python
def vectorise(units):
    docs = [((u["heading"] or "") + " . ") * 2 + u["text"] for u in units]
    tf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=2, max_df=0.4, token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b")
    X = tf.fit_transform(docs)
    Z = normalize(TruncatedSVD(n_components=min(80, X.shape[1] - 1), random_state=2026).fit_transform(X))
    return tf, X, Z

def choose_k(Z, lo=20, hi=60, step=5):
    res = {}
    for k in range(lo, hi + 1, step):
        lab = AgglomerativeClustering(n_clusters=k, metric="cosine", linkage="average").fit_predict(Z)
        res[k] = float(silhouette_score(Z, lab, metric="cosine"))
    return res
```

For each cluster the builder records its size, templates, top terms (highest mean TF-IDF), top headings, the three units nearest the centroid and how many units each provisional keyword rule hit. A person was meant to name the clusters; the names in `cluster_names.json` say "named_by": "Claude (reading the clusters), 2026-11-19; not yet confirmed by a team member". Risk clusters were then grouped into 13 proposed clause types.

**Results** (source: `Phase3_M3/summary.json`, `inventory.json`).

| Item | Value |
|---|---|
| Units in the development letters | 1,048 |
| Unique units after deduplication | 574 ("45% are exact repeats of the same template text") |
| Clusters | 45 |
| Clusters by relevance | risk 21, benefit 11, information 6, administrative 6, artifact 1 |
| Unique units by relevance | risk 302, benefit 89, information 84, administrative 66, artifact 33 |
| Proposed clause types | 13 |

| Proposed clause type | Units | Development templates |
|---|---|---|
| confidentiality_and_ip | 46 | 3 |
| non_solicitation_and_non_compete | 18 | 2 |
| notice_period_and_termination | 48 | 6 |
| service_agreement_bond_and_cost_recovery | 57 | 6 |
| probation_training_and_confirmation | 28 | 4 |
| relocation_and_transfer | 22 | 3 |
| outside_employment | 18 | 3 |
| background_verification_and_documents | 51 | 4 |
| conditions_precedent_and_offer_withdrawal | 55 | 4 |
| data_privacy_consent | 9 | 2 |
| code_of_conduct | 4 | 3 |
| general_terms_and_governing_law | 37 | 3 |
| acceptance_and_joining_deadline | 17 | 3 |

How well the M1 keyword rules matched the clusters (share of a rule's hits that fall in clusters named for it; `inventory.json`, `provisional_rules_vs_clusters`): notice_period 1.0, bond_service 1.0, recovery_clawback 1.0, non_solicit 0.92, ip_ownership 0.77, non_compete 0.71, background_check 0.67, confidentiality 0.61, moonlighting 0.5, probation 0.5, relocation_transfer 0.38, termination 0.34. The summary calls termination, relocation and confidentiality "too broad" (for example "8 of its hits are the unfilled IP agreement template").

**Problems and findings.**
- Cluster C17 (33 units) is "the unfilled IP agreement template attached to the DXC letter (OL36), full of 'pls insert employee' placeholders". It is not the letter's terms. M5 marks these units in the prompt and refuses them as evidence (`unfilled_template_policy: exclude_evidence`), a default "pending the team's decision" (`Phase3_M5/README.md`).
- Thin development evidence: non-compete in one development template, bond in 3 unique units, clawback in 2 (`summary.json`, `thin_development_evidence`). These questions were drafted from the Phase 2 research, not discovered.
- Blind spot by design: clause types that occur only in test templates cannot appear in the inventory.
- The silhouette values from `choose_k` were not saved in any file, so the reason for k = 45 cannot be shown from the files.
- The optional MiniLM embedding run (`embed_units.py`) was not done: no `units_embeddings.npy` or `inventory_embeddings.json` exists.
- On Windows, the clustering check failed until `PYTHONUTF8=1` was set (Section 3.9, problem list).


### 3.4 M4: question bank 0.1 (built once)

**Goal.** One frozen bank of questions per party, each with options, a risk rule, values to extract, a legal basis with an enforceability factor L, and a hierarchy score that yields a weight. The bank is built once and every later run records its hash.

**What was built.** `Phase3_M4/bank/bank_0.1.json` (31 questions), `schema/question_bank.schema.json`, `code/hierarchy.py` (tier, weight, consensus, weighted kappa, party score), `code/build_bank.py` (assembly and freeze), `code/bank_validate.py` (schema plus rules), `code/timing.py` (RQ1 minutes log), `code/agent_legal_summary.py` and `code/agent_raters_summary.py` (summaries of the 21 November agent passes), `sources/legal_library.json`, `legal_check/` (pre-check, agent second pass, human review sheet), `ratings/` (three rater rounds and a blank human sheet), `rq1/` (matched subset, manual drafting brief, blind rating form and key), `drafting/` (Phase 2 inputs, the agent-drafted new questions, `agent_roles.md`).

**Structure of a question.** Each question has: `id` (E01 to E19 for the employee, R01 to R12 for the employer), `title`, `party`, `clause_type` (one of the 13 M3 types or `other`), `instructions`, `options` (each with `key`, `text`, `risky`), `none_key` (always last), `risk_mode` (`present_variant`: risky when the risky option is chosen; `absent`: risky when the letter is silent), `risk_rule`, `extract` (named values with type `money`, `duration` or `text` and a unit), `legal` (basis, effect, factor L, `law_as_of`, `predecessor_note`, library citations, checks, `human_reviewed`), `keywords` and regex `rules` (used by the keyword baseline), synthetic `examples`, an `intimation` (the plain-language message for the party), `provenance`, `hierarchy` (S, E, L, V with reasons), `weight` and `tier`. One example, E01, as stored (fields abridged):

```json
{
 "id": "E01",
 "title": "Post-employment non-compete",
 "party": "employee",
 "clause_type": "non_solicitation_and_non_compete",
 "instructions": "Does this text restrict the employee from working for a competitor or starting a competing business AFTER the employment has ended?",
 "options": [
  {"key": "A", "text": "yes, the restriction continues after the employment ends", "risky": true},
  {"key": "B", "text": "no, the restriction applies only while the employee is still employed", "risky": false},
  {"key": "N", "text": "this text does not address competing with the employer", "risky": false}
 ],
 "none_key": "N",
 "risk_mode": "present_variant",
 "extract": [{"name": "restraint_months", "type": "duration", "description": "length of the post-employment restriction", "unit": "months"}],
 "legal": {"factor": 0.4, "law_as_of": "law in force on 2026-11-20", "citations": ["L01", "L02", "L03", "L04"], "human_reviewed": false},
 "hierarchy": {"severity": {"value": 3}, "binds_after_exit": {"value": 1}, "enforceability": {"value": 0.4}, "variability": {"value": null}},
 "weight": 1.0,
 "tier": 1
}
```

(source: `Phase3_M4/bank/bank_0.1.json`, question E01; the `basis`, `effect`, `checks`, `keywords`, `rules`, `examples`, `intimation` and `provenance` fields are left out here for length.)

The 31 questions, their clause types and their risk modes:

| Id | Title | Risk mode | L (bank 0.1) | M4 pre-check verdict |
|---|---|---|---|---|
| E01 | Post-employment non-compete | present_variant | 0.4 | SUPPORTED |
| E02 | Post-employment non-solicitation | present_variant | 0.6 | SUPPORTED_WITH_CAVEAT |
| E03 | Bond or payment for leaving early | present_variant | 0.8 | CARRIED_OVER |
| E04 | Employer can end the job more easily than the employee | present_variant | 1.0 | UPDATED |
| E05 | Employer owns all the employee's work | present_variant | 1.0 | CARRIED_OVER |
| E06 | Employer can change terms unilaterally | present_variant | 1.0 | CARRIED_OVER |
| E07 | Withholding or forfeiting pay | present_variant | 0.7 | UPDATED |
| E08 | Uncapped liability or indemnity | present_variant | 1.0 | CARRIED_OVER |
| E09 | Confidentiality with no end date | present_variant | 1.0 | ABSENCE_CLAIM |
| E10 | Foreign law or foreign courts | present_variant | 1.0 | CARRIED_OVER |
| E11 | Probation with easier termination | present_variant | 1.0 | AGENT_PROPOSED_UNVERIFIED |
| E12 | Continuance depends on the employer's opinion of training | present_variant | 1.0 | AGENT_PROPOSED_UNVERIFIED |
| E13 | Transfer or relocation at the employer's discretion | present_variant | 1.0 | AGENT_PROPOSED_UNVERIFIED |
| E14 | Ban on all other work during employment | present_variant | 1.0 | SUPPORTED |
| E15 | Verification can end the job at any time | present_variant | 1.0 | AGENT_PROPOSED_UNVERIFIED |
| E16 | Offer can be withdrawn before joining | present_variant | 0.8 | AGENT_PROPOSED_UNVERIFIED |
| E17 | Broad consent to use and share personal data | present_variant | 0.8 | SUPPORTED_NOT_YET_IN_FORCE |
| E18 | Policy breach can end the job without notice | present_variant | 0.8 | AGENT_PROPOSED_UNVERIFIED |
| E19 | Offer lapses if not accepted or joined by a date | present_variant | 1.0 | AGENT_PROPOSED_UNVERIFIED |
| R01 | Relies on a post-employment restraint | present_variant | 0.8 | SUPPORTED |
| R02 | Confidentiality duty is missing | absent | 1.0 | ABSENCE_CLAIM |
| R03 | Intellectual property assignment is missing | absent | 1.0 | CARRIED_OVER |
| R04 | Employee can leave on very short notice | present_variant | 1.0 | UPDATED |
| R05 | Bond is missing its amount or period | present_variant | 0.7 | CARRIED_OVER |
| R06 | Employer's right to end the job is restricted | present_variant | 1.0 | UPDATED |
| R07 | No governing law or dispute clause | absent | 1.0 | CARRIED_OVER |
| R08 | No return-of-property clause | absent | 1.0 | ABSENCE_CLAIM |
| R09 | Employer has no right to transfer the employee | absent | 1.0 | AGENT_PROPOSED_UNVERIFIED |
| R10 | Employer has no restriction on other work | absent | 1.0 | SUPPORTED |
| R11 | Employer has no verification or withdrawal conditions | absent | 1.0 | AGENT_PROPOSED_UNVERIFIED |
| R12 | Employer has no personal data clause | absent | 1.0 | SUPPORTED_NOT_YET_IN_FORCE |

(source: `Phase3_M4/bank/bank_0.1.json`.) Eight questions are in `absent` mode (R02, R03, R07, R08, R09, R10, R11, R12) and 23 in `present_variant` mode.

**The hierarchy rule and the weight.** The rule is written in `hierarchy.py`, never typed by hand:

- Severity S: 1 information or paperwork; 2 unequal or costly terms with a limit; 3 money at stake or freedom to work restricted.
- Binds after exit E: 0 no, 1 yes.
- Tier 1 if S = 3, or S = 2 and E = 1; tier 2 if S = 2 and E = 0; tier 3 if S = 1.
- Weight **w = (S + E) / 4**, which gives four steps: 0.25, 0.5, 0.75, 1.0. The M4 summary notes this is "four (0.25, 0.5, 0.75, 1.0), not five as the design doc says".
- Party score **R(p) = 100 · Σ_q w_q · P_q · L_q / Σ_q w_q** over the questions of party p, with P_q = 1 for a risky answer, else 0.
- Variability V is computed later from labels, not judged.

*`Phase3_M4/code/hierarchy.py`, lines 9 to 21:*

```python
def tier(S, E):
    if S == 3 or (S == 2 and E == 1): return 1
    if S == 2 and E == 0: return 2
    return 3

def weight(S, E):
    return (S + E) / 4

def consensus(values):
    """Median for severity-like ordinal values, majority for binary. Ties go to the higher (more cautious) value."""
    c = Counter(values); top = max(c.values()); best = [v for v, n in c.items() if n == top]
    if len(best) == 1: return best[0]
    return max(best)
```

Consensus is the most frequent value with ties going to the higher (more cautious) value. Agreement between raters is Cohen's kappa, κ = (p_o − p_e) / (1 − p_e), with quadratic weights for severity (w_ij = (i − j)² / (k − 1)²) and no weights for binds-after-exit:

*`Phase3_M4/code/hierarchy.py`, lines 23 to 32:*

```python
def weighted_kappa(a, b, categories, weights="quadratic"):
    """Cohen's kappa for two raters over ordered categories; quadratic weights for ordinal data, none for nominal."""
    k = len(categories); idx = {c: i for i, c in enumerate(categories)}; n = len(a)
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b): obs[idx[x]][idx[y]] += 1.0 / n
    ra = [sum(r) for r in obs]; cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    def w(i, j): return 0.0 if i == j else ((i - j) ** 2 / (k - 1) ** 2 if weights == "quadratic" else 1.0)
    num = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k))
    den = sum(w(i, j) * ra[i] * cb[j] for i in range(k) for j in range(k))
    return None if den == 0 else 1 - num / den
```

**Validation and freeze.** `bank_validate.py` checks the JSON schema, then the rules the schema cannot express: unique ids and option keys, the none option last, a risky option in every `present_variant` question and none in `absent` questions, a known clause type, the id prefix matching the party, S in {1, 2, 3}, E in {0, 1}, weight equal to (S+E)/4, tier equal to the rule, L equal to `legal.factor`, at least one recorded legal check, and a frozen bank's hash equal to the SHA-256 (first 16 hex digits) of its content without `bank_hash` and `frozen`. Missing human review is a warning, not an error.

*`Phase3_M4/code/bank_validate.py`, lines 13 to 20:*

```python
def bank_hash(bank):
    body = {k: v for k, v in bank.items() if k not in ("bank_hash", "frozen")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

def validate(bank):
    errors, warnings = [], []
    for e in Draft202012Validator(json.load(open(SCHEMA))).iter_errors(bank):
        errors.append("schema: " + "/".join(map(str, e.absolute_path)) + ": " + e.message[:120])
```

*`Phase3_M4/code/bank_validate.py`, lines 35 to 49:*

```python
        h = q.get("hierarchy", {})
        try:
            S, E, L = h["severity"]["value"], h["binds_after_exit"]["value"], h["enforceability"]["value"]
            if S not in (1, 2, 3): errors.append(f"{i}: severity must be 1, 2 or 3")
            if E not in (0, 1): errors.append(f"{i}: binds_after_exit must be 0 or 1")
            if q.get("weight") != H.weight(S, E): errors.append(f"{i}: weight {q.get('weight')} is not (S+E)/4 = {H.weight(S, E)}")
            if q.get("tier") != H.tier(S, E): errors.append(f"{i}: tier {q.get('tier')} does not follow the rule ({H.tier(S, E)})")
            if q.get("legal", {}).get("factor") != L: errors.append(f"{i}: enforceability differs from legal.factor")
        except (KeyError, TypeError):
            errors.append(f"{i}: hierarchy incomplete")
        lg = q.get("legal", {})
        if not lg.get("checks"): errors.append(f"{i}: no legal check recorded")
        if not lg.get("human_reviewed"): warnings.append(f"{i}: legal basis not reviewed by a person")
    if bank.get("frozen") and bank.get("bank_hash") != bank_hash(bank): errors.append("frozen bank: hash does not match its content")
    if not bank.get("human_review_complete"): warnings.append("bank: human review is not complete")
```

`build_bank.py` converts the Phase 2 questions (updating E07, E04, R04 and R06 for the labour codes), adds the drafter's 13 new questions, attaches the M4 hierarchy consensus and the legal pre-check, validates, sets `frozen` and the hash, validates again, and writes the file.

**Results** (source: `Phase3_M4/reports/m4_summary.json` unless stated).

| Item | Value |
|---|---|
| Questions | 31 (19 employee, 12 employer) |
| Origin | 14 Phase 2 reused, 4 Phase 2 updated, 13 new in Phase 3 |
| Clause types with a question | 13 of 13 |
| Tiers | tier 1: 15, tier 2: 13, tier 3: 3 |
| Weights | 1.0: 6, 0.75: 9, 0.5: 14, 0.25: 2 |
| Bank hash | `a7e27eb2ff0ea5da`, `frozen: true`, `human_review_complete: false` |
| Derived weights vs Phase 2 judgment weights | Spearman 0.53 over the 18 reused questions ("Phase 2 had six distinct judgment weights (0.4 to 0.9), the rule gives three (0.5, 0.75, 1.0)") |
| Legal pre-check verdicts | SUPPORTED 4, SUPPORTED_WITH_CAVEAT 1, SUPPORTED_NOT_YET_IN_FORCE 2, UPDATED 4, CARRIED_OVER 8, ABSENCE_CLAIM 3, AGENT_PROPOSED_UNVERIFIED 9 |
| Bases supported by a source retrieved in M4 | 7 of 31; 24 need a person |
| Law changed since Phase 2 | E07 (Payment of Wages Act 1936 replaced by Code on Wages 2019 ss.17 to 24); E04, R04, R06 (Industrial Relations Code replaced the Industrial Disputes Act and Standing Orders Act) |
| Not yet in force | E17 and R12 rest on the DPDP Act, whose main obligations start on 13 May 2027 |
| Validator, run for this report | 31 questions, 0 errors, 32 warnings (31 bases not reviewed by a person, plus "human review is not complete") (`verify.py`, 21 Nov 2026) |

**Hierarchy ratings: two rounds, both by model raters.**

| Round | Raters | What each saw | Severity κ (mean, quadratic) | Binds-after-exit κ (mean) | Used in the bank? | Source |
|---|---|---|---|---|---|---|
| M4 (2026-11-20) | A "HR practitioner (employee-side view)", B "employment lawyer", C "employer-side compliance officer"; all Claude, one model family | A: question text; B: question and legal basis; C: question and development-letter examples | 0.74 (pairs A-B 0.885, A-C 0.720, B-C 0.627) | 0.96 (A-B 1.0, A-C 0.936, B-C 0.936) | **Yes**: this consensus gives the bank's weights and tiers; 9 questions had a disagreement | `ratings/hierarchy_ratings.json` |
| Second pass (2026-11-21) | Three blind agents: Claude Sonnet, Claude Opus, Claude Haiku | qid, party, title, instructions and the scale; no files | 0.67 (haiku-opus 0.510, haiku-sonnet 0.644, opus-sonnet 0.844) | 0.91 (0.871, 0.936, 0.936) | **No**: the bank hash is unchanged | `ratings/agent_raters_2026-11-21/summary.json` |

The second-pass consensus differs from the bank on 7 questions, all towards higher severity: E05 (w 0.75 to 1.0), E06 (0.5 to 0.75, tier 2 to 1), E14 (0.5 to 0.75), E15 (0.5 to 0.75), E16 (0.5 to 0.75), R07 (0.5 to 0.75, tier 3 to 1), R09 (0.25 to 0.5, tier 3 to 2). Raters disagreed on 11 questions in that round. Both files state that raters from one model family are "not evidence of reliability".

**Legal checking: three passes.**

| Pass | Who | Date | What it did | Result | Applied to bank 0.1? | Source |
|---|---|---|---|---|---|---|
| 1. Pre-check | One Claude agent ("legal pre-checker"); `checker_is_same_model_family_as_drafter: true` | 2026-11-20 | Compared each claim with the 20-entry library | Verdict counts above; 7 of 31 supported by a retrieved source | Yes (its verdict is in `legal.checks`) | `legal_check/legal_precheck.json` |
| 2. Second pass | Four Claude agents, each file says "reviewer": "Claude Opus 5.5 agent", "human": false; groups g1_proposed (E11 E12 E13 E15 E16 E18 E19 R09 R11), g2_labour_dpdp (E04 E07 E17 R04 R06 R12), g3_carried_absence (E03 E05 E06 E08 E09 E10 R02 R03 R05 R07 R08), g4_supported (E01 E02 E14 R01 R10); not shown the M4 verdicts | 2026-11-21 | Fetched primary sources and quoted provisions | 5 confirmed, 26 changed, 0 rejected; factor changed on 11 (E05 E06 E07 E08 E10 E11 E14 E15 E17 R01 R10); 4 rows without a fetched primary source (E16 R06 R07 R08) | **No** | `legal_check/agent_review_2026-11-21/summary.json` and `g1` to `g4` |
| 3. Human review | One person, "K.V." | 2026-11-21 | Reviewed E07, E08, E09, E10, E11, E12, E13 and R05; every row `source_checked: true`, `decision: changed`, with a per-row `minutes` field | L lowered on 7 questions (E07 0.7 to 0.6; E08, E09, E10 1.0 to 0.9; E11, E12, E13 1.0 to 0.8); R05 basis rewritten, L stays 0.7. Minutes recorded per row: 15, 37, 27, 7, 16, 20, 24, 20 (166 in total) | **No**: used only in the RQ4 supplement (Section 4.6) | `legal_check/human_review_sheet.json` (original kept as `human_review_sheet_before_human_2026-11-21.json`) |

Selected findings of the agent second pass, from the findings log (`docs/findings_local.md`, 2026-11-21): the majority in Krishan Murgai (SC 1980) "expressly did not decide s.27"; the post-employment rule rests on A.P. Sen J's concurrence and Percept D'Mark v Zaheer Khan (SC 2006); R01's factor 0.8 contradicted E01's 0.4 for the same restraint (the agent proposed 0.4 for R01). It also found that IR Code s.2(zr) "worker" includes technical and clerical work, so library note L08 ("most IT staff outside") "appears wrong", with the caveat that the gazette quote was "NOT independently verified: TLS error"; and that Vijaya Bank v Narnaware (SC 2025) held a minimum-service bond is not a s.27 restraint.

The library after K.V.'s review (`sources/legal_library.json`) has 21 entries (L01 to L21). It gained L21 (Industrial Relations Code 2020, ss.2(zr), 28(1), First Schedule item 1), and L20 was narrowed from "State Shops Acts" to the Karnataka Shops and Commercial Establishments Act 1961, "though 10 bank questions cite L20 generically" (findings log). The pre-review library is kept as `legal_library_before_human_2026-11-21.json` (20 entries). Two consolidated files, `human_review_sheet_consolidated_E07_E13_E12.json` and `legal_library_consolidated_E07_E13_E12.json`, sit in the project root; the library copy says it "integrates reviewed research for questions E07-E13 dated 2026-11-21". The files do not say who assembled them.

**RQ1 material.** `rq1/matched_subset.json` draws 4 of the 9 new employee questions and 2 of the 4 new employer questions with seed 2026 (E12, E15, E16, E17, R09, R12). `rq1/manual_drafting_brief.json` is the brief for a person who would draft these from scratch; `rq1/blind_rating_form.json` has 12 shuffled versions (seed 7) to be rated 1 to 5 on clarity, legal correctness and usefulness, with the key in `blinding_key.json`. "The manual versions do not exist yet, so the text for those rows is empty." `reports/timing.jsonl`, which `timing.py` would write, does not exist: no minutes were logged. RQ1 is not measured.

**Problems and decisions.**
- No human reviewers existed, so M4 "was done by Claude model agents" (CLAUDE.md section 4). The bank is frozen but not human-reviewed; the `review_status` field says "the freeze is not a review".
- Five design steps ended as four weight steps (rule arithmetic).
- R08 (return of property) "matches no clause cluster and probably cannot be evaluated" (`m4_summary.json`). In the end the labels gave R08 two distinct test-template answers, so M7 counted it as evaluable (Section 4.2).
- The new questions' keyword rules are "untested regexes written by the agent", and their examples are synthetic.
- On 2026-11-21 the user chose an RQ4 supplement with K.V.'s factors instead of rebuilding the bank (findings log). Bank 0.1 and the official results are untouched; `verify.py` still rebuilds hash `a7e27eb2ff0ea5da` because `build_bank.py` reads the pre-check, not the human sheet.

### 3.5 M5: reason and check (stages 4 and 5)

**Goal.** For each letter, get an answer to every bank question from a hosted model, with exact quotes and values, then check each answer and route doubtful ones to review.

**What was built.** `Phase3_M5/code/prompts.py` (94 lines), `backends.py` (95), `run_stage45.py` (236), `check.py` (130), `parsers.py` (73), `report.py` (38), `config/m5_config.json`, `tests/test_m5.py` (24 tests per the findings log; 24 `def test` functions in the file), `runs/` (raw replies and run records), `reports/`.

**Prompt.** The system prompt (version 5.1) sets eight rules: answer only from the letter; choose exactly one option and the "not addressed" option when the letter is silent; quote exactly from one unit, at most 40 words; copy values as written without converting; treat bracketed placeholders as removed data; do not guess garbled text; ignore units marked UNFILLED TEMPLATE; reply with JSON only. The model is never told which option is risky. The letter comes first and the questions after it, so a provider's prefix caching can reuse the letter.

*`Phase3_M5/code/prompts.py`, lines 15 to 23:*

```python
def letter_block(letter_id, units, excluded=(), headings=True):
    out, head = [f"LETTER {letter_id} (masked)"], object()
    for u in units:
        if headings and u["heading"] != head:
            head = u["heading"]
            if head: out.append(f"== {head} ==")
        tag = " [UNFILLED TEMPLATE: not this letter's terms]" if u["id"] in excluded else ""
        out.append(f"[{u['id']}]{tag} {u['text']}")
    return "\n".join(out)
```

*`Phase3_M5/code/prompts.py`, lines 47 to 55:*

```python
# Combined mode (the default since 2026-11-21, the user's choice): ONE call per letter per run answers every question, so each letter is sent k times
# in total instead of k x questions. Trade-off: answers in one reply can influence each other; state it as a method choice.
SYSTEM_COMBINED = SYSTEM.replace("and then one question about it.", "and then several questions about it. Answer every question independently, as if it were the only one.")

def build_combined_prompt(letter_id, units, qs, excluded=(), headings=True):
    qtext = "\n\n".join(question_block(q).rsplit("\n", 1)[0] for q in qs)     # each block minus its own 'Reply with JSON' line
    tail = ('Reply with ONE JSON object whose keys are the question ids (' + ", ".join(q["id"] for q in qs) + '); each value is '
            '{"option": "<key>", "values": [{"name": "<value name>", "text": "<text as written or null>"}], "evidence": [{"unit_id": "U012", "quote": "<exact words>"}], "reason": "<at most 40 words>"}')
    return SYSTEM_COMBINED, letter_block(letter_id, units, excluded, headings) +"\n\n" + qtext + "\n\n" + tail
```

**Runner.** `run_stage45.py` loads the bank, split, manifest and the excluded DXC units, refuses test letters unless both `--allow-test` and `ALLOW_TEST=1` are present (and logs every use), plans tasks, runs them (resumable: a saved call is never repeated), saves every raw reply before any check, splits a combined reply into per-question files, and writes a run record with model, temperature, k, bank hash, split hash, prompt version and hash, code hash and the settings that the freeze compares.

*`Phase3_M5/code/run_stage45.py`, lines 43 to 50:*

```python
def guard_test(letters, ctx, args, run_id):
    hit = [l for l in letters if l in ctx["sets"]["test"]]
    if not hit: return
    if not (args.allow_test and os.environ.get("ALLOW_TEST") == "1"):
        sys.exit(f"REFUSED: {hit} are TEST letters. They are scored once, at milestone 7. To override deliberately: --allow-test and ALLOW_TEST=1.")
    (HERE / "runs").mkdir(exist_ok=True)
    with open(HERE / "runs/test_access.log", "a") as f: f.write(f"{ts()} run={run_id} letters={hit}\n")
    print("WARNING: running on test letters; logged in runs/test_access.log")
```

**Backend and rate limits.** `backends.py` holds `GeminiBackend` (Google `google-genai` client, JSON mime type, optional schema, `thinking_level`) and `MockBackend` (a keyword-rule stand-in used only to test the pipeline; a mock run writes a report with a warning field). The retry loop was rewritten during the free-tier problems of 21 November:

*`Phase3_M5/code/backends.py`, lines 79 to 93:*

```python
    def generate(self, system, user, temperature, context=None, schema=None):
        cfg = self._config(system, temperature, schema); last = None
        for attempt in range(self.retries):
            try:
                r = self.client.models.generate_content(model=self.model, contents=user, config=cfg)
                um = getattr(r, "usage_metadata", None)
                return {"text": r.text or "", "usage": {"input_tokens": getattr(um, "prompt_token_count", None), "output_tokens": getattr(um, "candidates_token_count", None),
                        "thinking_tokens": getattr(um, "thoughts_token_count", None)}, "model": self.model, "model_version": getattr(r, "model_version", None)}
            except Exception as e:
                # a DAILY quota will not recover by retrying (the free tier allows 20 requests per model per day): stop the run; it resumes from raw_calls/ with the same --run-id
                if "400 INVALID_ARGUMENT" in str(e)[:40]: raise     # a bad request fails the same way every time: do not spend quota retrying it
                if "PerDay" in str(e) or "per day" in str(e): raise SystemExit("STOPPED: the daily Gemini quota is used up (429 RESOURCE_EXHAUSTED, requests per day). Finished calls are saved; re-run with the same --run-id after the reset.")
                d = re.search(r"retryDelay.{0,6}?(\d+(?:\.\d+)?)s", str(e))     # per-minute limits: wait as long as the API asks (free tier)
                last = e; time.sleep(min(120, float(d.group(1)) + 2) if d else min(60, 2 ** attempt + random.random()))
        raise RuntimeError(f"Gemini call failed after {self.retries} tries: {type(last).__name__}: {str(last)[:200]}")
```

**Quote check.** A quote is normalised (NFKC, curly quotes and dashes to plain, the rupee sign and the TCS backtick to "rs", case folded, spaces collapsed). It must occur in the cited unit (`exact`), or after also dropping punctuation (`normalised`). If it occurs only in another unit, the status is `exact_other_unit` or `normalised_other_unit` and the answer is flagged. Otherwise rapidfuzz `partial_ratio` at threshold 90 gives a flagged `fuzzy` match; below that the quote is `not_found`, which fails the answer.

*`Phase3_M5/code/check.py`, lines 9 to 32:*

```python
def ws_norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    for a, b in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"), ("\u20b9", "rs "), ("`", "rs ")):
        s = s.replace(a, b)
    s = re.sub(r"\brs\.", "rs", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip().casefold()

def loose(s):
    return re.sub(r"[^a-z0-9]+", " ", ws_norm(s)).strip()

def find_quote(quote, units, cited_id, fuzzy_threshold=90):
    """units: {id: text}. Returns (status, found_in, score). status: exact | normalised | exact_other_unit | normalised_other_unit | fuzzy | not_found."""
    q1, q2 = ws_norm(quote), loose(quote)
    if not q2: return "not_found", None, 0.0
    order = ([cited_id] if cited_id in units else []) + [u for u in units if u != cited_id]
    for level, f, q in (("exact", ws_norm, q1), ("normalised", loose, q2)):
        for uid in order:
            if q in f(units[uid]):
                return (level if uid == cited_id else level + "_other_unit"), uid, 100.0
    best, best_id = 0.0, None
    for uid in order:
        s = fuzz.partial_ratio(q2, loose(units[uid]))
        if s > best: best, best_id = s, uid
    return ("fuzzy", best_id, best) if best >= fuzzy_threshold else ("not_found", best_id, best)
```

**Value parsers.** The model copies a value as written; the parsers turn it into a number. Money handles the rupee sign, `Rs.`, `INR`, the backtick, `/-`, Indian digit grouping (for example 1,50,000 or 12,00,000), lakh/lac, crore, thousand, and amounts in words. Durations handle "90 days", "one (1) year", "three months", converted to the unit the question asks for (1 month = 30 days, 1 year = 365 days or 12 months). A parsed value must be found again in the cited unit (`value_not_in_quote` fails the answer if not), and is flagged `value_outside_quote` if it is in the unit but not in the quote itself.

*`Phase3_M5/code/parsers.py`, lines 23 to 44:*

```python
_MARK = r"(?:₹|`|rs\.?|inr|rupees?)"
_AMT = re.compile(r"(" + _MARK + r"\s*)?(\d[\d,]*(?:\.\d+)?)\s*(?:/-)?\s*(crores?\b|cr\b|lakhs?\b|lacs?\b|thousand\b|k\b)?", re.I)
_MONEY_UNIT = {"crore": 1e7, "crores": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "thousand": 1e3, "k": 1e3}

def parse_money_all(text):
    """All rupee amounts in the text. A bare number counts only if it has a rupee marker, comma grouping, 4 or more digits, or a lakh/crore unit."""
    out = []
    for m in _AMT.finditer(text or ""):
        raw = m.group(2).replace(",", "")
        if raw.count(".") > 1: continue
        try: v = float(raw)
        except ValueError: continue
        unit = (m.group(3) or "").lower()
        if not (m.group(1) or "," in m.group(2) or len(raw.split(".")[0]) >= 4 or unit): continue
        out.append(v * _MONEY_UNIT.get(unit, 1))
    if not out:
        n = words_to_number(text or "")
        if n is not None and n >= 100: out.append(n)
    return out

def parse_money(text):
    r = parse_money_all(text); return r[0] if r else None
```

**Consistency and flags.** One consistency rule is coded: for E04, option A ("employer's notice shorter") must agree with the extracted notice days. Three threshold flags are reported but never scored, because the thresholds are an open decision: probation over 6 months (E11), acceptance deadline under 7 days (E19), employee notice under 30 days (R04).

**Aggregation and review routing.** With k runs, the answer is the modal option over valid runs; agreement = (number of runs giving the modal option) / k, where an invalid run counts against agreement. An answer goes to review if any run is invalid, agreement is below 2/3 (threshold 0.66), or the representative run failed a check.

*`Phase3_M5/code/check.py`, lines 111 to 126:*

```python
def aggregate(runs, q, k, agreement_threshold=0.66):
    """runs: list of {'tag','parsed','parse_errors','check'}; tags r0..r(k-1) are the repeated runs, 't0' the temperature-0 run.
    The answer is the modal option over the k repeated runs; agreement = modal count / k (an invalid run counts against agreement)."""
    rep = [r for r in runs if r["tag"].startswith("r")]
    good = [r for r in rep if r.get("parsed") and r["check"]["option_ok"]]
    counts = Counter(r["parsed"]["option"] for r in good)
    reasons = []
    if not counts:
        return {"option": None, "agreement": 0.0, "review": True, "review_reasons": ["no_valid_run"], "values": {}, "evidence": [], "reason": None, "failures": [], "flags": [], "n_valid": 0}
    modal, n = max(counts.items(), key=lambda kv: (kv[1], -[o["key"] for o in q["options"]].index(kv[0])))
    agreement = n / k
    cand = [r for r in good if r["parsed"]["option"] == modal]
    rep_run = next((r for r in cand if not r["check"]["failures"]), cand[0])
    if len(good) < len(rep): reasons.append("some_runs_invalid")
    if agreement + 1e-9 < agreement_threshold: reasons.append("low_agreement")
    if rep_run["check"]["failures"]: reasons += ["check_failed:" + f for f in rep_run["check"]["failures"]]
```

With k = 1 (the final setting), agreement is always 1.0 for a valid answer and 0.0 for an invalid one, so review routing rests on the checks alone (`config/m5_config.json`, `_k1`).

**Runs.** Every run that reached the API on the evaluated pipeline is listed here (source: each run's `run_record.json` and report).

| Run id | Date and time | Model | Letters | Questions | k, T | Calls | Purpose | Key figures |
|---|---|---|---|---|---|---|---|---|
| `20261121_134243` | 2026-11-21 13:42 to 13:46 | `gemini-3.7-flash` | OL14, OL17 (development) | E03, E04, E07, E11 | 3, 0.7; no thinking cap | 6 | Pilot | JSON valid 100%; 7 of 7 quotes verbatim; 9 of 9 values parsed; agreement 1.0 on 7 answers, 0.67 on 1 (OL14 E11); review rate 0; tokens 51,834 input, 3,992 output, 40,516 thinking; 643.5 s of call time (`reports/m5_dev_report.json`) |
| (no id) | 2026-11-21 17:23 | `gemini-3.7-flash` requested | development | not recorded | not recorded (config then: combined, k = 3, T = 0.7) | 0 | Full development pass attempt | Returned 0 calls: 429 RESOURCE_EXHAUSTED, "GenerateRequestsPerDayPerProjectPerModel-FreeTier" (findings log) |
| `check_OL14_lite_k1` | 2026-11-21 18:49 | `gemini-3.5-flash-lite` | OL14 | 31 | 1, 0.7 | 1 | Format check of the 31-question call without a schema | JSON valid 100%; 27 evidence items, quotes verbatim 96.3% (1 fuzzy); values parsed 85.7% (12 of 14); review rate 9.68% (3 of 31: 2 evidence missing, 1 value unparseable); 12,936 input and 3,625 output tokens; 17.9 s (`reports/m5_check_OL14_lite_k1_report.json`). "Format check only, not a result of the evaluated model" |
| `freeze_record_k1` | 2026-11-21 19:17 | `gemini-3.6-flash` | OL14 | 31 | 1, 0.0 | 0 | `--record-only` record for the first freeze | No calls; superseded |
| `test_k1_g36` | 2026-11-21 19:17 | `gemini-3.6-flash` | 17 test letters | 31 | 1, 0.0 | 0 completed | First test run | Logged in `runs/test_access.log`; quota ran out "with 0 test answers" (findings log); no run folder kept |
| `freeze_record_k1_lite` | 2026-11-21 19:18 | `gemini-3.5-flash-lite` | OL14 | 31 | 1, 0.0 | 0 | `--record-only` record for the final freeze | No calls; this is what `freeze.py` read |
| `test_k1_lite` | first started 19:18 (access log), resumed 19:24 (run record `started` 19:24:21), finished 19:25:03 | `gemini-3.5-flash-lite` (`model_version` in all 17 raw calls: `gemini-3.5-flash-lite`) | 17 test letters | 31 | 1, 0.0; thinking LOW; no schema | 17 | **The scored test run** | See below |

Results of the scored test run `test_k1_lite` (source: `Phase3_M5/reports/m5_test_report.json`):

| Measure | Value |
|---|---|
| Calls / answers | 17 / 527 (17 letters × 31) |
| JSON valid rate (per answer) | 95.26% (25 answers malformed: OL16 18, OL24 7) |
| Evidence items | 289 |
| Quote verbatim rate (exact or normalised, cited unit) | 79.58% (exact 74.74%) |
| Quotes fuzzy / not found / in another unit | 13 / 46 / 0 |
| Values extracted / parse rate / in quote / in cited unit | 118 / 82.2% / 75.42% / 77.12% |
| Agreement distribution | 1.0: 502 answers; 0.0: 25 (the malformed ones) |
| Review rate | 15.75% (83 of 527) |
| Review reasons | quote not found 46; no valid run 25; value not in quote 6 (probation_months 5, period_months 1); value unparseable 9 (period_months 4, restraint_months 4, probation_months 1); evidence missing 1 |
| Review by read mode | digital 59 of 341; ocr 24 of 186 |
| Tokens | 161,429 input, 49,574 output, thinking not reported (0) |
| Total call latency | 272.2 s |
| Cost | not computed (`cost_usd: null`; prices were never set in the config; the run was on the free tier) |

The malformed answers were valid JSON at the level of the whole reply but broke the per-question format: in OL16, 15 answers had `values` that were not a list, 2 had neither `values` nor `evidence` as lists, and 1 had `evidence` not a list; in OL24, 7 answers had `evidence` not a list (counted for this report from the `parse_errors` field of `Phase3_M5/runs/test_k1_lite/raw/OL16/*/r0.json` and `raw/OL24/*/r0.json`). These rows have no option and count as wrong in M7.

**Problems met, and fixes** (source: `docs/findings_local.md` and `config/m5_config.json` unless stated).

| Problem | What happened | Fix or consequence |
|---|---|---|
| Free tier | On 21 Nov the user chose the free tier of the Gemini API. Google's unpaid terms (read 19 Nov) allow submitted content to be used to improve products and read by reviewers | Only masked text is ever sent (CLAUDE.md rule 2); the pilot on OL14 and OL17 already ran on the free tier and goes into the privacy section and limitations |
| Per-call cost of one-question calls | The design sent each letter 124 times (31 questions × (3 runs + 1 temperature-0 run)) | User's decision: one call per letter per run answers all questions (`combined: true`); development pass estimate fell from about 1,240 calls and 7.4M input tokens to 30 calls and about 319k (estimate). Cross-question influence is untested and is a stated limitation |
| Thinking tokens | The pilot spent 40,516 thinking tokens against 3,992 output tokens | User's choice: `thinking_level` LOW. Its effect on answers is untested |
| Daily quota (429) | The dev pass at 17:23 returned 0 calls: 20 generate requests per day per model on the free tier, retry in about 19.6 h. The quota error named `gemini-3.8-flash` although `gemini-3.7-flash` was requested | Runner now stops at once on a daily-quota error (resumable with the same `--run-id`), records the served `model_version` per call, and has a 10-minute HTTP timeout |
| Model aliases | Probe of 5 models (one tiny call each): `gemini-3.8-flash` exhausted (`gemini-3.7-flash` is an alias in that bucket); `gemini-3.6-flash` OK; `gemini-3.5-flash` served by `gemini-3.6-flash`; `gemini-3.5-flash-lite` OK; `gemini-2.5-flash` 400 INVALID_ARGUMENT | User's choice: evaluated model switched to `gemini-3.6-flash`, backups `gemini-3.5-flash-lite` and `gemini-3.8-flash` |
| Schema too large | The 31-question combined JSON schema was rejected: 400 "schema produces a constraint that has too many states" (the 4-question pilot never hit it) | `combined_response_schema: false`: JSON mode without a schema; `check.py` validates every answer and invalid ones go to review |
| Retries burned quota | "failed and retried requests count against the 20/day" | 400 errors are no longer retried; retries wait for the API's `retryDelay` |
| Per-minute limit | Parallel calls hit a per-minute limit | `workers: 1` |
| `gemini-3.6-flash` quota exhausted | The quota was "shared by the user's new key: same project" and ran out with 0 test answers | Re-frozen on `gemini-3.5-flash-lite` at 19:18 (user wanted results the same day); the 3.6 freeze kept as `Phase3_M7/reports/freeze_record_superseded_g36.json` |
| k = 3 would not fit the quota | 17 letters × 3 runs exceeds one day's 20 calls | User's choice (option 1, results today): k = 1 at temperature 0; agreement becomes uninformative |
| One 503 during the test run | A server error interrupted the run | Resumed with the same run id (two entries in `runs/test_access.log`, 19:18:35 and 19:24:19) |
| Mock backend crash | Phase 2 rule patterns can be a list of regexes that must all match (R05); `MockBackend` crashed | `_hit` helper added; real runs never use the rules (`Phase3_M6/UPDATES_FOR_CLAUDE_MD.md`) |

**Model sequence.** `gemini-3.7-flash` (pilot) → `gemini-3.6-flash` (after the 3.7/3.8 quota ran out; frozen at 19:17; quota ran out before any test answer) → `gemini-3.5-flash-lite` (re-frozen 19:18; the only model whose test answers exist). The pilot on 3.7-flash "is background only for the new model" (findings log).

**Prompt identity across runs.** `prompt_version` stayed "5.1" throughout, but `prompt_hash` changed from `4fe4eb6f78af` (pilot) to `d0dba7233c7e` (check run, both freezes and the test run), and `prompt_hash()` covers `SYSTEM_NO_BANK`, which was added after the pilot; other changes to the prompt text are not recorded. Code hashes: `b0839592e16a` (pilot), `d2d7a26334b3` (check run), `cb6a88d6e2b8` (both freezes and the test run). The pilot therefore did not use the frozen prompt or code.

**What was not done in M5.** The full development pass (no development run on the evaluated model exists); the k = 3 runs; the temperature-0 single-run ablation (dropped by the user); the `no_headings` and `no_bank` ablation runs (the code exists, no run was made); a cost figure.


### 3.6 M6: labels (made by Claude agents, provisional)

**Goal (design).** Two human annotators label all 17 test letters, one labels the 10 development letters, a model pre-fills suggestions (from a model other than the evaluated one), annotators check and correct them, six letters are labelled blind to measure anchoring, and a third person adjudicates disagreements (`Phase3_M6/README.md`, `ANNOTATION_GUIDE.md`).

**What happened.** The user had no annotators. On 21 November the user started the agent protocol in `Phase3_M6/AGENT_LABELLING_PROTOCOL.md`, under which every label is made by a fresh Claude subagent and is flagged provisional everywhere (CLAUDE.md section 7). No pre-fill was used.

**What was built.** `code/common.py`, `make_label_sheets.py`, `plan_agent_labelling.py`, `propagate_labels.py`, `label_agreement.py`, `apply_adjudication.py`, `finalize_labels.py`, `audit_sample.py`, `audit_report.py`, `rq4_sheet.py`; `ANNOTATION_GUIDE.md`; `AGENT_LABELLING_PROTOCOL.md`; `tests/test_m6.py` (10 tests per the findings log); outputs in `labels/`, `sheets/AGENT-A/` (27 sheets), `sheets/AGENT-B/` (7 sheets), `reports/`, `audit/`, `audit_agent/`, `rq4/`.

**The labelling protocol.** The rules for the agents:
- Work in a fresh session that has not seen Gemini answers, M5 runs or reports, the findings log, the bank's hierarchy scores or other agents' labels.
- Read only the masked unit text (`reference/units_text/OLxx.txt`) and follow `ANNOTATION_GUIDE.md`. Hint units are keyword matches; "no hint does NOT mean the letter is silent".
- Never guess garbled OCR text; say so in the comment.
- Use status `agent`, or `unclear` with a comment when the question is ambiguous for the letter.

Each row's label holds `option`, `values` (plain numbers: rupees, or durations in the question's unit), `evidence_units`, `comment` and `status`. The guide's rules include: "not addressed" only after reading the whole letter including annexures; for several values record the standard case and note the others; "up to Rs X" records X; unfilled template text is not a term.

**Step 1: plan.** A letter is a sibling of a reference letter in the same template if at least 40% of its units are word-for-word identical; otherwise it becomes a new reference. Digital letters are tried as references first.

*`Phase3_M6/code/plan_agent_labelling.py`, lines 12 to 27:*

```python
def make_plan(ctx):
    units = {l: C.load_units(ctx["root"], l) for l in ctx["manifest"] if ctx["manifest"][l]["in_running_example"]}
    own, sib = [], []
    for s in ("development", "test"):
        by = {}
        for t, l in ctx["sets"][s]: by.setdefault(t, []).append(l)
        for t, ls in sorted(by.items()):
            ls = sorted(ls, key=lambda l: (C.read_mode(ctx["manifest"][l]) != "digital", l)); refs = []
            for l in ls:
                best, bref = 0.0, None
                for r in refs:
                    rset = {norm(u["text"]) for u in units[r]}; share = sum(norm(u["text"]) in rset for u in units[l]) / len(units[l])
                    if share > best: best, bref = share, r
                if bref and best >= 0.40: sib.append({"letter": l, "reference": bref, "exact_unit_share": round(best, 2), "set": s, "template": t, "read_mode": C.read_mode(ctx["manifest"][l])})
                else: refs.append(l); own.append({"letter": l, "set": s, "template": t, "read_mode": C.read_mode(ctx["manifest"][l])})
    return {"own": own, "siblings": sib, "rows_to_label_by_hand": len(own) * len(ctx["qids"]), "rows_propagated_then_checked": len(sib) * len(ctx["qids"])}
```

The plan (`labels/agent_plan.json`) gives 13 reference letters to label by hand (403 rows: OL14, OL17, OL18, OL27, OL36, OL49 for development; OL01, OL04, OL16, OL21, OL24, OL26, OL38 for test) and 14 siblings to propagate (434 rows).

**Step 2: label the references.** AGENT-A labelled all 403 rows of the 13 reference letters. Per the findings log, the work was "split across 4 parallel AGENT-A subagents, not one session".

**Step 3: propagate inside a template.** Each reference unit is aligned to the sibling (exact text first, then rapidfuzz ratio of at least 90). A row is copied only if every evidence unit is found; a near match is not enough when the question extracts values (the numbers may differ). A "not addressed" row is sent back if the sibling has an unmatched unit that hits the question's keywords or rules.

*`Phase3_M6/code/propagate_labels.py`, lines 41 to 58:*

```python
    for r in ref_sheet["rows"]:
        q = ctx["Q"][r["qid"]]; lab = r["label"]; new = json.loads(json.dumps(r)); new["prefill"] = None; reasons = []
        if lab["option"] is None: raise SystemExit(f"reference row {ref_sheet['letter']} {r['qid']} is not labelled")
        if lab["evidence_units"]:
            ev = []
            for e in lab["evidence_units"]:
                mp = mapping.get(e)
                if not mp: reasons.append(f"evidence {e} not found in sibling")
                else:
                    ev.append(mp[0])
                    if mp[1] == "near" and q["extract"]: reasons.append(f"evidence {e} only nearly matches: values may differ")
            if not reasons: new["label"] = {"option": lab["option"], "values": lab["values"], "evidence_units": ev, "comment": f"propagated from {ref_sheet['letter']}", "status": "propagated"}
        else:
            new_hits = [u["id"] for u in unmatched if hits(q, u["text"])]
            if new_hits: reasons.append("sibling has units absent from the reference that match the question: " + ",".join(new_hits[:5]))
            else: new["label"] = {"option": lab["option"], "values": lab["values"], "evidence_units": [], "comment": f"propagated from {ref_sheet['letter']}", "status": "propagated"}
        if reasons:
            new["label"] = {"option": None, "values": {k: None for k in lab["values"]}, "evidence_units": [], "comment": "", "status": "needs_manual"}; new["propagation_flags"] = reasons
```

Propagation results (source: `Phase3_M6/reports/propagation_report.json`):

| Sibling | Reference | Propagated | Sent back (needs manual) | Unmatched units / units |
|---|---|---|---|---|
| OL15 | OL14 | 31 | 0 | 0 / 153 |
| OL23 | OL14 | 31 | 0 | 0 / 153 |
| OL34 | OL14 | 22 | 9 | 15 / 150 |
| OL22 | OL18 | 31 | 0 | 0 / 28 |
| OL07 | OL04 | 31 | 0 | 0 / 166 |
| OL11 | OL04 | 31 | 0 | 1 / 166 |
| OL12 | OL04 | 31 | 0 | 0 / 166 |
| OL13 | OL04 | 27 | 4 | 20 / 166 |
| OL03 (scanned) | OL04 | 10 | 21 | 71 / 165 |
| OL05 (scanned) | OL04 | 8 | 23 | 74 / 166 |
| OL08 (scanned) | OL04 | 9 | 22 | 74 / 165 |
| OL10 (scanned) | OL04 | 7 | 24 | 72 / 167 |
| OL30 | OL26 | 31 | 0 | 0 / 41 |
| OL31 | OL26 | 31 | 0 | 0 / 41 |
| **Total** | | **331** | **103** | |

The 103 rows sent back were labelled by hand by AGENT-A; 90 of them come from the four scanned Wipro letters (findings log; 21 + 23 + 22 + 24 = 90 in the report).

**Step 4: second agent and adjudication.** A second fresh agent (AGENT-B) labelled the 7 test reference letters (217 rows) without seeing AGENT-A's sheets. Agreement is computed with nominal Cohen's kappa; values agree within 0.5; evidence overlap is the Jaccard index |A ∩ B| / |A ∪ B| of the cited unit sets.

*`Phase3_M6/code/label_agreement.py`, lines 10 to 16:*

```python
def cohen_kappa(a, b):
    """Nominal Cohen's kappa. None when undefined (both raters used a single identical category throughout)."""
    n = len(a)
    if n == 0: return None
    po = sum(x == y for x, y in zip(a, b)) / n; ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    return None if pe == 1 else (po - pe) / (1 - pe)
```

A third agent settled each of the 14 disagreements in `labels/adjudication_queue.json`, writing a reason after reading both labels and the letter. `apply_adjudication.py` writes each settled answer into AGENT-A's reference sheet and re-propagates that row to siblings whose row had itself been propagated; rows labelled by hand in a sibling are left alone.

**Step 5: finalise.** `finalize_labels.py --provisional --single` turns AGENT-A's sheets (with the adjudications applied) into `labels/gold_labels.json`, prefixes every source with `agent_provisional:`, writes `labels/PROVISIONAL.json`, records unreadable rows in `labels/excluded_unreadable.json`, and computes variability per question. `--single` is refused without `--provisional` ("a single annotator is not gold").

*`Phase3_M6/code/finalize_labels.py`, lines 49 to 62:*

```python
    var = {}
    for q in ctx["qids"]:
        row = {}
        for s in ("development", "test"):
            ans = template_answers(gold, q, s); c = Counter(ans.values())
            row[s] = {"templates": len(ans), "distinct_template_answers": len(c), "V": None if not ans else round(1 - c.most_common(1)[0][1] / len(ans), 3), "answers": dict(c)}
        letters = Counter(g["option"] for g in gold if g["qid"] == q and g["set"] == "test")
        row["evaluable_on_test"] = row["test"]["distinct_template_answers"] >= 2
        row["test_letter_level_answers"] = dict(letters)
        var[q] = row
    (OUT / "labels").mkdir(parents=True, exist_ok=True)
    if args.provisional:
        for g in gold: g["source"] = "agent_provisional:" + g["source"]
        json.dump({"provisional": True, "reason": "Every label was made by model agents (no human annotator). Scoring against these labels measures agreement with the agents, not accuracy, until a human audit says how often they are right.", "human_audit": "see reports/audit_report.json if one exists"}, open(OUT / "labels/PROVISIONAL.json", "w"), indent=1)
```

Variability is **V = 1 − (number of templates giving the most common template answer) / (number of templates)**, where a template's answer is the most common answer among its letters. A question is evaluable on the test set only if the 6 test templates give at least two distinct answers.

**Results.**

| Item | Value | Source |
|---|---|---|
| Provisional labels | 833 (310 development, 523 test) | `labels/gold_labels.json` |
| Label status | agent 429, propagated 331, unclear 59, adjudicated 14 | `labels/gold_labels.json` |
| Rows excluded as unreadable | 4: OL10 E04, E11, R04, R06 ("notice/termination clause U051 is almost entirely garbled; no label possible") | `labels/excluded_unreadable.json` |
| AGENT-A vs AGENT-B (7 test reference letters) | 217 rows; 94.5% agreement; pooled kappa 0.898; values agree 30 of 34; mean evidence Jaccard 0.949; 14 disagreements | `reports/label_agreement.json` |
| Disagreements marked AMBIGUOUS by the adjudicator | 8 of 14: OL01 E09, OL01 E15, OL04 E08, OL04 E16, OL21 E04, OL21 E08, OL21 R06, OL24 E19 (findings log notes "corrected from 9") | `labels/adjudication_queue.json` |
| Questions not evaluable on test | none (all 31 have at least two distinct template answers) | `labels/variability.json` |
| Correction rate and anchoring gap | not measured (`correction_rate: null`; no pre-fill was shown) | `reports/label_agreement.json` |

Per-question variability on the test templates (V, with the template answer counts; source: `labels/variability.json`):

| Q | V test | Test template answers | Q | V test | Test template answers |
|---|---|---|---|---|---|
| E01 | 0.333 | N 4, A 1, B 1 | E17 | 0.167 | N 5, A 1 |
| E02 | 0.333 | N 4, A 1, B 1 | E18 | 0.333 | N 4, B 1, A 1 |
| E03 | 0.5 | N 3, A 3 | E19 | 0.5 | N 3, B 2, A 1 |
| E04 | 0.333 | N 4, B 1, A 1 | R01 | 0.333 | N 4, A 1, B 1 |
| E05 | 0.167 | N 5, A 1 | R02 | 0.333 | A 4, N 2 |
| E06 | 0.333 | A 4, N 2 | R03 | 0.167 | N 5, A 1 |
| E07 | 0.5 | N 3, A 3 | R04 | 0.333 | N 4, B 2 |
| E08 | 0.167 | N 5, A 1 | R05 | 0.5 | N 3, B 2, A 1 |
| E09 | 0.333 | A 4, N 2 | R06 | 0.333 | N 4, A 2 |
| E10 | 0.167 | N 5, B 1 | R07 | 0.167 | N 5, A 1 |
| E11 | 0.667 | B 2, A 2, N 2 | R08 | 0.167 | N 5, A 1 |
| E12 | 0.167 | N 5, A 1 | R09 | 0.5 | N 3, A 3 |
| E13 | 0.5 | N 3, A 3 | R10 | 0.333 | N 4, A 2 |
| E14 | 0.333 | N 4, B 2 | R11 | 0.167 | N 1, A 5 |
| E15 | 0.333 | N 1, A 4, B 1 | R12 | 0.167 | N 5, A 1 |
| E16 | 0.5 | N 1, A 3, B 2 | | | |

Note that the M7 evaluability rule uses only "two or more distinct template answers": many questions qualify because a single template differs (V = 0.167).

**The agent audit (in place of the human audit).** `audit_sample.py` draws 60 test rows with seed 2026: 30 where the labels give a real answer and 30 where they give "not addressed", round-robin over the templates, because "'not addressed' rows are easy and would otherwise make the labels look better than they are". The person-facing sheet (`audit/audit_sheet.json`: 60 rows of `row_id`, `letter`, `pdf_file`, `qid`, `title`, `instructions`, `options`, `label`) has no agent answer; the key is kept in a separate file. `audit/audit_sheet.json` is still empty (0 of 60 filled): the human audit was not done. A fresh Claude subagent filled a copy, `audit_agent/audit_sheet.json` ("AGENT (Claude subagent, masked text only; not a human audit)"), and `audit_report.py` compared it with the key. The agreement interval is the Wilson score interval:

*`Phase3_M6/code/audit_report.py`, lines 8 to 12:*

```python

def wilson(k, n, z=1.96):
    if n == 0: return None
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]
```

For k agreements in n rows, p = k/n, z = 1.96: centre = (p + z²/2n) / (1 + z²/n), half-width = z·√(p(1−p)/n + z²/4n²) / (1 + z²/n). Results in Section 4.7.

**Problems and decisions.**
- *OL10 unreadable rows.* The notice clause U051 of the scanned Wipro letter OL10 is garbled. The four rows that depend on it (E04, E11, R04, R06) were excluded rather than guessed; the adjudication code treats an "UNREADABLE" note as settled with no option (`apply_adjudication.py`). This is why the test set has 523 scored rows, not 527.
- *Template inconsistency in Wipro E08/E16.* After adjudication, OL04 E08 = N and E16 = A, propagated to the digital Wipro letters OL07, OL11, OL12 and OL13, "but scanned Wipro OL03/05/08/10 were hand-labelled E08=B, E16=B and kept" (findings log). The same template therefore carries two different labels for the same clause. Because `apply_adjudication.py` leaves hand-labelled sibling rows alone, the scanned letters kept their earlier labels. This affects the scanned-versus-digital comparison (Section 4.3).
- *The 169-day value.* In the adjudication of OL21 E19 (option B: no lapse), one annotator had computed a `deadline_days` value of 169 from the letter's dates. The adjudication note records: "[Coordinator: computed deadline_days removed — option B means no lapse, and neither annotator recorded a value.]" (`labels/adjudication_queue.json`). The value is null in the final label.
- *Recurring bank ambiguity.* "E11 (training period vs probation; probation without notice terms) flagged unclear in 6+ letters; E15/E16/E19 and E08 (liquidated damages vs indemnity) also recur" (findings log). About 72 rows were marked unclear during labelling (findings log); 59 carry status `unclear` in the final labels. The files do not explain the difference. The 8 ambiguous adjudications are the candidates for bank 0.2.
- *Independence.* All labellers, the adjudicator and the auditor are Claude agents. The protocol says so: AGENT-A versus AGENT-B "is agreement of one model with itself across sessions, not independent annotators". The model version of the labelling subagents is not recorded in the files.

### 3.7 M7: evaluation (test set scored once)

**Goal.** Score the frozen pipeline once on the 17 test letters for RQ2 to RQ4, with baselines, ablations, template-resampled intervals and breakdowns.

**What was built.** `Phase3_M7/code/evaluate.py` (123 lines), `metrics.py`, `bootstrap.py`, `scoring.py`, `baselines.py`, `freeze.py`, `common.py`, `rq4_human_factors.py`; `tests/test_m7.py` (9 tests); `reports/freeze_record.json`, `freeze_record_superseded_g36.json`, `m7_results_test_FINAL.json`, `.scored_once`, `rq4_human_factors_supplement.json`.

**Freeze.** `freeze.py` copies the identifying fields of a run record into `reports/freeze_record.json`: model, bank hash, prompt hash and version, code hash, temperature, k, unfilled-template policy, thinking level, combined, temperature-0 run, max output tokens.

*`Phase3_M7/code/freeze.py`, lines 6 to 10:*

```python
HERE = Path(__file__).resolve().parent.parent
KEYS = ("model", "bank_hash", "prompt_hash", "prompt_version", "code_hash", "temperature", "k", "unfilled_template_policy", "thinking_level", "combined", "temperature0_run", "max_output_tokens")
rec = json.load(open(sys.argv[1])); note = sys.argv[sys.argv.index("--note") + 1] if "--note" in sys.argv else ""
out = {"frozen_at": time.strftime("%Y-%m-%d %H:%M"), "from_run": rec.get("run_id"), "note": note, **{k: rec.get(k) for k in KEYS if k in rec}}
(HERE / "reports").mkdir(exist_ok=True); json.dump(out, open(HERE / "reports/freeze_record.json", "w"), indent=1); print(json.dumps(out, indent=1))
```

The final freeze was taken at 2026-11-21 19:18 from `freeze_record_k1_lite`, a `--record-only` record (no calls, letter OL14) and not from a development run. Its note: "Re-frozen 2026-11-21 before any test answer: gemini-3.5-flash-lite, k=1, T=0, combined, no schema, thinking LOW. The 3.6-flash freeze (freeze_record_superseded_g36.json) was dropped because its quota ran out with 0 test calls completed. No dev tuning." The superseded freeze (19:17) says "no dev tuning (dev pass skipped for quota; only checks: pilot on 3.7-flash and a format check on 3.5-flash-lite)".

**One-shot guard and freeze check.** The test set runs only with `--final`. The first `--final` writes `reports/.scored_once`; a second is refused unless `--force "reason"`, which is logged. Before scoring, the test run's `run_record.json` is compared with the freeze record on every key; any difference refuses the run unless `--allow-changed-pipeline`.

*`Phase3_M7/code/evaluate.py`, lines 58 to 69:*

```python
    if a.set == "test" and not a.final: sys.exit("The test set is scored once. Tune on --set development; run the test with --final when the pipeline is frozen.")
    freeze = {"recorded": False}
    if a.final:
        marker = out / ".scored_once"
        if marker.exists() and not a.force: sys.exit(f"REFUSED: the test set was already scored ({marker.read_text()[:120]}). Use --force \"reason\" only for a documented re-score.")
        if a.force: open(out / "rescoring.log", "a").write(f"{time.strftime('%Y-%m-%d %H:%M')} {a.force}\n")
        fp, rp = out / "freeze_record.json", Path(a.answers).parent / "run_record.json"
        if fp.exists() and rp.exists():
            f, r = json.load(open(fp)), json.load(open(rp)); mm = {k: [f[k], r.get(k)] for k in KEYS if k in f and k in r and f[k] != r[k]}
            freeze = {"recorded": True, "matches": not mm, "mismatches": mm}
            if mm and not a.allow_changed_pipeline: sys.exit(f"REFUSED: the test run's pipeline differs from the frozen one: {mm}")
        else: freeze = {"recorded": fp.exists(), "note": "no freeze record or no run_record.json next to the answers: pipeline identity not verified"}
```

`reports/.scored_once` reads: `{"scored": "2026-11-21 19:25", "answers_sha": "ef204b5ba5339653", "gold_sha": "9e5903e83fe03061"}`. `rescoring.log` does not exist, so `--force` was never used. The final report records `"pipeline_freeze": {"recorded": true, "matches": true, "mismatches": {}}`.

**Joining and metrics.** For each label row, the arm's answer for the same (letter, question) is looked up; a missing or malformed answer counts as a wrong prediction (`pred` None). Risky is derived from the option: for `absent` questions, risky means the "not addressed" answer.

- *Exact agreement* on evaluable questions: share of rows with predicted option = label option.
- *Macro-F1* per question: for each label l, F1_l = 2TP / (2TP + FP + FN); macro-F1 = mean over labels (a missing answer is its own wrong label); then the mean over evaluable questions.
- *Risky agreement*: share of rows where predicted risky = label risky.
- *Value agreement*: over label values that are not null; money within 0.5 rupees, durations within 0.01, text equal ignoring case.

*`Phase3_M7/code/metrics.py`, lines 5 to 16:*

```python
def macro_f1(gold, pred):
    labels = sorted(set(gold) | set(pred), key=str); f = []   # a missing answer (None) counts as its own wrong label
    for l in labels:
        tp = sum(g == l and p == l for g, p in zip(gold, pred)); fp = sum(g != l and p == l for g, p in zip(gold, pred)); fn = sum(g == l and p != l for g, p in zip(gold, pred))
        f.append(0.0 if (2 * tp + fp + fn) == 0 else 2 * tp / (2 * tp + fp + fn))
    return sum(f) / len(f) if f else None

def value_match(ftype, g, p):
    if g is None or p is None: return False
    if ftype == "money": return abs(float(g) - float(p)) <= 0.5
    if ftype == "duration": return abs(float(g) - float(p)) <= 0.01
    return str(g).strip().lower() == str(p).strip().lower()
```

**Template bootstrap.** Intervals resample templates, not letters, because "letters of one template are near copies, so the template is the unit of independence". Each of B resamples draws 6 templates with replacement from the 6 test templates, pools their rows, and recomputes the metric for every arm on the same draw; the 95% interval is the 2.5th and 97.5th percentile. The paired difference of an arm against `main` uses the same draws, so it accounts for the shared templates.

*`Phase3_M7/code/bootstrap.py`, lines 13 to 31:*

```python
def bootstrap(arms, metric, B=2000, seed=2026):
    """arms: {name: joined rows}. metric: rows -> number or None. Returns per-arm estimate and 95% percentile interval, and the paired difference of every arm against the first."""
    names = list(arms); groups = {n: _groups(arms[n]) for n in names}; templates = sorted(set().union(*[set(g) for g in groups.values()]))
    rng = random.Random(seed); samples = {n: [] for n in names}
    for _ in range(B):
        picks = draw(templates, rng)
        for n in names:
            rs = [r for t in picks for r in groups[n].get(t, [])]; samples[n].append(metric(rs))
    def ci(v):
        v = sorted(x for x in v if x is not None)
        return None if len(v) < 20 else [round(v[int(0.025 * len(v))], 4), round(v[min(len(v) - 1, int(0.975 * len(v)))], 4)]
    out = {"templates_resampled": len(templates), "B": B, "seed": seed, "arms": {}}
    for n in names:
        est = metric(arms[n]); out["arms"][n] = {"estimate": None if est is None else round(est, 4), "ci95": ci(samples[n])}
    base = names[0]
    for n in names[1:]:
        d = [None if a is None or b is None else a - b for a, b in zip(samples[n], samples[base])]
        e0, e1 = metric(arms[n]), metric(arms[base]); out["arms"][n]["difference_vs_" + base] = {"estimate": None if e0 is None or e1 is None else round(e0 - e1, 4), "ci95": ci(d)}
    return out
```

The final run used B = 1000 and seed 2026 (the `bootstrap` function's default is 2000, but `evaluate.py` passes its own default of 1000).

**Baselines.**
- *Keyword rules*: the bank's own regexes per option, applied to every unit; the first non-none option with a match wins, otherwise "not addressed". No values are extracted.
- *TF-IDF*: per question, a logistic regression (balanced class weights) on TF-IDF of all development units; a unit cited as evidence for an option is a positive example of that option, every other unit is "not addressed"; a test letter gets the option whose best unit probability exceeds 0.5. It is trained on the development labels, not on the Phase 2 data, because the Phase 2 models "covered only 8 questions and were trained on a corpus that included this compilation (contract IN01)" (`baselines.py`). No values are extracted.

*`Phase3_M7/code/baselines.py`, lines 13 to 23:*

```python
def rules_baseline(Q, units_by_letter, letters):
    out = {}
    for l in letters:
        for qid, q in Q.items():
            pred, ev = q["none_key"], []
            for o in q["options"]:
                if o["key"] == q["none_key"]: continue
                hit = [u["id"] for u in units_by_letter[l] if any(pattern_hit(p, u["text"]) for p in q["rules"].get(o["key"], []))]
                if hit: pred, ev = o["key"], hit[:3]; break
            out[(l, qid)] = {"option": pred, "values": {}, "evidence": [{"unit_id": i, "quote": ""} for i in ev]}
    return out
```

**Scoring (RQ4).** Letter score per party R(p) = 100 · Σ w·P·L / Σ w, with w and L from bank 0.1; the unweighted score sets every w to 1; a template's score is the mean of its letters' scores; rank 1 is the highest score (most risky). Spearman correlation is the Pearson correlation of the ranks (average ranks for ties), ρ = Σ(r_a − r̄_a)(r_b − r̄_b) / √(Σ(r_a − r̄_a)² · Σ(r_b − r̄_b)²); with no ties ρ = 1 − 6Σd² / (n(n² − 1)). The sensitivity check moves each question's weight one step (±0.25, clipped to [0.25, 1.0]) and counts how often the template ranking changes.

*`Phase3_M7/code/scoring.py`, lines 19 to 28:*

```python
def letter_scores(answers, Q, weights=None, weighted=True, soft=False):
    """answers: {(letter, qid): {'risky': bool, 'agreement': float}}. Returns {letter: {party: score}}."""
    num, den = defaultdict(float), defaultdict(float)
    for (l, q), a in answers.items():
        if a["risky"] is None: continue
        w = (weights or {}).get(q, Q[q]["weight"]) if weighted else 1.0; L = Q[q]["legal"]["factor"]; P = (a.get("agreement", 1.0) if soft else 1.0) if a["risky"] else 0.0
        num[(l, Q[q]["party"])] += w * P * L; den[(l, Q[q]["party"])] += w
    out = defaultdict(dict)
    for (l, p), d in den.items(): out[l][p] = round(100 * num[(l, p)] / d, 2) if d else None
    return out
```

*`Phase3_M7/code/scoring.py`, lines 47 to 56:*

```python
def sensitivity(answers, Q, template_of, party):
    """Vary each question's weight one step (0.25) up and down and report whether the template ranking changes."""
    base = rank_desc({t: d[party] for t, d in template_scores(letter_scores(answers, Q), template_of).items() if party in d}); changed = 0; rhos = []; n = 0
    for q in {q for (_, q) in answers if Q[q]["party"] == party}:
        for step in (-0.25, 0.25):
            w = {k: Q[k]["weight"] for k in Q}; w[q] = min(1.0, max(0.25, w[q] + step))
            if w[q] == Q[q]["weight"]: continue
            r = rank_desc({t: d[party] for t, d in template_scores(letter_scores(answers, Q, w), template_of).items() if party in d}); n += 1
            changed += int(r != base); rho = spearman([base[t] for t in base], [r[t] for t in base]); rhos.append(rho if rho is not None else 1.0)
    return {"variations": n, "changed_ranking": changed, "min_spearman_vs_base": None if not rhos else round(min(rhos), 3), "mean_spearman_vs_base": None if not rhos else round(sum(rhos) / len(rhos), 3)}
```

**The final command.** The exact command line is not saved in the files. The README and CLAUDE.md give its form: `python evaluate.py --set test --final --answers <test run>/answers.json [--arm ...] [--expert <sheet>]`. The FINAL file records the answers path `../../Phase3_M5/runs/test_k1_lite/answers.json`, and its RQ4 Spearman values match the agent ranking sheet `Phase3_M6/rq4/expert_ranking_sheet_AGENT.json` (Section 4.5). No `--arm` was passed: no ablation run exists.

**Results.** Section 4 gives every figure. In short: 523 rows, 17 letters, 6 templates, all 31 questions evaluable; main arm 77.8% [63.4, 82.3]; keyword rules 60.8%; TF-IDF 49.3%; `main_single_run` not measured ("needs a temperature-0 run").

**RQ4 human-factor supplement.** `rq4_human_factors.py` recomputes the RQ4 block from the same scored answers with K.V.'s corrected L factors. Its self-check first reproduces the official template scores exactly, or it stops; nothing is re-scored and the bank is not changed.

*`Phase3_M7/code/rq4_human_factors.py`, lines 28 to 32:*

```python
    base = rq4_block(Q, mr, main_arm, tmpl, expert); off = json.load(open(a.official, encoding="utf-8"))["rq4"]
    if base["template_scores"] != {k: off["template_scores"][k] for k in base["template_scores"]}: sys.exit("self-check failed: cannot reproduce the official RQ4 scores")
    Qh = copy.deepcopy(Q)
    for q, f in corr.items(): Qh[q]["legal"]["factor"] = f
    hum = rq4_block(Qh, mr, main_arm, tmpl, expert)
```

### 3.8 M8: report material, demo and brand

**Goal.** Material for the report and slides, and a demo that shows saved results for a masked letter and a party.

**What was built.** `Phase3_M8/REPORT_FILL_GUIDE.md` (for each bracket in the report draft, the file and field it must come from), `DECK_OUTLINE.md` (13 slides), `demo/logic.py` (89 lines, testable logic), `demo/build_static.py` (206 lines, the static HTML builder), `demo/demo.html` (the built demo, 1,226,364 bytes), `demo/app.py` (the retired Streamlit app, kept for reference), `demo/sample_run/` (a fake sample made with the mock backend, for two letters), `brand/` (logo and palette), `tests/test_m8.py` (7 tests; the Streamlit test is skipped). The report draft itself is a Claude Doc linked from `Phase3_M8/README.md`; it is not in this folder and was not read for this report.

Section 9 describes the demo and brand in detail.

**Problems and decisions.**
- The Streamlit app's test assumed the fake sample was the only run; it was updated to select it explicitly "now that real runs come first" (findings log).
- Demo without Streamlit (user's choice, 21 Nov): `build_static.py` writes one offline file. Streamlit and 11 other packages only it needed were then removed from `.venv`; after removal "pip check clean, verify 10/10, M5 24, M6 10, M7 9, M8 7 (1 Streamlit test skipped)" (findings log).
- A design audit led to a redesign: a marked-up letter instead of three metric cards, sentence-case copy, `aria-pressed`/`aria-selected`, focus rings, reduced motion, mobile stacking, "checked in a browser at 1440 and 390 px" (findings log).
- Fixed in the demo: doubled units in messages ("12 months months"), plain-language review reasons, Cambria for lining figures (findings log; the regex is in `logic.py`, `message`).

### 3.9 Problems that crossed milestones

| Problem | Where it showed | Fix | Source |
|---|---|---|---|
| Windows reads UTF-8 as cp1252 | `verify.py` gave 8 of 10 (M3 cluster sizes and the M4 bank hash failed) because the code opens files with `open()` and no encoding | Set `PYTHONUTF8=1` in every shell; the M5 runner refuses to start without UTF-8 mode; new code passes `encoding="utf-8"`. With UTF-8 mode, 10 of 10 pass on Python 3.12.10 with numpy 2.5.5 (pinned 2.5.4) | findings log (first entry); `run_stage45.py` line 170; CLAUDE.md section 3 |
| Free-tier quota | M5 and M7 | Section 3.5 table | findings log |
| Labels only from agents | M6, M7 | "agreement with agent-made provisional labels" wording everywhere; agent audit | CLAUDE.md section 7 |
| Garbled OCR in scanned Wipro | M2, M5, M6, M7 | Reported separately; no repair; unreadable rows excluded | CLAUDE.md sections 4 and 9 |


---

## 4. Results in full

Every figure in this section is **agreement with agent-made provisional labels**, not accuracy. The labels were made by Claude subagents (Section 3.6). The test set was scored once, on 2026-11-21 at 19:25, with the frozen pipeline (`gemini-3.5-flash-lite`, k = 1, temperature 0, 31 questions per call, thinking LOW, no response schema). Unless stated, the source is `Phase3_M7/reports/m7_results_test_FINAL.json`.

Scored rows: 523 = 17 letters × 31 questions (527) minus the 4 OL10 rows excluded as unreadable. Templates: 6. Evaluable questions: all 31. Intervals: 95% percentile intervals from B = 1000 resamples of the 6 test templates, seed 2026.

### 4.1 Table 1: RQ2 arms

| Arm | Exact agreement, evaluable questions [95% CI] | Difference vs main [95% CI] | Macro-F1 (mean over questions) [95% CI] | Difference vs main [95% CI] | Risky agreement [95% CI] | Difference vs main [95% CI] | Value agreement [95% CI] | Difference vs main [95% CI] |
|---|---|---|---|---|---|---|---|---|
| **main** (bank-guided, `gemini-3.5-flash-lite`, k = 1, T = 0) | **77.82% [63.44, 82.33]** | | 0.5485 [0.5078, 0.7225] | | 80.69% [67.03, 86.28] | | 57.48% [35.71, 83.33] | |
| keyword_rules (bank regexes) | 60.80% [51.93, 80.65] | −17.02 [−29.67, +15.05] | 0.5011 [0.4313, 0.7198] | −0.0474 [−0.2488, +0.1900] | 69.79% [60.98, 88.89] | −10.90 [−24.40, +20.43] | 0.0% [0.0, 0.0] | −57.48 [−83.33, −35.71] |
| tfidf_trained_on_development_labels | 49.33% [33.83, 80.65] | −28.49 [−47.49, +17.20] | 0.3876 [0.2915, 0.7418] | −0.1609 [−0.3857, +0.2127] | 56.98% [42.88, 85.48] | −23.71 [−42.14, +18.28] | 0.0% [0.0, 0.0] | −57.48 [−83.33, −35.71] |
| main_single_run (temperature-0 run) | not measured | | | | | | | |
| main with k = 3 at T = 0.7 | not run | | | | | | | |
| no_headings ablation | not run | | | | | | | |
| no_bank ablation | not run | | | | | | | |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

Differences are baseline minus main, in percentage points (macro-F1 in F1 units); read from the model's side, the lead over keyword rules is +17.0 [−15.1, +29.7]. Value agreement is over the 127 label values that are not null; the main arm gave 1 value where the label has none.

Reading the table:
- The main arm agrees with the provisional labels more often than both baselines on every option metric, but **every paired-difference interval on exact agreement, macro-F1 and risky agreement includes 0**. With 6 templates, the data cannot separate the arms.
- The value-agreement differences exclude 0 only by construction: neither baseline extracts any value, so both score 0.
- The main estimate (77.8%) sits near the top of its own interval [63.4, 82.3]. Percentile intervals from 6 resampled clusters are skewed: a resample that draws T05 (NRI Fintech, 38.7%) several times pulls the mean down hard.
- `main_single_run` is empty because no temperature-0 run was made (`notes` in the FINAL file: "arm main_single_run has no answers: not measured (main_single_run needs a temperature-0 run)"). The no_headings and no_bank runs exist as code (`--ablation`) but were never run on the test letters.
- The 25 malformed answers (OL16 18, OL24 7) count as wrong in the main arm.

Macro-F1 per question for the main arm (`metrics_by_arm.main.macro_f1_per_question`):

| Q | F1 | Q | F1 | Q | F1 | Q | F1 |
|---|---|---|---|---|---|---|---|
| E01 | 0.435 | E09 | 0.350 | E17 | 1.000 | R06 | 0.333 |
| E02 | 0.435 | E10 | 0.656 | E18 | 0.363 | R07 | 0.656 |
| E03 | 0.636 | E11 | 0.357 | E19 | 0.232 | R08 | 1.000 |
| E04 | 0.431 | E12 | 0.107 | R01 | 0.414 | R09 | 1.000 |
| E05 | 0.786 | E13 | 0.636 | R02 | 0.622 | R10 | 1.000 |
| E06 | 0.4725 | E14 | 0.634 | R03 | 1.000 | R11 | 0.301 |
| E07 | 0.426 | E15 | 0.224 | R04 | 0.466 | R12 | 1.000 |
| E08 | 0.188 | E16 | 0.383 | R05 | 0.458 | | |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

The lowest F1 values are on E12, E08, E15, E19 and R11, several of which the labelling agents also flagged as ambiguous (Section 3.6).

### 4.2 Questions not evaluable

None. `questions_not_evaluable` is empty and `labels/variability.json` lists `not_evaluable_on_test: []`. Every question has at least two distinct answers across the 6 test templates, including R08, which `m4_summary.json` had expected to be unevaluable. The rule is lenient: 10 questions (E05, E08, E10, E12, E17, R03, R07, R08, R11, R12) are evaluable only because one template of six differs (V = 0.167; Section 3.6).

### 4.3 Breakdown by template, party, letter and read mode

**By template** (`main_breakdown.by_template`; row counts derived from the split and the 4 excluded rows):

| Template | Employer | Letters | Rows | Exact agreement |
|---|---|---|---|---|
| T01 | Zifo | 1 | 31 | 83.87% |
| T03 | Wipro | 9 | 275 | 82.18% |
| T05 | NRI Fintech | 1 | 31 | **38.71%** |
| T08 | CBNITS | 1 | 31 | 70.97% |
| T09 | Cognizant | 4 | 124 | 75.00% |
| T12 | Sopra Steria | 1 | 31 | 90.32% |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

T05 (OL16) is low because 18 of its 31 answers were malformed and count as wrong; the findings log calls it "a format failure".

**By party** (`main_breakdown.by_party`; agreement with agent-made provisional labels): employee 71.96% (321 rows), employer 87.13% (202 rows). Eight employer questions are in `absent` mode, where "not addressed" is often the right answer.

**By read mode** (`main_breakdown.by_read_mode`; agreement with agent-made provisional labels): digital 77.71%, ocr 78.02%. The "ocr" group holds all six letters read mainly by OCR (the four scanned Wipro letters plus OL21 and OL38), so it is **not** the Wipro comparison.

**Wipro scanned versus digital.** These figures are not stored in any report file. They were computed for this report by joining `Phase3_M5/runs/test_k1_lite/answers.json` with the test rows of `Phase3_M6/labels/gold_labels.json`, and they match the findings log entry of 2026-11-21 ("Wipro digital 86.5% vs scanned 76.7%").

| Group | Letters | Rows | Agree | Exact agreement | Sent to review |
|---|---|---|---|---|---|
| Digital Wipro | OL04, OL07, OL11, OL12, OL13 | 155 | 134 | 86.45% | 33 of 155 (21.3%) |
| Scanned Wipro | OL03, OL05, OL08, OL10 | 120 (124 answers; 4 OL10 rows excluded) | 92 | 76.67% | 21 of 124 (16.9%) |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

Caveats beside this table:
- The label inconsistency of Section 3.6 sits inside this gap: for E08 and E16 the digital Wipro letters carry N and A (adjudicated), the scanned ones B and B (hand-labelled and kept). Part of the 9.8-point difference may come from the labels, not from OCR damage.
- The checks sent a *smaller* share of scanned answers to review than digital ones, so the checks do not flag OCR damage well.
- One template, 9 letters: no interval is possible for this comparison.

**By letter** (computed for this report from the same join; not stored in a report file):

| Letter | Template | Agree / rows | Agreement | Review (of 31 answers) |
|---|---|---|---|---|
| OL01 | T01 | 26 / 31 | 83.9% | 0 |
| OL03 (scanned) | T03 | 24 / 31 | 77.4% | 5 |
| OL04 | T03 | 28 / 31 | 90.3% | 4 |
| OL05 (scanned) | T03 | 23 / 31 | 74.2% | 6 |
| OL07 | T03 | 27 / 31 | 87.1% | 8 |
| OL08 (scanned) | T03 | 24 / 31 | 77.4% | 6 |
| OL10 (scanned) | T03 | 21 / 27 | 77.8% | 4 |
| OL11 | T03 | 25 / 31 | 80.6% | 5 |
| OL12 | T03 | 27 / 31 | 87.1% | 8 |
| OL13 | T03 | 27 / 31 | 87.1% | 8 |
| OL16 | T05 | 12 / 31 | 38.7% | 18 |
| OL21 | T08 | 22 / 31 | 71.0% | 1 |
| OL24 | T09 | 20 / 31 | 64.5% | 7 |
| OL26 | T09 | 23 / 31 | 74.2% | 0 |
| OL30 | T09 | 25 / 31 | 80.6% | 0 |
| OL31 | T09 | 25 / 31 | 80.6% | 1 |
| OL38 | T12 | 28 / 31 | 90.3% | 2 |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

### 4.4 Table 2: RQ3 (do the checks help?)

| Measure | Value | Source field |
|---|---|---|
| JSON valid (per answer) | 95.26% | `rq3.json_valid_rate` |
| Quote verbatim (exact or normalised, in the cited unit) | 79.58% of 289 evidence items | `rq3.quote_verbatim_rate` |
| Quote exact | 74.74% | `rq3.quote_exact_rate` |
| Quote found only in another unit | 0 | `rq3.quote_in_other_unit` |
| Quote fuzzy (flagged) | 13 | `rq3.quote_fuzzy` |
| Quote not found (fails the answer) | 46 | `rq3.quote_not_found` |
| Review rate | 15.75% | `rq3.review_rate` |
| Cited unit is one of the label's evidence units (proxy for "supports the answer") | 77.78% of 315 rows | `rq3.evidence_overlap_with_gold` |
| Agreement of answers the checks accepted | **80.00%** (440 rows) | `rq3.accepted_vs_sent_to_review` |
| Agreement of answers the checks sent to review | **94.83%** (58 rows) | same |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

The accepted/sent-to-review split covers 498 rows (440 + 58): the 25 malformed answers have no option and are left out of this split, though they count as wrong in Table 1. The finding is the reverse of what the checks are for: answers sent to review agree with the labels *more* often than accepted ones. The findings log puts it plainly: "checks do not catch errors". Most review reasons are quote failures (46 not found), and 45 of the 46 missed quotes join two real passages with "..." (post-hoc count, 2026-11-22), so a quote the checker cannot match can still sit beside the right option. Whether a quote supports its answer needs a person and was not measured.

### 4.5 Table 3: RQ4 (does the score rank templates as an expert would?)

The "expert" is a Claude subagent that ranked the 6 test templates from masked text (`Phase3_M6/rq4/expert_ranking_sheet_AGENT.json`, "AGENT (Claude subagent, masked text only; not a human expert)"). The human expert ranking was skipped by the user's decision. The ranking agent and the labelling agents are of one model family, so this is agent-versus-model agreement on n = 6.

Template scores, R(p) from 0 to 100, with the model's answers and with the provisional labels (`rq4.template_scores`):

| Template | Employee: model weighted | model unweighted | labels weighted | labels unweighted | Employer: model weighted | model unweighted | labels weighted | labels unweighted |
|---|---|---|---|---|---|---|---|---|
| T01 Zifo | 8.00 | 10.53 | 6.00 | 5.26 | 61.29 | 58.33 | 54.84 | 58.33 |
| T03 Wipro | 62.41 | 62.14 | 52.77 | 51.34 | 14.15 | 15.37 | 20.17 | 22.74 |
| T05 NRI Fintech | 0.00 | 0.00 | 0.00 | 0.00 | 89.47 | 85.71 | 61.29 | 58.33 |
| T08 CBNITS | 44.40 | 47.89 | 52.40 | 53.16 | 32.26 | 25.00 | 45.48 | 39.17 |
| T09 Cognizant | 5.80 | 7.63 | 25.70 | 28.16 | 62.35 | 59.66 | 48.39 | 50.00 |
| T12 Sopra Steria | 18.40 | 20.00 | 23.60 | 29.47 | 58.06 | 50.00 | 58.06 | 50.00 |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

Ranks (1 = most risky for that party):

| Template | Employee: model weighted rank | Employee: agent rank | Employer: model weighted rank | Employer: agent rank |
|---|---|---|---|---|
| T01 Zifo | 4 | 4 | 3 | 3 |
| T03 Wipro | 1 | 2 | 6 | 6 |
| T05 NRI Fintech | 6 | 6 | 1 | 1 |
| T08 CBNITS | 2 | 1 | 5 | 5 |
| T09 Cognizant | 5 | 5 | 2 | 4 |
| T12 Sopra Steria | 3 | 3 | 4 | 2 |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

(Model ranks from `rq4.template_rank_model_weighted`; agent ranks from `expert_ranking_sheet_AGENT.json`.)

Spearman correlation with the agent ranking (`rq4.expert_spearman`):

| Score | Employee | Employer |
|---|---|---|
| Model answers, weighted | 0.943 | 0.771 |
| Model answers, unweighted | 0.943 | 0.771 |
| Labels, weighted | 0.771 | 1.000 |
| Labels, unweighted | 0.943 | 0.853 |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

Letter-level agreement between the model's weighted scores and the label-based weighted scores (Spearman over letters, `rq4.letter_score_agreement_model_vs_gold_spearman`): employee 0.711, employer 0.923.

**Sensitivity** (`rq4.sensitivity_one_step_weight_changes`): moving each question's weight one step up or down gave 33 variations for the employee and 21 for the employer; **none changed the template ranking** (minimum and mean Spearman against the base ranking 1.0). With the model's answers, the weighted and unweighted rankings are identical for both parties. On this test set **the weights change no ranking** (findings log). The weighted labels-based employee score does reorder templates (0.771 against 0.943 unweighted), so the weights matter for the labels but not for the model's answers. With n = 6, none of this is a significance test ("n = number of test templates (6): indicative only").

### 4.6 RQ4 with the human-reviewed factors (supplement)

Source: `Phase3_M7/reports/rq4_human_factors_supplement.json`. Same scored answers, same agent ranking, with K.V.'s corrected L for E07 (0.7 to 0.6), E08, E09, E10 (1.0 to 0.9), E11, E12, E13 (1.0 to 0.8); R05 unchanged at 0.7. Self-check: "official RQ4 reproduced exactly".

| Template | Employee, model weighted: official | with human factors | Employee, labels weighted: official | with human factors |
|---|---|---|---|---|
| T01 | 8.00 | 7.20 | 6.00 | 5.40 |
| T03 | 62.41 | 59.30 | 52.77 | 49.66 |
| T05 | 0.00 | 0.00 | 0.00 | 0.00 |
| T08 | 44.40 | 40.60 | 52.40 | 48.60 |
| T09 | 5.80 | 5.20 | 25.70 | 23.50 |
| T12 | 18.40 | 17.60 | 23.60 | 22.80 |
*Agreement with agent-made provisional labels (not accuracy); agent audit 58/60, Wilson 95% [0.886, 0.991]; human audit not done.*

Employer scores are unchanged (the only employer factor reviewed, R05, did not change). Every Spearman value is identical to the official one, and the sensitivity result is unchanged (33 and 21 variations, 0 ranking changes). Employee template scores fall slightly; no ranking changes.

### 4.7 The agent audit of the labels

Source: `Phase3_M6/reports/agent_audit/audit_report.json`. "AGENT AUDIT, NOT A HUMAN AUDIT: a fresh Claude subagent relabelled the 60 sampled rows blind from masked text. Same model family as the labelling agents, so this measures consistency, not accuracy."

| Subset | Rows | Agree | Rate | Wilson 95% interval |
|---|---|---|---|---|
| All sampled rows | 60 | 58 | 96.7% | [0.886, 0.991] |
| Labels gave a real answer | 30 | 29 | 96.7% | [0.833, 0.994] |
| Labels gave "not addressed" | 30 | 29 | 96.7% | [0.833, 0.994] |

Cohen's kappa 0.946. The two disagreements: R019, OL30 E15 (labels A, auditor B: "appointment subject to reference checks and 60% marks; no after-joining or open-ended withdrawal stated") and R055, OL01 R05 (labels N, auditor A: "Service Agreement for 2 years, no bond or damages amount stated. Unclear whether this is a bond."). Both fall on questions already flagged as ambiguous.

Label consistency across agent sessions (Section 3.6): AGENT-A versus AGENT-B on 217 test rows, 94.5% agreement, pooled kappa 0.898.

### 4.8 What the results support

- The bank-guided model agrees with agent-made provisional labels on about 78% of test rows. Its interval [63.4, 82.3] overlaps both baselines' intervals, and no paired difference on the option metrics excludes 0.
- Quotes are verbatim about 80% of the time. The checks do not separate right from wrong answers in this run.
- The weighted score's template ranking agrees closely with one Claude agent's ranking (0.94 employee, 0.77 employer, n = 6). The weights do not change the model-based ranking.
- None of these figures is a measured accuracy, and none speaks to RQ1.

---

## 5. What was supposed to be done by people, and what actually happened

| Task | Design said | What was done | By whom | How (protocol, files) | Status | Consequence for the claims |
|---|---|---|---|---|---|---|
| Legal review of the bank's 31 legal bases | A person with a legal or HR background checks every basis, records a decision and pastes the exact provision text ("nothing enters the bank without a person's check", `legal_precheck.json`) | (1) M4 pre-check of all 31 by one agent; (2) second pass of all 31 in 4 groups (g1 to g4) with fetched primary sources; (3) a person reviewed 8 questions | (1) Claude agent "legal pre-checker" (2026-11-20); (2) four agents, each recorded as "Claude Opus 5.5 agent", `human: false` (2026-11-21); (3) **K.V.**, a person (2026-11-21) | `legal_check/legal_precheck.json`; `legal_check/agent_review_2026-11-21/g1..g4.json` and `summary.json`; `legal_check/human_review_sheet.json` with `reviewer`, `decision`, `corrected_basis`, `corrected_factor`, `source_checked`, `minutes` per row (15 to 37 minutes per row, 166 in total) | **Partly done.** 8 of 31 human-reviewed (E07 to E13, R05); `human_review_complete: false`; 23 bases have no human review | The official scores use the agent-made L factors of bank 0.1. The supplement shows K.V.'s factors lower employee template scores slightly and change no ranking. Legal statements in the bank are model output except for the 8 reviewed rows, and even those are not written back into bank 0.1 |
| Hierarchy ratings (severity S, binds-after-exit E) | Human raters score every question; consensus gives weights (`ratings/human_rating_sheet.json`, `rater: null`) | Two rounds of model ratings | M4 round: three role-played Claude raters A, B, C (2026-11-20; model version not named). Second round: Claude Sonnet, Claude Opus, Claude Haiku, blind (2026-11-21) | `ratings/hierarchy_ratings.json`; `ratings/agent_raters_2026-11-21/*.json`; `code/hierarchy.py`, `agent_raters_summary.py` | **Not done by people.** The human sheet is blank | Weights and tiers are model judgments. Kappa 0.74/0.96 (M4) and 0.67/0.91 (blind round) are agreement within one model family, "not evidence of reliability". The blind round would raise 7 weights; not applied |
| RQ1 manual drafting | A person who did not take part drafts 6 questions from scratch, timing each with `timing.py` | Brief prepared; nothing drafted | Nobody | `rq1/manual_drafting_brief.json`, `code/timing.py` (no `reports/timing.jsonl` exists) | **Not done** | RQ1 is not measured |
| RQ1 blind rating | A rater who did not build the bank scores 12 shuffled versions on clarity, legal correctness and usefulness | Form prepared; manual versions empty | Nobody | `rq1/blind_rating_form.json`, `rq1/blinding_key.json` | **Not done** | RQ1 is not measured |
| Annotation of all 27 letters | Two human annotators label all 17 test letters independently; one labels the 10 development letters; a third person adjudicates (`README.md`, `ANNOTATION_GUIDE.md`) | 13 reference letters labelled (403 rows), 331 rows propagated and checked, 103 rows re-labelled by hand; second labelling of the 7 test reference letters (217 rows); 14 disagreements adjudicated | AGENT-A: fresh Claude subagents (4 in parallel); AGENT-B: a second fresh Claude subagent; adjudicator: a third Claude agent; one adjudicated value removed by the coordinator (OL21 E19) | `AGENT_LABELLING_PROTOCOL.md`; `plan_agent_labelling.py`, `make_label_sheets.py --hints`, `propagate_labels.py`, `label_agreement.py`, `apply_adjudication.py`, `finalize_labels.py --provisional --single`; `labels/gold_labels.json`, `PROVISIONAL.json` | **Done by agents, not by people** | Every result is "agreement with agent-made provisional labels". Only 7 of 17 test letters had a second labeller; the other 10 were propagated or labelled by AGENT-A alone |
| Pre-fill correction rate and blind anchoring sample | A model other than the evaluated one pre-fills; annotators correct; the correction rate is reported; 6 test letters (one per template) are labelled blind to measure anchoring | No pre-fill was made in agent mode; `index.json` still lists blind letters (OL01, OL10, OL16, OL21, OL31, OL38) but nothing was shown to anyone | Nobody | `reports/label_agreement.json`: `correction_rate: null`, `non_blind_rows: 0` for both agents | **Not done** | No correction rate and no anchoring measure. The decision "pre-fill with a different model" (CLAUDE.md section 4) did not apply in agent mode |
| 60-row human audit of the labels | One person labels 60 sampled test rows from the original PDFs without seeing the agents' labels; agreement with a Wilson interval is the only figure that says how far the labels can be trusted ("two to three hours for one person") | A fresh Claude agent relabelled the 60 rows from masked text | Claude subagent; **the human audit was skipped by the user's decision (2026-11-21)** | `audit_sample.py` (seed 2026, 30 real + 30 not addressed); `audit_agent/audit_sheet.json` (60 of 60 filled); `audit/audit_sheet.json` (0 of 60 filled); `audit_report.py`; `reports/agent_audit/audit_report.json` | **Human audit not done; agent audit done** (58/60, 96.7%, Wilson [0.886, 0.991], kappa 0.946) | The agent audit measures consistency within one model family, not accuracy. No human-verified figure exists anywhere in the project |
| Expert ranking of templates for RQ4 | An expert ranks the 6 test templates per party from the original letters, never seeing model output or scores | A Claude agent ranked the templates from masked text | Claude subagent; **the human expert ranking was skipped by the user's decision (2026-11-21)** | `rq4/expert_ranking_sheet.json` (blank, `expert: null`); `rq4/expert_ranking_sheet_AGENT.json` (filled, with a reason per rank) | **Human ranking not done; agent ranking done** | RQ4 is agent-versus-model agreement (0.94 / 0.77, n = 6) |
| Development-set tuning | Full development pass (about 930 calls = 10 letters × 31 questions × 3 runs in CLAUDE.md rule 5; about 1,240 with the temperature-0 run, as in `Phase3_M5/README.md`), evaluate on development, tune prompts, checks and thresholds, then freeze | Pilot (6 calls, 2 letters, 4 questions, on `gemini-3.7-flash`) and one format check (1 call, OL14, on `gemini-3.5-flash-lite`); no development pass on any model | The pipeline was run by the coordinating Claude Code session; the decisions to skip were the user's (quota, results the same day) | `Phase3_M5/runs/20261121_134243`, `runs/check_OL14_lite_k1`; freeze notes "No dev tuning" (`reports/freeze_record.json`) and "dev pass skipped for quota" (`freeze_record_superseded_g36.json`); `m7_results_development.json` does not exist | **Not done** | The prompt, checks and thresholds were never tuned or measured on the evaluated model before the test run. The test result is that of an untuned pipeline |
| Confirming the M3 cluster names | "a team member must confirm or rename them before the bank is drafted" (`Phase3_M3/summary.json`) | Names proposed by reading clusters | Claude, 2026-11-19 | `cluster_names.json` ("not yet confirmed by a team member") | **Not done by a person** | The 13 clause types on which the bank rests are model proposals |
| Reviewing masking `review` findings | "the survival check reports any likely person left in a masked letter for a person to review" (`m2_summary.json`) | `review_findings: {}` in `m2_summary.json`; all 27 letters passed | Not stated in the files | `reports/mask_report.json` | No findings were raised, so no review was needed; who checked is not recorded | None beyond the masking limitations in Section 7 |

---

## 6. What has been done and what has not

| Milestone | Item | Status | Why |
|---|---|---|---|
| M1 | Read the compilation, find letters, OCR | Done | `summary.json`; 289 pages, 51 documents |
| M1 | Templates and template-based split | Done | `templates.json`, `split.json` (seed 2026) |
| M1 | Re-run from PDFs in this folder | Not possible here | PDFs and text are in the PRIVATE package |
| M2 | Masking with survival check | Done | 27 of 27 passed (`mask_report.json`) |
| M2 | Segmentation into units with headings | Done | 2,819 units (`m2_summary.json`); verified by `verify.py` |
| M2 | Repair of garbled scanned Wipro text | Not done | Decision: no repair (CLAUDE.md section 4) |
| M3 | TF-IDF clause inventory, 45 clusters, 13 clause types | Done | `inventory.json`, `summary.json`; reproduced by `verify.py` |
| M3 | Person confirms cluster names | Not done | No team member did it |
| M3 | Embedding-based inventory (MiniLM) | Not done | Optional; no output file |
| M3 | Saved silhouette scan for k | Not done | Values not stored |
| M4 | Bank 0.1, 31 questions, frozen and validated | Done | Hash `a7e27eb2ff0ea5da`; 0 validator errors |
| M4 | Hierarchy ratings | Partly | By model raters only (two rounds) |
| M4 | Legal review | Partly | Agents for all 31; one person for 8 |
| M4 | Bank 0.2 with review results | Not done | User chose an RQ4 supplement instead (2026-11-21) |
| M4 | RQ1 (manual drafting, blind rating, timing) | Not done | No people |
| M5 | Runner, prompts, checks, parsers, tests | Done | 24 unit tests |
| M5 | Pilot | Done | 6 calls on `gemini-3.7-flash` |
| M5 | Full development pass | Not done | Free-tier daily quota (429) |
| M5 | k = 3 runs and agreement-based review | Not done | k = 1 chosen to fit one day's quota |
| M5 | Temperature-0 single-run ablation | Not done | Dropped by the user |
| M5 | Ablations no_headings and no_bank | Partly | Code added before the freeze; no run made |
| M5 | Cost figure | Not done | Prices never set; free tier |
| M5 | Comparison of combined vs one-question calls | Not done | Quota; stated as a limitation |
| M6 | Labelling tools and guide | Done | 10 unit tests |
| M6 | Labels for all 27 letters | Done by agents | 833 provisional rows; 4 unreadable rows excluded |
| M6 | Second labeller on test letters | Partly | AGENT-B on 7 of 17 test letters |
| M6 | Adjudication | Done by an agent | 14 rows, 8 marked ambiguous |
| M6 | Human annotation, correction rate, anchoring | Not done | No annotators |
| M6 | Human 60-row audit | Not done | Skipped by the user's decision |
| M6 | Agent 60-row audit | Done | 58/60 |
| M7 | Harness, freeze, one-shot guard | Done | 9 unit tests |
| M7 | Development evaluation | Not done | No development run |
| M7 | Test set scored once, freeze matched | Done | `.scored_once` 2026-11-21 19:25 |
| M7 | Baselines (keyword, TF-IDF) | Done | Table 1 |
| M7 | Ablation arms | Not done | No ablation runs |
| M7 | RQ3 | Done (proxy) | "supports the answer" needs a person |
| M7 | RQ4 against a human expert | Not done | Skipped by the user's decision; agent ranking used |
| M7 | RQ4 supplement with K.V.'s factors | Done | `rq4_human_factors_supplement.json` |
| M8 | Static demo `demo.html` | Done | Built from `test_k1_lite`; 7 tests (1 skipped) |
| M8 | Brand (palette, logo) | Done | `brand/` |
| M8 | Report-fill guide and deck outline | Done | `REPORT_FILL_GUIDE.md`, `DECK_OUTLINE.md` |
| M8 | Slides | Not done | The outline says "build the slides when the results exist"; no slide file in the folder |
| M8 | Report draft | Not checked | It is a Claude Doc outside this folder; the README says sections 1 to 6 and 8 were written, section 7 has table shells |

---

## 7. Limitations

All of these come from CLAUDE.md section 9, the findings log or the result files.

**Labels and people**
1. Every label is provisional and made by Claude agents. No person labelled any row, and no human audit was done (user's decision). All results are agreement with agent labels, not accuracy.
2. The only label check is an agent audit from the same model family (58/60), which measures consistency, not correctness. The AGENT-A/AGENT-B agreement (kappa 0.898) is "agreement of one model with itself across sessions".
3. Only 7 of 17 test letters had a second labeller. The rest were propagated from a reference letter or labelled by AGENT-A alone.
4. The Wipro template carries inconsistent labels for E08 and E16 (digital N/A, scanned B/B).
5. Recurring ambiguity in the bank (E11, E15, E16, E19, E08 and others); 59 final labels are marked `unclear`.
6. The RQ4 "expert" is a Claude agent; the human expert ranking was skipped.
7. RQ1 is not measured.

**Bank and law**
8. The bank was drafted, rated and pre-checked by model agents. It is frozen but not human-reviewed (`human_review_complete: false`). Of 31 legal bases, 7 were backed by a source retrieved in M4; 24 needed a person, and only 8 have had one (K.V.), whose corrections are not in bank 0.1.
9. Hierarchy ratings came from raters of one model family, so their agreement (kappa 0.74 and 0.96; 0.67 and 0.91 in the blind round) is not evidence of reliability.
10. The new questions' keyword rules and synthetic examples are untested.
11. The letters date from 2019 to 2022, when the old labour Acts applied. The bank cites law in force on 2026-11-20 with predecessors noted. The four labour codes came into force on 21 Nov 2025; the DPDP Act's main duties start on 13 May 2027 (E17 and R12).
12. L20 was narrowed to the Karnataka Act, but 10 bank questions cite L20 generically. The IR Code "worker" quote was not independently verified (TLS error).
13. R08 matches no clause cluster; it was evaluable only because one test template differs.

**Data**
14. Twelve templates in all, 6 in the test set: the effective sample is 6, and every interval is wide. Letters of one template are near copies.
15. The scanned Wipro letters have garbled OCR text (about 20% of units), including parts of the non-compete clause; four OL10 rows could not be labelled.
16. Masking side effects: "Designation" masked as a person name in OL14, OL30 and OL31; "HRA @60%" in OL26, OL30, OL31 looks like an e-mail to a naive grep. NER handles Indian names less reliably, hence the seeding and sweeping; single-word names in running text are not caught by NER; a college written without a keyword such as "College" would not be caught.
17. Headings are found by layout rules and are imperfect. The units' clause labels are provisional keyword rules.
18. Development evidence is thin for non-compete (one template), bond (3 units) and clawback (2 units); clause types found only in test templates cannot appear in the inventory.
19. The DXC letter OL36 carries an unfilled IP agreement (33 units); the default policy excludes it as evidence, pending a team decision.

**Model and method**
20. One model (`gemini-3.5-flash-lite`), one run (k = 1) at temperature 0. Agreement across runs, the intended confidence measure, is uninformative.
21. The model changed twice for quota reasons; the pilot used `gemini-3.7-flash` and a different prompt and code hash.
22. No development pass and no tuning on the evaluated model before the test run.
23. All 31 questions are asked in one call; cross-question influence is untested because no comparison was run.
24. No response schema: 25 of 527 answers were malformed (OL16 18, OL24 7), which accounts for most of the T05 result.
25. Thinking level LOW; its effect on answers was not tested.
26. Free tier: Google may use submitted (masked) text to improve its products, and humans may review it. The pilot on OL14 and OL17 also ran on the free tier.
27. No ablation runs (no_headings, no_bank) and no temperature-0 single-run arm. By construction, no_bank could never be right on the 8 `absent`-mode questions.
28. The checks did not catch errors: sent-to-review answers agreed with the labels more often (94.8%) than accepted ones (80.0%).
29. "The quote supports the answer" was not measured beyond the unit-overlap proxy.
30. RQ4 uses n = 6 templates; Spearman values are indicative only. The weights changed no ranking.
31. Value thresholds (notice, probation, bond) are flags, not scored; the thresholds are an open decision.
32. Cost was not computed.

**Reproducibility**
33. M2 cannot be re-run from this folder (it needs the unmasked letters).
34. On Windows the code needs `PYTHONUTF8=1`; the installed numpy is 2.5.5 against the pinned 2.5.4 (verify still passes).
35. The exact command lines of the test run, the label finalisation and the final evaluation are not saved; only their outputs and run records are.


---

## 8. Reproducibility

### 8.1 Environment

| Item | Value | Source |
|---|---|---|
| Operating system | Windows 11 (the laptop; "no GPU and none is needed") | CLAUDE.md section 3 |
| Python | 3.12.10 | every `run_record.json` (`python`); checked for this report |
| Pinned versions used for the shipped M1 to M4 results (Python 3.12 on Linux) | numpy 2.5.4, scipy 1.18.1, scikit-learn 1.9.1, spacy 3.8.18, rapidfuzz 3.14.6, jsonschema 4.26.0, pymupdf 2.1, rapidocr 3.10.0, pillow 13.0.0.post1 | `requirements-pinned.txt` |
| Installed in `.venv` (read from the package metadata for this report) | numpy 2.5.5, scipy 1.18.1, scikit-learn 1.9.1, spacy 3.8.18, en_core_web_md 3.8.0, rapidfuzz 3.14.6, jsonschema 4.26.0, pymupdf 2.1, rapidocr 3.10.0, google-genai 3.6.1 | `.venv/Lib/site-packages/*.dist-info` |
| Required environment variable on Windows | `PYTHONUTF8=1` | CLAUDE.md section 3; findings log |
| API key | `GEMINI_API_KEY` in the shell or the git-ignored `.env` (never read for this report) | CLAUDE.md rule 2 |
| Streamlit | removed from `.venv` on 2026-11-21 with 11 packages only it needed | findings log |

### 8.2 Commands per milestone

The commands below are those given in CLAUDE.md, the milestone READMEs and the script docstrings. Where the exact command that produced a shipped result was not saved, the table says so.

| Milestone | Command (from the folder named) | What it does | Notes |
|---|---|---|---|
| All | `$env:PYTHONUTF8=1; python verify.py` (project root) | Checks M2 outputs, rebuilds M3 and M4 on a temporary copy, validates the bank | **Run for this report on 21 Nov 2026: "10 of 10 checks passed"** |
| M1 | `code/p3_read.py`, `code/make_split.py` | Read, split | Not runnable here: needs the PDFs (PRIVATE package); `make_split.py` has a hard-coded path `/home/claude/p3/out/Phase3_M1_offer_letters` |
| M2 | `cd Phase3_M2/code && python run_m2.py <M1 folder>` | Mask and segment | Not runnable here: needs the unmasked text |
| M3 | `cd Phase3_M3/code && python build_inventory.py` | Rewrites `inventory.json` | Optional: `embed_units.py`, then `build_inventory.py --vectors ../units_embeddings.npy --k 45` (not done) |
| M4 | `cd Phase3_M4/code && python build_bank.py && python bank_validate.py ../bank/bank_0.1.json` | Rebuild and validate; hash must stay `a7e27eb2ff0ea5da` | Also `python agent_legal_summary.py`, `python agent_raters_summary.py` |
| M5 | `python -m unittest discover -s tests -v` (from `Phase3_M5`) | 24 tests | |
| M5 | `python code/run_stage45.py --backend gemini --list-models` / `--smoke-test` | List models; one tiny call | |
| M5 | `python code/run_stage45.py --backend gemini --letters OL14,OL17 --questions E03,E04,E07,E11 --pilot` | The pilot (run id `20261121_134243`) | |
| M5 | `python code/run_stage45.py ... --record-only` | Writes a run record with no calls, for freezing | Used for `freeze_record_k1` and `freeze_record_k1_lite` |
| M5 | With `ALLOW_TEST=1`: `python code/run_stage45.py --backend gemini --letters test --allow-test --run-id test_k1_lite` | The scored test run | The form follows the docstring and README; the exact command line is not saved. The run record and `runs/test_access.log` confirm the run id, letters and settings |
| M5 | `python code/run_stage45.py --aggregate-only <run_id>` | Re-runs the checks on saved replies, no calls | |
| M6 | `cd Phase3_M6/code && python plan_agent_labelling.py`; `python make_label_sheets.py --only <13 letters> --dev-annotators AGENT-A --test-annotators AGENT-A --hints`; `python propagate_labels.py --annotator AGENT-A`; `python make_label_sheets.py --only OL01,OL04,OL16,OL21,OL24,OL26,OL38 --test-annotators AGENT-B --hints`; `python label_agreement.py --a AGENT-A --b AGENT-B`; `python apply_adjudication.py --annotator AGENT-A`; `python finalize_labels.py --provisional --single`; `python audit_sample.py`; `python audit_report.py --dir ../audit_agent --out ../reports/agent_audit` | Agent labelling pipeline | From `AGENT_LABELLING_PROTOCOL.md` and the script docstrings. The exact flags used for finalisation (for example `--a AGENT-A --dev AGENT-A`) and for the agent audit report are not saved; the outputs (`gold_labels.json` sources `agent_provisional:..._single_annotator`, `reports/agent_audit/audit_report.json`) are consistent with this sequence |
| M6 | `python -m unittest discover -s tests -v` (from `Phase3_M6`) | 10 tests | |
| M7 | `python Phase3_M7/code/freeze.py Phase3_M5/runs/freeze_record_k1_lite/run_record.json --note "..."` | Writes `reports/freeze_record.json` | |
| M7 | `cd Phase3_M7/code && python evaluate.py --set test --final --answers ../../Phase3_M5/runs/test_k1_lite/answers.json --expert ../../Phase3_M6/rq4/expert_ranking_sheet_AGENT.json` | The one-shot evaluation | The answers path is recorded in the FINAL file; the `--expert` path is inferred from matching Spearman values, not recorded. **Do not re-run**: the test set is scored (`.scored_once`) |
| M7 | `python rq4_human_factors.py --answers ../../Phase3_M5/runs/test_k1_lite/answers.json --expert ../../Phase3_M6/rq4/expert_ranking_sheet_AGENT.json` | The RQ4 supplement | Both paths are recorded in the supplement |
| M7 | `python -m unittest discover -s tests -v` (from `Phase3_M7`) | 9 tests | |
| M8 | `python Phase3_M8/demo/build_static.py [--run test_k1_lite] [--out Phase3_M8/demo/demo.html]` (project root) | Builds `demo.html` | |
| M8 | `python -m unittest discover -s tests -v` (from `Phase3_M8`) | 7 tests, 1 skipped (Streamlit) | |

Test counts per milestone (findings log, 2026-11-21, after Streamlit was removed: "verify 10/10, M5 24, M6 10, M7 9, M8 7 (1 Streamlit test skipped)"; the `def test` counts in the four test files are 24, 10, 9 and 7). M1 to M4 have no unit-test files; `verify.py` covers M2 to M4. The unit tests were not re-run for this report.

### 8.3 Identifiers and hashes

| Identifier | Value | Source |
|---|---|---|
| Bank hash | `a7e27eb2ff0ea5da` (bank 0.1, frozen) | `bank_0.1.json`, every run record, `freeze_record.json`, rebuilt by `verify.py` |
| Split hash | `b8c7abf231b9` | every run record |
| Prompt version | 5.1 | every run record |
| Prompt hash, frozen and test run | `d0dba7233c7e` | `freeze_record.json`, `test_k1_lite/run_record.json` |
| Prompt hash, pilot | `4fe4eb6f78af` | `20261121_134243/run_record.json` |
| Code hash, frozen and test run | `cb6a88d6e2b8` | `freeze_record.json`, `test_k1_lite/run_record.json` |
| Code hash, pilot / format check | `b0839592e16a` / `d2d7a26334b3` | their run records |
| Frozen settings | model `gemini-3.5-flash-lite`, temperature 0.0, k 1, `unfilled_template_policy` exclude_evidence, `thinking_level` LOW, combined true, `temperature0_run` false, `max_output_tokens` 16384 | `freeze_record.json` |
| Freeze time and source | 2026-11-21 19:18, from `freeze_record_k1_lite` | `freeze_record.json` |
| Superseded freeze | 2026-11-21 19:17, `gemini-3.6-flash`, from `freeze_record_k1` | `freeze_record_superseded_g36.json` |
| Answers SHA (first 16 hex of SHA-256) | `ef204b5ba5339653` | `.scored_once`, FINAL file |
| Labels SHA | `9e5903e83fe03061` | `.scored_once`, FINAL file |
| Scored | 2026-11-21 19:25 | `.scored_once` |
| Served model version in the test run | `gemini-3.5-flash-lite` in all 17 raw calls | `test_k1_lite/raw_calls/*/r0.json` (checked for this report) |
| Seeds | split 2026; SVD 2026; RQ1 subset 2026; RQ1 form shuffle 7; blind letters 2026; audit sample 2026; bootstrap 2026 | the scripts and their outputs |
| Masked text hash per letter | `masked_text_sha256` in each `Phase3_M2/units/OLxx.json` | `run_m2.py` |

Run ids: `20261121_134243` (pilot), `check_OL14_lite_k1` (format check), `freeze_record_k1` and `freeze_record_k1_lite` (record-only), `test_k1_g36` (logged, no answers kept), `test_k1_lite` (scored). The test-letter access log `Phase3_M5/runs/test_access.log` has three entries: `test_k1_g36` at 19:17:55, and `test_k1_lite` at 19:18:35 and 19:24:19.

---

## 9. The demo and brand (M8)

### 9.1 What the demo is

`Phase3_M8/demo/demo.html` is one self-contained HTML file (1,226,364 bytes on disk), built by `build_static.py` from the saved run `test_k1_lite`. It embeds the 17 test letters' answers, the bank's questions and the masked units of those letters. It needs no server and no network, never calls a model and never sees an unmasked letter ("Open it by double-clicking: no server, works offline, nothing is sent anywhere", `Phase3_M8/README.md`). The Streamlit app (`demo/app.py`) is retired; Streamlit was removed from the environment on 2026-11-21 (user's choice).

The page shows, for a chosen letter and party:
- a one-sentence verdict with the weighted party score and a score bar;
- the letter as a marked-up page: masked units in a serif "paper", the quoted words highlighted, red margin notes that scroll the letter to the passage;
- one card per question of that party, risky answers first, then by tier and weight, with the option chosen, the values found, the plain-language message (the bank's `intimation` with the letter's values filled in, or "[not stated]") and what needs a person's check;
- citation tags for the law each risky clause's question cites.

A run made with the mock backend shows a red warning. The demo's scores use the same rule as M4 and M7, from `logic.py`:

*`Phase3_M8/demo/logic.py`, lines 75 to 82:*

```python
def party_score(answers, Q, party, weighted=True):
    """R(p) = 100 * sum(w * P * L) / sum(w) over the party's answered questions, P = 1 for a risky answer (milestone 4 and 7 use the same rule)."""
    num = den = 0.0
    for a in answers:
        q = Q[a["qid"]]
        if q["party"] != party or a.get("option") is None: continue
        w = q["weight"] if weighted else 1.0; r = risky(q, a["option"]); num += w * (1.0 if r else 0.0) * q["legal"]["factor"]; den += w
    return None if not den else round(100 * num / den, 1)
```

Demo figures reported in the findings log (2026-11-21): OL04 employee 58/100 and OL03 70/100 (the digital and scanned Wipro twins), and OL16 "shows 0 risky and 13 to check because 18 of its answers were malformed". Recomputed for this report with `logic.party_score` on `test_k1_lite`: OL04 employee 58.0 (unweighted 57.4), OL03 employee 70.0 (unweighted 67.9), both employer 14.2. The scanned twin scores higher for the employee than the digital letter of the same template, which shows how OCR and labelling differences reach the score.

### 9.2 Citation tags: official sources only

Each highlighted clause links to the law and judgments its question cites (bank `legal.citations` → `sources/legal_library.json`). Only official or primary-text sites are linked: India Code (statutes), the Supreme Court site and Indian Kanoon (full judgment texts). Blogs and law-firm commentary in the library are left out. A statute entry without its own URL reuses its Act's India Code page. The Karnataka Shops Act (L20) is labelled "a state law: it applies only where it covers the employer".

*`Phase3_M8/demo/build_static.py`, lines 12 to 34:*

```python
OFFICIAL = ("indiacode.nic.in", "sci.gov.in", "indiankanoon.org")

def law_links(root=L.ROOT):
    lib = json.load(open(root / "Phase3_M4/sources/legal_library.json", encoding="utf-8"))["entries"]
    def urls(e):
        u = e.get("source_urls") or []
        return ast.literal_eval(u) if isinstance(u, str) and u.startswith("[") else (u if isinstance(u, list) else [])
    def official(e):
        good = [u for u in urls(e) if any(urlparse(u).hostname and urlparse(u).hostname.endswith(h) for h in OFFICIAL)]
        good.sort(key=lambda u: ("indiankanoon" not in u) if e["kind"] == "case" else ("/handle/" not in u))   # judgments: Indian Kanoon first; Acts: the India Code page first
        return good[0] if good else None
    act = {}
    for e in lib:
        if e["kind"] == "statute" and official(e): act.setdefault(e["instrument"], official(e))
    out = {}
    for e in lib:
        inst = e["instrument"] if e["kind"] == "case" else re.sub(r"\s*\(.*$", "", e["instrument"]).strip()     # drop a trailing note in brackets
        prov = e["provision"].split(";")[0].strip()
        label = inst if e["kind"] in ("case", "commencement") or prov in ("general", "not identified") else f"{inst}, {prov}"
        if "Shops" in inst: label += " (a state law: it applies only where it covers the employer)"
        url = official(e) or (act.get(e["instrument"]) if e["kind"] == "statute" else None)
        out[e["id"]] = {"id": e["id"], "label": label, "short": short_name(e, inst, prov), "kind": e["kind"], "url": url, "site": SITE.get(next((h for h in OFFICIAL if url and h in url), None))}
    return out
```

The tags are small pills with a site badge (IC, SC, IK), blue for Acts and purple for judgments, dashed when no official link exists, with short names such as "Contract Act s.27" and "Krishan Murgai, 1980" and the full name in the tooltip; each opens its source in a new tab. A browser check found 35 tags on OL04 and no errors (findings log). There is no official link recorded for the DPDP Act, the Copyright Act or the labour-code commencement notices, so these show as plain text. "India Code links timed out from this machine on 21 Nov (not verified); SC and Indian Kanoon links returned 200" (findings log). The M8 test parses the page script and checks that links are official.

### 9.3 Design and accessibility

After a design audit, the demo was redesigned (findings log): it had been "cream + clay accent, three metric cards, middle-dot meta strings, letter hidden in a tab, unlabeled toggles". It now uses sentence-case copy, `aria-pressed` and `aria-selected` on toggles and tabs, visible focus rings, reduced motion and mobile stacking, and was "checked in a browser at 1440 and 390 px".

### 9.4 Brand: palette "Chambers" and logo

Source: `Phase3_M8/brand/README.md`. The palette is "drawn from the materials of legal reading: a white page on a slate desk, navy ink, a red pen, a yellow highlighter, and one colour for each kind of authority."

| Role | Name | Hex |
|---|---|---|
| Text, logo outline, structure | Ink navy | `#18243A` |
| The page | Paper | `#FFFFFF` |
| Background | Slate desk | `#E6EAF0` |
| Risk, margin marks, the score bar | Seal red | `#A4282B` |
| Quoted words in the letter | Highlighter | `#FFE38A` |
| Acts (statutes) | Statute blue | `#24548F` |
| Court judgments | Judgment plum | `#6E3B7E` |
| Secondary text | Slate | `#5A6577` |
| Rules and borders | Rule | `#C8D0DB` |

Supporting tints: `#F7E6E6`, `#EEF1F5`, `#FAFBFC`, `#2E6B4F` ("not risky" green), `#8A5A00` and `#FFF6DB` (cautions). Measured contrast on white: ink navy 15.5:1, seal red 7.2:1, statute blue 7.7:1, judgment plum 8.1:1, slate 5.9:1; slate on the slate desk 4.9:1; all pass WCAG AA for body text. The highlighter is only ever a background under ink navy text.

Logo: `logo-mark.svg` (48 × 48) is "a page with a folded corner; one line of text is highlighted and carries a red margin mark, the way a lawyer marks up a letter"; `logo.svg` adds the wordmark "ContractSentry" in Cambria bold (Georgia fallback). Type: Cambria for the letter, headlines and wordmark; the system sans (Segoe UI) for the interface; no web fonts, so the demo works offline. The demo uses only palette tokens and reads the mark from `brand/logo-mark.svg` at build time, for the header and the tab icon.

### 9.5 Report and slides material

`REPORT_FILL_GUIDE.md` maps every bracket in the report draft to a file and field (for example "Table 1 (RQ2) ... `metrics_by_arm` ... and the matching `ci95` in `bootstrap_over_templates`"), and requires that "every results table must also say that the labels are provisional and give the audit result". It names `m7_results_development.json` as the source of a development check; that file does not exist. `DECK_OUTLINE.md` plans 13 slides, including "The honest slide: provisional labels, model-built bank, 24 of 31 legal bases unverified, the 60-row audit". The findings log notes "only 4 citation brackets left in section 2 (team to choose references)" in the report draft.

---

## Appendix A. Decision log

"User" means the decision is attributed to the user in the files. "Coordinator" is the term the files use for the agent session that ran the pipeline. "Not attributed" means the files record the decision but not who made it.

| Date | Decision | Who | Source |
|---|---|---|---|
| 2026-11-19 | Drop four first-page-only letters (OL28, OL29, OL33, OL37); 27 letters, 12 templates | Not attributed | `split.json`, `summary.json` |
| 2026-11-19 | Split by template, never by letter; 6 test templates; seed 2026; accept the 12-template limit and state it | Not attributed ("decision_2026_11_19") | `summary.json`, `split.json` |
| 2026-11-19 | Report the 4 scanned Wipro letters separately; do not repair garbled text | Not attributed | CLAUDE.md section 4 |
| 2026-11-19 | Masking v3: whole-letter college sweep; stricter date-of-birth rule | Not attributed | `m2_summary.json` |
| 2026-11-19 | Cluster names and 13 clause types proposed | Claude | `cluster_names.json` |
| 2026-11-20 | Bank 0.1 drafted, rated and pre-checked by agents, frozen; `law_as_of` 2026-11-20 | Claude agents (the freeze is "not a review") | `bank_0.1.json`, `m4_summary.json` |
| 2026-11-20 | Weight rule w = (S+E)/4, four steps; weights derived, never typed | Design rule | `hierarchy.py`, CLAUDE.md section 4 |
| (before M5) | Model: Gemini through the API, not a local model; mask first | Not attributed | CLAUDE.md section 4 |
| (open) | DXC unfilled template: refuse its units as evidence | Default "pending the team's decision" | CLAUDE.md section 5; `m5_config.json` |
| 2026-11-21 | Use the FREE tier of the Gemini API, accepting that Google may use the masked text | User | CLAUDE.md rule 2; findings log |
| 2026-11-21 | One call per letter per run answers all questions (combined mode) | User | findings log; `m5_config.json` |
| 2026-11-21 | Drop the temperature-0 single-run ablation | User | `m5_config.json`; CLAUDE.md section 4 |
| 2026-11-21 | `thinking_level` LOW | User | `m5_config.json` |
| 2026-11-21 | No human annotators: start the agent labelling protocol | User | CLAUDE.md section 7 |
| 2026-11-21 | Stop at once on a daily-quota 429; record the served model version; 10-minute HTTP timeout | Not attributed | findings log; `backends.py` |
| 2026-11-21 | Evaluated model switched to `gemini-3.6-flash` | User | findings log |
| 2026-11-21 | No response schema for combined calls; no retry on 400; wait for `retryDelay`; one worker | Not attributed | `m5_config.json`; findings log |
| 2026-11-21 | Add the no_headings and no_bank ablations to the runner before the freeze | Not attributed (CLAUDE.md: "Done 21 Nov 2026") | CLAUDE.md section 7; findings log |
| 2026-11-21 | Ask R08's clause type "other" as "return of company property" in no_bank | Coordinator | `prompts.py` comment |
| 2026-11-21 | Remove the computed 169-day `deadline_days` from OL21 E19 | Coordinator | `adjudication_queue.json` |
| 2026-11-21 | k = 1 at temperature 0 instead of k = 3 at 0.7 ("option 1, results today") | User | `m5_config.json` (`_k1`) |
| 2026-11-21 19:17 | Freeze on `gemini-3.6-flash` | Not attributed | `freeze_record_superseded_g36.json` |
| 2026-11-21 19:18 | Re-freeze on `gemini-3.5-flash-lite` (the user wanted results the same day; the 3.6 quota was used up with 0 test answers) | User | `m5_config.json` (`_model_final`); `freeze_record.json` |
| 2026-11-21 19:25 | Test set scored once | Run of `evaluate.py --final` | `.scored_once` |
| 2026-11-21 | Skip the human 60-row audit and the human expert ranking; use the agent audit and the agent ranking, labelled as agent work | User | findings log; CLAUDE.md section 7 |
| 2026-11-21 | Install K.V.'s review of E07 to E13 and R05; produce an RQ4 supplement rather than rebuild the bank | User (supplement choice) | findings log; `rq4_human_factors_supplement.json` |
| 2026-11-21 | Demo without Streamlit (static `demo.html`); remove Streamlit from `.venv` | User | findings log; `Phase3_M8/README.md` |

## Appendix B. File map

| Path | What it holds |
|---|---|
| `CLAUDE.md` | Project instructions, hard rules, decisions, limitations |
| `README.md` | Package quick start |
| `verify.py` | 10 reproducibility checks for M2 to M4 |
| `requirements.txt`, `requirements-pinned.txt` | Dependencies; exact versions |
| `docs/findings_local.md` | Dated log of findings (the backbone of M4 to M8 in this report) |
| `human_review_sheet_consolidated_E07_E13_E12.json`, `legal_library_consolidated_E07_E13_E12.json` | The human reviewer's consolidated sheet and library |
| `Phase3_M1_offer_letters/` | `manifest.json`, `templates.json`, `split.json`, `clause_variability.json`, `values.json`, `summary.json`, `code/` |
| `Phase3_M2/` | `masked/`, `units/`, `reports/`, `config/offer_letter/`, `code/mask.py`, `segment.py`, `run_m2.py` |
| `Phase3_M3/` | `inventory.json`, `unit_assignments.json`, `cluster_names.json`, `summary.json`, `code/` |
| `Phase3_M4/` | `bank/bank_0.1.json`, `schema/`, `sources/legal_library.json`, `legal_check/`, `ratings/`, `rq1/`, `drafting/`, `reports/m4_summary.json`, `code/` |
| `Phase3_M5/` | `code/` (prompts, backends, runner, checks, parsers, report), `config/m5_config.json`, `runs/` (pilot, check, freeze records, test run, access log), `reports/`, `tests/` |
| `Phase3_M6/` | `AGENT_LABELLING_PROTOCOL.md`, `ANNOTATION_GUIDE.md`, `UPDATES_FOR_CLAUDE_MD.md`, `code/`, `labels/`, `sheets/AGENT-A`, `sheets/AGENT-B`, `audit/` (blank human sheet), `audit_agent/` (agent-filled sheet), `reports/`, `rq4/`, `tests/` |
| `Phase3_M7/` | `code/` (evaluate, metrics, bootstrap, scoring, baselines, freeze, rq4_human_factors), `reports/` (FINAL results, freeze records, `.scored_once`, supplement), `UPDATES_FOR_CLAUDE_MD.md`, `tests/` |
| `Phase3_M8/` | `demo/` (`demo.html`, `build_static.py`, `logic.py`, retired `app.py`, fake `sample_run/`), `brand/`, `REPORT_FILL_GUIDE.md`, `DECK_OUTLINE.md`, `tests/` |

Not in this folder by design (PRIVATE package): the PDFs (`letters/`), the extracted text (`text/`), `mask_audit.LOCAL_ONLY.json`. Not opened for this report: `.env`, the audit key files.

## Appendix C. Glossary

| Term | Meaning in this project |
|---|---|
| Absent mode | A question whose risk is that the letter is silent (for example R02 "Confidentiality duty is missing"); the "not addressed" answer is the risky one |
| Agreement (M5) | Share of the k runs that chose the modal option: modal count / k |
| Agreement with provisional labels | The share of rows where the model's option equals the agent-made label; used instead of "accuracy" |
| AGENT-A, AGENT-B | Fresh Claude subagents that labelled letters under the agent protocol |
| Bank | The frozen set of 31 questions (`bank_0.1.json`) |
| Combined mode | One model call per letter answers all 31 questions |
| Coordinator | The term the files use for the agent session that ran the pipeline and made small recorded corrections |
| E, binds after exit | 0 or 1: whether the term binds after the employment ends |
| Evaluable question | A question whose labels give at least two distinct answers across the test templates |
| Freeze | Recording the pipeline's identifiers before the test run; `evaluate.py --final` refuses if the test run differs |
| K.V. | The one person who reviewed legal bases (8 questions) |
| L, enforceability | Factor from 0.4 to 1.0 from the legal check |
| Macro-F1 | Mean over labels of F1 = 2TP / (2TP + FP + FN), then the mean over questions |
| Masked | Personal data replaced by placeholders such as `[CANDIDATE]` |
| P | 1 if the answer is risky for the party, else 0 |
| Propagation | Copying a reference letter's labels to sibling letters of the same template, with checks |
| R(p) | Party score, 100 · Σ w·P·L / Σ w |
| S, severity | 1 to 3 |
| Spearman's ρ | Correlation of ranks; with no ties 1 − 6Σd² / (n(n² − 1)) |
| Template | A group of letters with word 5-gram containment of at least 0.5; the unit of independence |
| Template bootstrap | Resampling templates with replacement to get intervals |
| Unit | A numbered piece of a letter (`U012`) with its heading |
| V, variability | 1 − share of templates giving the most common template answer |
| w, weight | (S + E) / 4 |
| Wilson interval | Score interval for a proportion: (p + z²/2n ± z√(p(1−p)/n + z²/4n²)) / (1 + z²/n) |
