"""The weighted party score and RQ4. R(p) = 100 * sum(w_q * P_q * L_q) / sum(w_q) over the questions of party p (hierarchy.py in milestone 4).
P_q is 1 when the answer is the risky one, else 0 ('hard'); 'soft' multiplies by the agreement across runs. w_q comes from the bank; the unweighted score sets every w_q to 1."""
from collections import defaultdict

# Spearman rank correlation = Pearson correlation of the ranks (ties share the average rank).
def spearman(a, b):
    # Convert values to 1-based ranks; a run of equal values gets the mean of its positions.
    def ranks(x):
        order = sorted(range(len(x)), key=lambda i: x[i]); r = [0.0] * len(x); i = 0
        while i < len(x):
            j = i
            while j + 1 < len(x) and x[order[j + 1]] == x[order[i]]: j += 1
            for k in range(i, j + 1): r[order[k]] = (i + j) / 2 + 1   # average of 1-based positions i+1..j+1
            i = j + 1
        return r
    if len(a) < 3: return None   # too few points for a meaningful correlation
    ra, rb = ranks(a), ranks(b); ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    # rho = covariance / (sd_a * sd_b); undefined (None) if either ranking is constant.
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb)); den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return None if den == 0 else num / den

# Party risk score per letter: R(p) = 100 * sum(w*P*L) / sum(w), accumulated question by question.
def letter_scores(answers, Q, weights=None, weighted=True, soft=False):
    """answers: {(letter, qid): {'risky': bool, 'agreement': float}}. Returns {letter: {party: score}}."""
    num, den = defaultdict(float), defaultdict(float)
    for (l, q), a in answers.items():
        if a["risky"] is None: continue   # unanswered questions add nothing to numerator or denominator
        # w = importance weight (1 if unweighted), L = legal enforceability factor, P = risk indicator (0/1, or agreement if soft).
        w = (weights or {}).get(q, Q[q]["weight"]) if weighted else 1.0; L = Q[q]["legal"]["factor"]; P = (a.get("agreement", 1.0) if soft else 1.0) if a["risky"] else 0.0
        num[(l, Q[q]["party"])] += w * P * L; den[(l, Q[q]["party"])] += w
    # Divide and scale to 0-100 for every (letter, party).
    out = defaultdict(dict)
    for (l, p), d in den.items(): out[l][p] = round(100 * num[(l, p)] / d, 2) if d else None
    return out

# Average the letters of each template, since letters of one template are near copies.
def template_scores(ls, template_of):
    by = defaultdict(lambda: defaultdict(list))
    for l, d in ls.items():
        for p, s in d.items():
            if s is not None: by[template_of[l]][p].append(s)
    return {t: {p: round(sum(v) / len(v), 2) for p, v in d.items()} for t, d in by.items()}

def rank_desc(scores):
    """Rank 1 = highest score (most risky)."""
    # Negative score in the key sorts highest first.
    order = sorted(scores, key=lambda t: -scores[t]); return {t: i + 1 for i, t in enumerate(order)}

# RESULT: Spearman vs a Claude agent's ranking (not a human expert), n = 6 templates: employee 0.943, employer 0.771 (m7_results_test_FINAL.json rq4)
def rq4(template_score, expert, party):
    """Spearman between the template ranking implied by a score and the expert's ranking (1 = most risky) for one party."""
    # Only templates that both the expert and the model scored; need at least 3 for a correlation.
    ts = [t for t in expert[party] if t in template_score and party in template_score[t]]
    if len(ts) < 3: return None
    # Negated score so a higher score gives rank 1, matching the expert's "1 = most risky".
    return spearman([-template_score[t][party] for t in ts], [expert[party][t] for t in ts])

# RESULT: 33 employee and 21 employer one-step weight changes; 0 changed the template ranking (m7_results_test_FINAL.json rq4)
def sensitivity(answers, Q, template_of, party):
    """Vary each question's weight one step (0.25) up and down and report whether the template ranking changes."""
    # Baseline ranking with the bank's own weights.
    base = rank_desc({t: d[party] for t, d in template_scores(letter_scores(answers, Q), template_of).items() if party in d}); changed = 0; rhos = []; n = 0
    # Nudge one question's weight at a time, clamped to the allowed range 0.25-1.0.
    for q in {q for (_, q) in answers if Q[q]["party"] == party}:
        for step in (-0.25, 0.25):
            w = {k: Q[k]["weight"] for k in Q}; w[q] = min(1.0, max(0.25, w[q] + step))
            if w[q] == Q[q]["weight"]: continue   # clamped to no change, so nothing to test
            r = rank_desc({t: d[party] for t, d in template_scores(letter_scores(answers, Q, w), template_of).items() if party in d}); n += 1
            # Count rank changes and track how far the new ranking correlates with the base one.
            changed += int(r != base); rho = spearman([base[t] for t in base], [r[t] for t in base]); rhos.append(rho if rho is not None else 1.0)
    return {"variations": n, "changed_ranking": changed, "min_spearman_vs_base": None if not rhos else round(min(rhos), 3), "mean_spearman_vs_base": None if not rhos else round(sum(rhos) / len(rhos), 3)}
