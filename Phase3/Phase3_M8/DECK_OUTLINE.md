# Presentation outline (build the slides when the results exist)

1. Title: ContractSentry Phase 3, a question-bank pipeline for contracts. Running example: Indian IT offer letters.
2. The problem and the Phase 2 feedback: building the question bank was the bottleneck.
3. What Phases 1 and 2 built (negation-safe preprocessing; two party banks; TF-IDF 0.875 and fine-tuned Laya 0.775, 8 of 18 questions evaluable).
4. The contribution and the four research questions (RQ1 not measured).
5. The pipeline: seven stages (draw it: read, segment, build bank once, reason, check, score, review).
6. The data: 289 pages, 51 documents, 27 letters, 12 templates, split by template (10 development, 17 test).
7. The question bank and the hierarchy rule: 31 questions, 13 clause types, w = (S+E)/4, the party score.
8. The honest slide: provisional labels, model-built bank, 24 of 31 legal bases unverified, the 60-row audit.
9. RQ2 results [from Table 1 with intervals].
10. RQ3 and RQ4 results [Tables 2 and 3, flagged as indicative].
11. Scanned against digital Wipro letters [Table 4: what OCR damage costs].
12. Demo: the same letter, employee then employer; click a risky clause to see the supporting words.
13. Limitations and next steps (human review, human labels, more templates, RQ1).

Keep one idea per slide, the figures from the report only, and the provisional-label warning on every results slide.
