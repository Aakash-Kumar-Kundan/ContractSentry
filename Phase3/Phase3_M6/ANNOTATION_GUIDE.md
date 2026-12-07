# Annotation guide (milestone 6)

A label is your own answer to a question about a letter, written down as the correct answer. The model's answers are scored against these labels, so careful and consistent beats fast.

## What you have
- Your sheets: `sheets/<your id>/OLxx.json`, one per letter, 31 rows each (one per question).
- The original letter PDF (named in the sheet as `pdf_file`; it is in the PRIVATE package). The PDF is the truth.
- The masked text with unit ids: `reference/units_text/OLxx.txt`. Cite evidence by these unit ids (`U012`), never by page.

## For each row
1. Read the question and its options. Do not look at other questions' answers for hints.
2. Find the answer in the letter. Read the whole letter first: annexures often hold the clause.
3. Fill `label`:
   - `option`: the option key (A, B, N, ...).
   - `values`: for each value asked, a plain number: rupees as 50000 (not "Rs. 50,000/-"); durations in the unit shown (months or days); `null` if the letter does not state it.
   - `evidence_units`: the shortest unit or units that support your answer; empty only for the "not addressed" option.
   - `comment`: anything unusual, in a few words.
   - `status`: `agree` (the pre-fill was right and you checked its evidence), `corrected` (you changed it), `blind` (no pre-fill was shown), or `unclear` (the question is ambiguous for this letter; say why in the comment).
4. Record the time you spent on the letter in `minutes_spent`.

## Rules
1. "Not addressed" (the N option) means the letter is silent. Choose it only after reading the whole letter, including annexures. "No" (B) needs a unit that actually says so.
2. Several values for one item: record the standard case (the main employment, not a special period) and note the others in the comment. Example: 30 days' notice during probation and 90 days afterwards: record 90 and write "30 days during probation".
3. "Up to Rs X": record X and write "up to" in the comment.
4. Choose the option that best fits the question as worded. Do not invent your own definition. If the wording is ambiguous for this letter (for example, whether a training period counts as probation), pick the best fit, set `status` to `unclear` and say why. The team collects these for the next version of the bank.
5. Garbled text (some scanned Wipro letters): use the PDF image, not the text. If the clause is unreadable even on the page, say so in the comment and do not guess. Cite the nearest unit.
6. Unfilled template text (for example the blank IP agreement attached to the DXC letter, with "pls insert employee") is not a term of the letter. Ignore it.
7. Placeholders such as `[CANDIDATE]` replace removed personal data; they are not terms.

## The pre-fill
A model has filled in a suggested answer for most rows. Treat it as a suggestion, not as an answer. Check every one against the letter before marking `agree`; do not accept an answer just because it looks plausible. Six test letters are **blind**: no suggestion is shown, so we can measure whether seeing a suggestion changes what annotators answer. Label those from scratch with the same care.

## Independence
Test letters are labelled by two annotators who work alone. Do not discuss rows, show your sheet or look at the other sheet until the disagreements are settled. Development letters are labelled by one annotator.

## Workload
31 questions per letter: 17 test letters is 527 rows, 10 development letters is 310 rows. Letters from one employer follow one template and are mostly identical, so after the first, look for differences (amounts, dates, extra clauses). Still decide every row yourself; do not copy a previous letter's labels without checking.
