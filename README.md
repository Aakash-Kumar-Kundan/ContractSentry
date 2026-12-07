<div align="center">

<img src="Phase3/Phase3_M8/brand/logo.svg" alt="ContractSentry Logo" width="320" />

### Domain-Specific NLP & Legal Risk Assessment for Indian Employment Contracts

*From raw scanned offer letters and OCR recovery to calibrated clause-level question answering, automated quote verification, and party-specific risk scoring.*

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-18243A?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![NLP & Law](https://img.shields.io/badge/Domain-Indian%20Contract%20Law-24548F?style=for-the-badge)](#legal-grounding--research-questions)
[![Phases](https://img.shields.io/badge/Pipeline-Phase%201%20%E2%86%92%202%20%E2%86%92%203-A4282B?style=for-the-badge)](#architecture-across-all-three-phases)
[![Offline Demo](https://img.shields.io/badge/M8%20Demo-Offline%20HTML-2E6B4F?style=for-the-badge)](Phase3/Phase3_M8/demo/demo.html)

</div>

---

## Overview

**ContractSentry** is an end-to-end NLP and Legal-Tech system built for analyzing Indian employment contracts and IT campus offer letters. Developed across three progressive phases, it solves the complete workflow from noisy document ingestion (including scanned PDFs) to structured, evidence-cited risk reports for both **employees** and **employers**:

1. **Phase 1 — Domain Text Analysis, OCR & Retrieval GUI**: Negation-safe tokenization, BPE/n-gram modeling, POS/NER extraction, TF-IDF & BM25 inverted-index search, and a Flask + web interface.
2. **Phase 2 — Calibrated Clause Decision Layer**: Paragraph-unit segmentation, party/alias resolution, dual-party question banks, multi-arm modeling (`tfidf`, `minilm`, `laya_zero`, `laya_s2`, `laya_s1s2`), cross-fitted temperature calibration, and `decision_layer.json` handoff.
3. **Phase 3 — Frozen Question-Bank Pipeline, Verification & Interactive Demo**: Privacy-first PII masking, corpus-driven clause inventory (45 clusters), a frozen 31-question legal bank (`19` employee + `12` employer), Gemini-based structured reasoning with automated quote/value verification, weighted party risk scoring $R(p)$, IEEE paper, and an offline interactive UI.

---

## Interactive UI & Visual Preview

<div align="center">
  <img src="Phase3/ieee_paper/fig_demo.png" alt="ContractSentry Interactive Offer Letter Review UI" width="92%" />
  <br />
  <sub><b>Phase 3 M8 Interactive Reviewer</b> — Marked-up masked offer letter (left) paired with ranked employee/employer risk cards, extracted values, and Indian statutory & case-law badges (right).</sub>
</div>

<br />

<div align="center">
  <img src="Phase2/results/figures/phase2_calibration.png" alt="Phase 2 Calibration and Model Comparison" width="92%" />
  <br />
  <sub><b>Phase 2 Decision Layer Diagnostics</b> — Cross-fitted reliability curve, accuracy vs. confidence coverage, and Brier score comparison across candidate arms and baselines.</sub>
</div>

---

## Architecture Across All Three Phases

```mermaid
flowchart LR
    subgraph P1["Phase 1 · Ingestion & Retrieval"]
        A1["PDF / DOCX / Scans"] --> A2["PyMuPDF + RapidOCR<br/>Rupee & Line Repair"]
        A2 --> A3["Negation-Safe NLP<br/>TF-IDF / BM25 Search GUI"]
    end

    subgraph P2["Phase 2 · Calibrated Decision Layer"]
        B1["Paragraph Units (U001...)<br/>& Alias Resolution"] --> B2["Multi-Arm Scorers<br/>TF-IDF · MiniLM · Laya"]
        B2 --> B3["Cross-Fitted Calibration<br/>decision_layer.json"]
    end

    subgraph P3["Phase 3 · Question-Bank & Risk Engine"]
        C1["M1–M2: Read, PII Mask<br/>& Heading Segmentation"] --> C2["M3–M4: Clause Inventory<br/>& Frozen 31-Q Bank"]
        C2 --> C3["M5: LLM Reasoning<br/>+ Quote & Value Checks"]
        C3 --> C4["M6–M8: Risk Score R(p)<br/>Eval & Offline Demo"]
    end

    P1 --> P2 --> P3
```

---

## Phase Breakdown

| Phase | Core Focus | Key Artifacts & Entry Points |
| :--- | :--- | :--- |
| **[Phase 1](Phase1/)** | **Document Ingestion, OCR & Search GUI** | [`server.py`](Phase1/server.py), [`backend.py`](Phase1/backend.py), [`index.html`](Phase1/index.html), [`GUI_Data_Contract.md`](Phase1/GUI_Data_Contract.md) |
| **[Phase 2](Phase2/)** | **Clause Decision Layer & Model Arms** | [`README_PHASE2_GUIDE.md`](Phase2/README_PHASE2_GUIDE.md), [`P2_00_prepare_text.ipynb`](Phase2/P2_00_prepare_text.ipynb) → `P2_08`, [`p2_common.py`](Phase2/p2_common.py) |
| **[Phase 3](Phase3/)** | **Offer-Letter Pipeline, Verification & Demo** | [`PHASE3_DETAILED_REPORT.md`](Phase3/PHASE3_DETAILED_REPORT.md), [`verify.py`](Phase3/verify.py), [`Phase3_M8/demo/demo.html`](Phase3/Phase3_M8/demo/demo.html), [`contractsentry_ieee.pdf`](Phase3/ieee_paper/contractsentry_ieee.pdf) |

<details>
<summary><b>Explore Phase 3 Milestones (M1 – M8)</b></summary>

| Milestone | Scope | Highlights |
| :--- | :--- | :--- |
| **M1** | Offer Letter Extraction & Split | `289`-page source compilation → `27` offer letters across `12` templates (`10` dev / `17` test split) |
| **M2** | PII Masking & Unit Segmentation | `27/27` letters pass masking survival checks (`2,819` units, `863` headings, `158` noise lines dropped) |
| **M3** | Clause Inventory | TF-IDF + 80D SVD + agglomerative clustering on dev letters (`574` unique units → `45` named clusters) |
| **M4** | Frozen Question Bank `0.1` | `31` questions (`19` employee `E01–E19`, `12` employer `R01–R12`), `bank_hash: a7e27eb2ff0ea5da` |
| **M5** | Stage 4 Reason + Stage 5 Check | Single-call `gemini-3.5-flash-lite` reasoning (`temp=0`) + verbatim quote, value parsing, and consistency checks |
| **M6** | Agent Labelling & Audit | Provisional labels over test set (`523` rows) + blind 60-row agent audit (`58/60` agreement) |
| **M7** | Evaluation & Template Bootstrap | Template-clustered bootstrap (`B=1000`, `seed=2026`), baselines (`keyword_rules`, `tfidf`), RQ2–RQ4 reports |
| **M8** | Brand & Offline Reviewer Demo | "Chambers" visual system (`logo.svg`, `logo-mark.svg`) & self-contained `demo.html` |

</details>

---

## Legal Grounding & Benchmarks

ContractSentry grounds clause risk weights $w = (S + E) / 4$ and legal enforceability factors $L$ in Indian statutory law and judicial precedent—including the **Indian Contract Act, 1872** (ss. 23, 27, 28, 62, 74, 124, 125) and the **Copyright Act, 1957** (ss. 17, 19)—computing party-specific risk scores as:

$$R(p) = 100 \cdot \frac{\sum w \cdot P \cdot L}{\sum w}$$

### Phase 2 Sample Benchmark (`Phase2/sample_results/phase2_arms.csv`)

> **Note:** Phase 2 shipped outputs run on **30 synthetic template-generated contracts** (`n = 540` rows) to verify the pipeline end-to-end; real-contract evaluation requires user annotations via `P2_04`.

| Model Arm | AUROC (95% CI) | Brier Score ↓ | Answer Accuracy | Evidence Hit@1 |
| :--- | :---: | :---: | :---: | :---: |
| **`tfidf`** | `0.980` `[0.96, 1.00]` | **`0.023`** | **`97.0%`** | **`99.2%`** |
| **`minilm`** | **`0.991`** `[0.98, 1.00]` | `0.047` | `92.8%` | `98.7%` |
| `rules` (baseline) | `0.865` `[0.84, 0.89]` | `0.143` | `81.1%` | `83.9%` |
| `majority` (baseline) | `0.619` `[0.57, 0.67]` | `0.220` | `49.3%` | — |

### Phase 3 Test Evaluation (`Phase3_M7/reports/m7_results_test_FINAL.json`)

> **Transparency Note:** Phase 3 test evaluation (`17` masked offer letters, `6` templates, `523` rows) measures agreement against **agent-made provisional labels** (not human-annotated ground truth; blind agent audit `58/60`, Wilson 95% CI `[0.886, 0.991]`). `24/31` legal bases remain team-drafted pending legal review.

| Arm | Exact Agreement (95% CI) | Risky vs. Not | Macro-F1 | Value Accuracy |
| :--- | :---: | :---: | :---: | :---: |
| **Main (`gemini-3.5-flash-lite`)** | **`77.8%`** `[63.4%, 82.3%]` | **`80.7%`** | **`0.549`** | **`57.5%`** |
| `keyword_rules` | `60.8%` `[51.9%, 80.7%]` | `69.8%` | `0.501` | `0.0%` |
| `tfidf_trained_on_dev` | `49.3%` `[33.8%, 80.7%]` | `57.0%` | `0.388` | `0.0%` |

- **Automated Verification (RQ3):** `95.26%` valid JSON, `79.58%` verbatim quotes in the cited unit, `77.78%` cited-unit overlap with gold evidence.
- **Template Ranking (RQ4, $n=6$):** Spearman correlation with ranking agent reached `0.943` (employee) and `0.771` (employer).

---

## Quick Start

### 1. Run the Phase 3 Reproducibility Checks & Offline Demo (Recommended First)

```powershell
cd Phase3
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m spacy download en_core_web_md
python verify.py
```

- `python verify.py` validates shipped M2 masking checks and deterministically rebuilds M3 & M4 in a temp directory (`No GPU, no network, no API key needed`).
- Open [`Phase3/Phase3_M8/demo/demo.html`](Phase3/Phase3_M8/demo/demo.html) directly in any browser to inspect the interactive offline demo.

### 2. Run the Phase 1 NLP Search & Analysis Web App

```powershell
cd Phase1
pip install flask flask-cors spacy nltk pandas pymupdf tokenizers scikit-learn python-docx rapidocr onnxruntime pillow bs4
python server.py          # Starts Flask NLP backend on port 5000
```

In a second terminal:
```powershell
cd Phase1
python -m http.server 8000  # Open http://localhost:8000
```

### 3. Run the Phase 2 Decision Layer Notebooks

```powershell
cd Phase2
$env:CS_ARMS="tfidf"        # Lightweight CPU run (add "minilm" or Laya arms as needed)
jupyter lab                 # Run P2_00_prepare_text.ipynb through P2_08_run_decision_layer.ipynb
```

> **Note on Large Model Weights:** Fine-tuned `model.safetensors` checkpoints (`~804 MB` each) are excluded from Git tracking via `.gitignore`. See [`Phase2/README_PHASE2_GUIDE.md`](Phase2/README_PHASE2_GUIDE.md#4-choosing-your-model) to download `convaiinnovations/laya` or retrain locally.

---

## Repository Structure

```text
ContractSentry/
├── README.md
├── .gitignore
├── Phase1/                          # Retrieval, OCR & Flask/Web NLP Analyzer
│   ├── backend.py · server.py       # Core NLP pipeline + REST API
│   ├── index.html · app.js · style.css
│   └── sample_results_SYNTHETIC/
├── Phase2/                          # Paragraph Decision Layer & Calibration
│   ├── P2_00 ... P2_08 (.ipynb)     # End-to-end training & calibration notebooks
│   ├── p2_common.py                 # Shared pipeline & LightDecider models
│   ├── question_banks/              # Employee & employer question schemas
│   └── sample_results/ · results/   # Metrics & calibration figures
└── Phase3/                          # Offer-Letter Pipeline, Verification & Demo
    ├── Phase3_M1_offer_letters/     # Compilation manifest, templates & split
    ├── Phase3_M2/                   # Privacy masking & unit segmentation
    ├── Phase3_M3/                   # TF-IDF + SVD clause inventory
    ├── Phase3_M4/                   # Frozen 31-question bank & legal factors
    ├── Phase3_M5/                   # Gemini reasoning + quote/value verification
    ├── Phase3_M6/                   # Agent labelling & 60-row blind audit
    ├── Phase3_M7/                   # Bootstrap evaluation & RQ2–RQ4 reports
    ├── Phase3_M8/                   # "Chambers" brand kit & offline HTML demo
    ├── ieee_paper/                  # IEEE paper LaTeX source & compiled PDF
    ├── PHASE3_DETAILED_REPORT.md    # Comprehensive technical report (M1–M8)
    └── verify.py                    # Offline reproducibility suite
```

---

## Team

Developed for **DATA802 — Natural Language Processing and Law**:
**Khushi V** · **Mehak** · **Aakash Kumar Kundan** · **Sairaj Bhise**
