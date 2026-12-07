# Milestone 5: stages 4 and 5 (reason, then check)

Status: code written and unit-tested OFFLINE (22 tests, fake model). The Gemini backend has NOT been run: it needs your key and must be smoke-tested first.
Nothing here has produced a real model result yet.

## Files
- `code/prompts.py` the prompt (letter first, then the question), the reply schema; the model never sees which option is risky
- `code/backends.py` `GeminiBackend` (untested) and `MockBackend` (fake model for testing the pipeline only)
- `code/run_stage45.py` the runner: dry run, smoke test, model list, pilot, full run, re-check without calls
- `code/check.py` stage 5: quote check, value check, option-versus-values consistency, agreement across runs, review routing
- `code/parsers.py` money (lakh, crore, backtick rupee sign, words) and duration parsers
- `code/report.py` the development report; `config/m5_config.json` settings; `tests/test_m5.py`

## Order of work (from this folder)
1. `python -m unittest discover -s tests -v`  expect `OK` (22 tests)
2. `python code/run_stage45.py --backend gemini --list-models`  then write ONE stable, non-preview model name into `config/m5_config.json`
3. `python code/run_stage45.py --backend gemini --smoke-test`  one tiny call: proves the key, the model name and the usage fields. Fix `backends.py` if the SDK differs from what it expects
4. `python code/run_stage45.py --backend gemini --letters OL14,OL17 --questions E03,E04,E07,E11 --dry-run`  token count and estimate; set the prices in the config for a cost figure
5. Same command with `--pilot` instead of `--dry-run`: 2 letters x 4 questions x (3 runs + 1 temperature-0 run) = 32 calls. Read `runs/<id>/answers.json` and `review_queue.json` yourself before going further
6. Full development pass: `--letters dev` (about 1,240 calls and 7.4 million input tokens without caching; check cost first)
7. `python code/run_stage45.py --aggregate-only <run_id>` re-runs the checks on saved responses with no API calls (use it after any change to `check.py` or `parsers.py`)

## Rules built in
- Test letters are refused unless `--allow-test` and the environment variable `ALLOW_TEST=1`; every use is logged in `runs/test_access.log`. Do not use them before milestone 7.
- Every raw response is saved before any check runs, with model, parameters, prompt hash, bank hash and code hash. `runs/` is git-ignored.
- Units of the unfilled DXC template (OL36) are marked in the prompt and cannot be cited as evidence (`unfilled_template_policy`). This is a default pending the team's decision.
- A mock run writes `m5_MOCK_pipeline_test_report.json` with a warning field. Never quote it.

## How an answer is accepted
Quote: found in the cited unit after normalising case, whitespace, quote marks, dashes and the rupee sign (verbatim); fuzzy matches are flagged. Values: the model copies the text, the parser converts it, and the number must be found in the cited unit (flagged `value_outside_quote` if not in the quote itself). Agreement: modal option over the k repeated runs divided by k; an invalid run counts against it. Review: any failed check, any invalid run, or agreement below 2 of 3.
Threshold flags (not scored): probation over 6 months (E11), deadline under 7 days (E19), employee notice under 30 days (R04).
