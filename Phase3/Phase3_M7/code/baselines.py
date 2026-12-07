"""The two simple baselines the language model has to beat (RQ2).
Keyword rules: the bank's own regex rules per option, applied to every unit of the letter; the first option with a match wins, otherwise 'not addressed'.
TF-IDF: per question, a logistic regression trained on the unit text of the DEVELOPMENT letters (a unit cited as evidence for an option is a positive example of that option,
every other unit is 'not addressed'). Deviation from the design doc, which kept the Phase 2 baselines: the Phase 2 models covered only 8 questions and were trained on a corpus
that included this compilation (contract IN01), so a fair comparison needs retraining; training on the development labels is template-disjoint from the test letters and covers all questions."""
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

# A rule is either one regex or a list of regexes that must ALL match (case-insensitive).
def pattern_hit(p, text):
    return all(re.search(x, text, re.I) for x in p) if isinstance(p, list) else bool(re.search(p, text, re.I))

# Baseline 1: answer each question with the first option whose keyword rules match any unit of the letter.
# RESULT: keyword rules 60.8% [51.9, 80.7]; difference vs main -17.0 points [-29.7, +15.1], so the interval includes 0 (m7_results_test_FINAL.json)
def rules_baseline(Q, units_by_letter, letters):
    out = {}
    for l in letters:
        for qid, q in Q.items():
            # Default is "not addressed"; overwritten only if some option's rule fires.
            pred, ev = q["none_key"], []
            for o in q["options"]:
                if o["key"] == q["none_key"]: continue
                # Units where any rule of this option matches; keep up to 3 as evidence (hit[:3]).
                hit = [u["id"] for u in units_by_letter[l] if any(pattern_hit(p, u["text"]) for p in q["rules"].get(o["key"], []))]
                if hit: pred, ev = o["key"], hit[:3]; break
            out[(l, qid)] = {"option": pred, "values": {}, "evidence": [{"unit_id": i, "quote": ""} for i in ev]}
    return out

# Baseline 2: per question, a TF-IDF + logistic regression classifier over letter units, trained on dev labels only.
# RESULT: TF-IDF 49.3% [33.8, 80.7]; difference vs main -28.5 points [-47.5, +17.2], interval includes 0 (m7_results_test_FINAL.json)
def tfidf_baseline(Q, units_by_letter, dev_gold, letters, threshold=0.5):
    # Collect every unit of every development letter as a training text (heading + body).
    dev_letters = sorted({g["letter"] for g in dev_gold}); texts, meta = [], []
    for l in dev_letters:
        for u in units_by_letter[l]: texts.append((u["heading"] or "") + " . " + u["text"]); meta.append((l, u["id"]))
    # Word 1-2-grams with log-scaled term counts; fitted on dev text only so no test text leaks in.
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english"); X = vec.fit_transform(texts)
    idx = {m: i for i, m in enumerate(meta)}; gold = {(g["letter"], g["qid"]): g for g in dev_gold}
    XL = {l: vec.transform([(u["heading"] or "") + " . " + u["text"] for u in units_by_letter[l]]) for l in letters}; out = {}
    # Train one classifier per question. Every unit starts as "not addressed"...
    for qid, q in Q.items():
        none = q["none_key"]; y = [none] * len(texts)
        # ...except units cited as gold evidence, which become positives for the gold option.
        for (l, qq), g in gold.items():
            if qq == qid and g["option"] != none:
                for uid in g["evidence_units"]:
                    if (l, uid) in idx: y[idx[(l, uid)]] = g["option"]
        # "balanced" re-weights the rare positive units; skip training if only one class exists.
        model = LogisticRegression(max_iter=2000, class_weight="balanced").fit(X, y) if len(set(y)) > 1 else None
        # Predict for each target letter: the most confident unit above the threshold picks the option.
        for l in letters:
            pred, ev, best = none, [], 0.0
            if model is not None:
                P = model.predict_proba(XL[l]); cls = list(model.classes_)
                for c in cls:
                    if c == none: continue
                    col = P[:, cls.index(c)]; j = int(col.argmax())
                    if col[j] > threshold and col[j] > best: pred, best, ev = c, col[j], [units_by_letter[l][j]["id"]]
            out[(l, qid)] = {"option": pred, "values": {}, "evidence": [{"unit_id": i, "quote": ""} for i in ev], "trained_on_examples": int(sum(v != none for v in y))}
    return out
