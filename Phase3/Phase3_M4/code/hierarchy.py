"""The written hierarchy rule (design doc, 'Hierarchy rule'): tier and weight come from two scored attributes, never typed by hand.
Severity S: 1 information or paperwork; 2 unequal or costly terms with a limit; 3 money at stake or freedom to work restricted.
Binds after exit E: 0 no, 1 yes.  Enforceability L (0.4 to 1.0) comes from the legal check.  Variability V is computed from labels later.
Tier 1 if S=3, or S=2 and E=1.  Tier 2 if S=2 and E=0.  Tier 3 if S=1.   Weight w = (S + E) / 4, which gives four steps: 0.25, 0.5, 0.75, 1.0.
Party score: R(p) = 100 * sum(w_q * P_q * L_q) / sum(w_q)."""
from collections import Counter
import itertools

# Tier from severity S and binds-after-exit E: tier 1 is the most important group of questions.
# RESULT: bank 0.1 has 15 tier-1, 13 tier-2 and 3 tier-3 questions (Phase3_M4/reports/m4_summary.json)
def tier(S, E):
    if S == 3 or (S == 2 and E == 1): return 1
    if S == 2 and E == 0: return 2
    return 3

# Question weight w = (S+E)/4; S is 1-3 and E is 0-1, so w is one of 0.25, 0.5, 0.75, 1.0.
# RESULT: weights in bank 0.1: 1.0 x 6, 0.75 x 9, 0.5 x 14, 0.25 x 2 questions (Phase3_M4/reports/m4_summary.json)
def weight(S, E):
    return (S + E) / 4

def consensus(values):
    """Median for severity-like ordinal values, majority for binary. Ties go to the higher (more cautious) value."""
    # Count each value, find the most common one(s); on a tie take the largest value (the cautious choice).
    c = Counter(values); top = max(c.values()); best = [v for v, n in c.items() if n == top]
    if len(best) == 1: return best[0]
    return max(best)

# RESULT: three Claude raters (one model family, no people): severity kappa mean 0.74, binds-after-exit 0.96; not evidence of reliability (Phase3_M4/reports/m4_summary.json)
def weighted_kappa(a, b, categories, weights="quadratic"):
    """Cohen's kappa for two raters over ordered categories; quadratic weights for ordinal data, none for nominal."""
    # obs = k x k table of how often rater a said row-category while rater b said column-category (as proportions).
    k = len(categories); idx = {c: i for i, c in enumerate(categories)}; n = len(a)
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b): obs[idx[x]][idx[y]] += 1.0 / n
    # Marginal totals: how often each rater used each category (needed for the chance-agreement part).
    ra = [sum(r) for r in obs]; cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    # Disagreement penalty: 0 on the diagonal; quadratic grows with the square of the distance (scaled to 0..1); else 1.
    def w(i, j): return 0.0 if i == j else ((i - j) ** 2 / (k - 1) ** 2 if weights == "quadratic" else 1.0)
    # kappa = 1 - (observed weighted disagreement / disagreement expected by chance); 1 is perfect, 0 is chance level.
    num = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k))
    den = sum(w(i, j) * ra[i] * cb[j] for i in range(k) for j in range(k))
    return None if den == 0 else 1 - num / den

def rater_agreement(ratings, attr, categories, weights):
    """ratings: {rater: {qid: {'S': .., 'E': ..}}}. Returns pairwise kappas and their mean."""
    # Compare every pair of raters on the questions both rated.
    out = {}
    for r1, r2 in itertools.combinations(sorted(ratings), 2):
        q = sorted(set(ratings[r1]) & set(ratings[r2]))
        out[f"{r1}-{r2}"] = weighted_kappa([ratings[r1][i][attr] for i in q], [ratings[r2][i][attr] for i in q], categories, weights)
    # Average the pairwise kappas, skipping pairs where kappa was undefined (None).
    vals = [v for v in out.values() if v is not None]
    return {"pairs": out, "mean": (sum(vals) / len(vals)) if vals else None}

def party_score(answers):
    """answers: list of (weight, probability_risky, enforceability). Returns 0..100."""
    # Weighted average of risk: sum(w*P*L) / sum(w), scaled to 0-100 (0 if there are no answers).
    num = sum(w * p * l for w, p, l in answers); den = sum(w for w, p, l in answers)
    return 100 * num / den if den else 0.0
