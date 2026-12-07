# Milestone 8: report, demo, presentation

## What is here
- `demo/` the live demo (Streamlit). It shows SAVED results from a milestone 5 run for a masked letter and a party: the weighted risk score, the risky clauses with the supporting words highlighted, the values found, the plain-language message for the party, and what needs a person's check. It never calls a model and never sees an unmasked letter.
- `demo/sample_run/` a FAKE sample (made with the offline stand-in for the model, for two letters) so the interface can be seen before real results exist. The app shows a red warning whenever a fake run is selected. Delete the folder before presenting if you do not want it to appear.
- `REPORT_FILL_GUIDE.md` where every number in the report draft comes from.
- `DECK_OUTLINE.md` the slide-by-slide outline of the presentation (the slides themselves wait for results).
- `tests/` 6 tests (the logic, and the app run with Streamlit's own tester).

## Demo without Streamlit (preferred, added 2026-11-21)
`python Phase3_M8/demo/build_static.py` (default run: test_k1_lite) writes `Phase3_M8/demo/demo.html`, one self-contained file with the saved answers and masked units embedded. Open it by double-clicking: no server, works offline, nothing is sent anywhere. Rebuild it if the run changes.

## Run the demo (Streamlit): retired
Streamlit was removed from the environment on 2026-11-21 (user's choice); `demo/app.py` is kept for reference and its test is skipped. Use `demo.html` above.

From the folder that holds `Phase3_M1_offer_letters`, `Phase3_M2`, `Phase3_M4`, `Phase3_M5` and `Phase3_M8` (the same parent as in the SAFE package):
```
pip install streamlit
streamlit run Phase3_M8/demo/app.py
```
It lists every `Phase3_M5/runs/*/answers.json` (newest first, fake runs last). For the presentation, select the real test run and a letter such as OL04 (a digital Wipro letter) next to OL03 (its scanned twin) to show the OCR effect.

## The report
The draft is a Claude Doc: https://claude.ai/artifact/DwDK2YzfKENLR6P2hPufXm (edit inline, comment, share, download as Word or PDF). Sections 1 to 6 and 8 are written; section 7 holds table shells; square brackets mark what is still to fill. `REPORT_FILL_GUIDE.md` says where each bracket's number comes from.

## Tests
`python -m unittest discover -s tests -v` from this folder (needs Phase3_M1_offer_letters, Phase3_M2 and Phase3_M4 beside it).

## Brand
`brand/` holds the logo (`logo-mark.svg`, `logo.svg`) and the colour palette (`brand/README.md`). The demo reads the mark from `brand/logo-mark.svg` when it is built, so a change to the logo reaches `demo.html` on the next build.
