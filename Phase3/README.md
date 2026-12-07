# ContractSentry Phase 3: package for the laptop (no GPU needed)

**Team:** Khushi V, Mehak, Akash, Sairaj Bhise (DATA802, Natural Language Processing and Law)

This is the SAFE package: it holds no unmasked letters and no names. The unmasked material is in the separate PRIVATE package; keep that outside any folder you open in Claude Code.

## Quick start
1. Unzip this package. Python 3.10 or newer.
2. Create an environment and install:
   - macOS or Linux: `python3 -m venv .venv && source .venv/bin/activate`
   - Windows PowerShell: `python -m venv .venv; .venv\Scripts\Activate.ps1`
   - `pip install -r requirements.txt` then `python -m spacy download en_core_web_md`
3. `python verify.py` should print `10 of 10 checks passed` (about a minute).
4. Set your Gemini key in the shell, never in a file: `export GEMINI_API_KEY=...` (Windows: `$env:GEMINI_API_KEY="..."`). Use a project with billing enabled.
5. Open Claude Code in this folder and give it this first message:

> Read CLAUDE.md fully. Run python verify.py and tell me the result. Then start milestone 5 exactly as section 6 says: write the code and unit tests first with no API calls, then a small pilot, show me the token count and cost estimate, and wait for my go-ahead before any full run. Do not read anything outside masked or units data, and do not touch the test letters.

## What is here
- `Phase3_M1_offer_letters/` manifest, templates, split, clause screen (no letters)
- `Phase3_M2/` masked letters and numbered units, with the masking and segmentation code
- `Phase3_M3/` clause inventory on the development letters
- `Phase3_M4/` question bank 0.1 (31 questions, frozen, not human-reviewed)
- `CLAUDE.md` instructions and state of the project for Claude Code
- `docs/` put the findings log here (download it from the Claude Doc as Markdown)

## What still needs people
Legal review of the question bank (24 of 31 bases have no retrieved source), human hierarchy ratings, the RQ1 manual drafter and blind rater, annotators for milestone 6, and an expert for the RQ4 ranking. Sheets for these are in `Phase3_M4/`.
