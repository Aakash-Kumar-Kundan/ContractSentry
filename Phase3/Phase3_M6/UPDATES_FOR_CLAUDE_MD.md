# Updates to make in CLAUDE.md (paste these in, or tell Claude Code to apply them)

## Replace hard rule 2 with
2. **API key and tier.** The Gemini key lives in the environment variable `GEMINI_API_KEY`; never print it, write it to a file, put it in code or commit it. On 21 Nov 2026 the user decided to use the FREE tier of the Gemini API, not a billing-enabled project, and accepts the consequence: Google's terms for the unpaid tier (read on 19 Nov) allow submitted content to be used to improve its products and be read by reviewers. Therefore only MASKED text may ever be sent. The pilot (OL14, OL17) already ran on the free tier; it goes in the report's privacy section and limitations.

## Add to "Decisions already made"
- Quota: the free tier has limits, so save it. Prefer batched calls (all questions of one letter in one call) for the full development pass and for later runs; the one-question-per-call mode stays in the code. This departs from the design doc and cross-question influence is untested because no comparison was run, to save quota: state it as a limitation, and run a small comparison later only if quota allows. Do not repeat pilots or run optional comparisons without asking. Handle rate limits with backoff and make runs resumable.
- The thinking level is set to LOW to cut time and tokens (the first pilot used the default and spent about ten times as many thinking tokens as visible output). Its effect on answers has not been tested on real letters.

## Replace section 7's "Milestone 6" bullet with
- **Milestone 6, labels: `Phase3_M6/` holds the tools and the annotation guide (tested offline with synthetic labels).** Do not start labelling. Steps for you: (1) run the pre-fill with the M5 runner using a model other than the evaluated one (list the models the key can use; propose one; the evaluated model stays the one chosen for milestone 5), one run per question, batched, `--letters all` with `ALLOW_TEST=1` and `--allow-test` (pre-filling only, never for tuning); (2) `cd Phase3_M6/code && python make_label_sheets.py --prefill <answers.json>`; (3) tell the user which folders to hand to which annotator and to keep `sheets/_blind_key/` private. Everything after that needs people: see `Phase3_M6/README.md`. Do not label rows yourself. If the user says there are no annotators, say that evaluation against model-made labels measures agreement between models, not accuracy, and ask the user to confirm before doing anything.

## Add: no human annotators (21 Nov 2026)
The user has no annotators. Milestone 6 labels will be PROVISIONAL, made by model agents following `Phase3_M6/AGENT_LABELLING_PROTOCOL.md`, with a human audit of 60 rows by the user as the only check on their quality. Do not label anything yourself unless the user starts that protocol. Everywhere results are reported, say "agreement with agent-made provisional labels", not "accuracy". The pre-fill step (Gemini) is not needed in agent mode.

## Patch for Phase3_M5/code/backends.py (only the fake model was affected)
Phase 2 rule patterns can be a LIST of regexes meaning "all must match" (bank question R05). `MockBackend` crashed on it. Add this helper after the imports and use it where `MockBackend.generate` loops over `pats`:
```
def _hit(p, text):
    return all(re.search(x, text, re.I) for x in p) if isinstance(p, list) else bool(re.search(p, text, re.I))
```
and replace `any(re.search(p, u["text"], re.I) for p in pats)` with `any(_hit(p, u["text"]) for p in pats)`. Real Gemini runs never use the rules, so they were not affected. After the patch the M5 unit tests number 23 (a new test runs the fake model over all questions); `verify.py` in the SAFE package expects 22, so change that number if you re-run it.
