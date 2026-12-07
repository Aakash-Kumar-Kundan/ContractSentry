"""Intervals that resample TEMPLATES, not letters or answers: letters of one template are near copies, so the template is the unit of independence.
With only a handful of test templates the intervals are wide; that is the honest size of the evidence."""
import random
from collections import defaultdict

# Group rows by template id.
def _groups(rows):
    g = defaultdict(list)
    for r in rows: g[r["template"]].append(r)
    return g

# One bootstrap draw: pick as many templates as there are, with replacement.
def draw(templates, rng): return [templates[rng.randrange(len(templates))] for _ in templates]

# Template-level bootstrap (callers use B=1000, seed 2026 so results are reproducible).
# RESULT: main arm 77.8% [63.4, 82.3] agreement with agent-made provisional labels (not accuracy), 523 test rows, 6 templates, B = 1000, seed 2026
# (Phase3_M7/reports/m7_results_test_FINAL.json bootstrap_over_templates)
def bootstrap(arms, metric, B=2000, seed=2026):
    """arms: {name: joined rows}. metric: rows -> number or None. Returns per-arm estimate and 95% percentile interval, and the paired difference of every arm against the first."""
    names = list(arms); groups = {n: _groups(arms[n]) for n in names}; templates = sorted(set().union(*[set(g) for g in groups.values()]))
    rng = random.Random(seed); samples = {n: [] for n in names}
    # Same template picks are used for every arm, so arm differences are properly paired.
    for _ in range(B):
        picks = draw(templates, rng)
        for n in names:
            rs = [r for t in picks for r in groups[n].get(t, [])]; samples[n].append(metric(rs))
    # 95% percentile interval: the 2.5th and 97.5th percentiles of the sorted bootstrap values.
    def ci(v):
        v = sorted(x for x in v if x is not None)
        return None if len(v) < 20 else [round(v[int(0.025 * len(v))], 4), round(v[min(len(v) - 1, int(0.975 * len(v)))], 4)]
    out = {"templates_resampled": len(templates), "B": B, "seed": seed, "arms": {}}
    # Point estimate on the real data plus the bootstrap interval, per arm.
    for n in names:
        est = metric(arms[n]); out["arms"][n] = {"estimate": None if est is None else round(est, 4), "ci95": ci(samples[n])}
    # Paired difference of each other arm minus the first (baseline) arm, per bootstrap draw.
    base = names[0]
    for n in names[1:]:
        d = [None if a is None or b is None else a - b for a, b in zip(samples[n], samples[base])]
        e0, e1 = metric(arms[n]), metric(arms[base]); out["arms"][n]["difference_vs_" + base] = {"estimate": None if e0 is None or e1 is None else round(e0 - e1, 4), "ci95": ci(d)}
    return out
