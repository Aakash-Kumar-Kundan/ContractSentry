# Agent roles used in milestone 4 (all played by Claude, 2026-11-20)

These are the instructions each role followed, so the step can be repeated with Gemini on the team machine or handed to a person.
All roles share one model family: their agreement is NOT independent evidence.

1. Drafter (assisted). Input: the 13 clause types and clusters from milestone 3 (Phase3_M3/inventory.json), the Phase 2 questions, the legal library.
   Task: for each clause type without a Phase 2 question, write one question per party that matters: instructions in plain words, typed options with one risky
   option and the "not addressed" option last, values to extract, risk rule, keywords and regex rules for the baseline, two synthetic examples, a plain-language
   message for the party, and a legal basis that cites only library entries. Say plainly when no source was retrieved. Output: drafting/new_questions_draft.json.
2. Legal pre-checker. Input: each question's legal claim and the library. Task: say whether a retrieved source supports the claim, whether the claim was changed
   because the law changed, whether it was only carried over from Phase 2, whether it asserts an absence (which retrieval cannot prove), or whether it is the
   agent's own proposal. Quote nothing; point to library ids. Output: legal_check/legal_precheck.json. It does not replace a person.
3. Hierarchy raters A, B, C. Each scores Severity (1 to 3) and Binds-after-exit (0 or 1) for every question, for the party the question protects, with a
   one-line reason, independently. A sees only the question text (HR practitioner view); B sees the text and legal basis (employment lawyer view); C sees the
   text and development-letter examples (employer-side compliance view). Output: ratings/hierarchy_ratings.json.
4. Not done by agents: the manual drafter and the blind quality rater for RQ1 (a model grading a model's work blind is not a blind comparison with a manual
   baseline), a person's check of every legal basis, and independent human hierarchy ratings. Sheets for these are in rq1/, legal_check/ and ratings/.
