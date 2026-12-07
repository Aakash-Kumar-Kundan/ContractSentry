# Milestone 4: question bank 0.1 (offer letters)
Run: cd code && python build_bank.py && python bank_validate.py ../bank/bank_0.1.json
bank/bank_0.1.json          31 questions, frozen, hashed; human_review_complete = false
schema/                     the generic question-bank schema; code/hierarchy.py holds the written weight and tier rule
sources/legal_library.json  20 entries: 11 retrieved on 2026-11-20, 9 carried over or proposed and not retrieved
drafting/                   Phase 2 inputs, the agent-drafted new questions, the agent role instructions
ratings/                    three model raters, agreement, consensus; blank sheet for human raters
legal_check/                the agent pre-check; blank sheet for the person who checks every basis
rq1/                        matched subset, manual drafting brief, blind rating form and its key (RQ1 needs humans)
reports/m4_summary.json     the numbers; code/timing.py logs minutes when people do the work
