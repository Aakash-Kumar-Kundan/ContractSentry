"""Milestone 3 runner: cluster the unique units of the DEVELOPMENT letters, name the clusters, compare with the provisional keyword
clause types, and write inventory.json. Usage: python build_inventory.py [--k 45] [--vectors units_embeddings.npy]
With --vectors the clustering uses those unit vectors (same order as the unique units) instead of TF-IDF."""
import argparse, json
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.preprocessing import normalize
import inventory as I

# Output folder = Phase3_M3; cluster names and clause-type groupings were written by a person, not the model.
OUT = Path(__file__).resolve().parent.parent
NAMES = json.load(open(OUT / "cluster_names.json"))   # human-assigned names; see that file

if __name__ == "__main__":
    # Options: number of clusters, optional precomputed vectors, and paths to the M1/M2 folders.
    ap = argparse.ArgumentParser(); ap.add_argument("--k", type=int, default=45); ap.add_argument("--vectors")
    ap.add_argument("--m1", help="path to Phase3_M1_offer_letters"); ap.add_argument("--m2", help="path to Phase3_M2 (the folder with units/)")
    a = ap.parse_args(); I.set_paths(a.m1, a.m2)
    letters, units = I.load_dev_units(); tf, X, Z = I.vectorise(units)
    # Default vectors are TF-IDF+SVD; --vectors swaps in embeddings. Average linkage on cosine distance builds the tree.
    method = "TF-IDF (1-2 grams) + SVD(80) + average-linkage clustering on cosine distance"
    if a.vectors: Z = normalize(np.load(a.vectors)); method = f"vectors from {a.vectors} + average-linkage clustering on cosine distance"
    # RESULT: 45 clusters (risk 21, benefit 11, information 6, administrative 6, artifact 1), grouped into 13 proposed clause types (Phase3_M3/summary.json)
    lab = AgglomerativeClustering(n_clusters=a.k, metric="cosine", linkage="average").fit_predict(Z)
    terms = np.array(tf.get_feature_names_out())
    clusters = []
    # Describe each cluster, biggest first: its 3 most central units, top TF-IDF terms, common headings, templates.
    for c in sorted(set(lab), key=lambda c: -(lab == c).sum()):
        idx = np.where(lab == c)[0]; cen = Z[idx].mean(0); cen /= np.linalg.norm(cen)
        near = idx[np.argsort(-(Z[idx] @ cen))][:3]
        top = [str(t) for t in terms[np.argsort(-np.asarray(X[idx].mean(0)).ravel())[:8]]]
        heads = [h for h, _ in Counter(units[i]["heading"] for i in idx).most_common(3)]
        tmpl = sorted({o["template"] for i in idx for o in units[i]["occurs"]})
        lab_ct = Counter(l for i in idx for l in units[i]["labels"])
        # Human names apply only to the default TF-IDF run with the same k; otherwise mark the cluster as unnamed.
        nm = NAMES["clusters"].get(f"C{c:02d}") if NAMES["applies_to"]["k"] == a.k and not a.vectors else None
        name, rel, rule = (nm[0], nm[1], nm[2]) if nm else ("unnamed_needs_review", "unknown", [])
        clusters.append({"cluster": f"C{c:02d}", "size": int(len(idx)), "templates": tmpl, "n_templates": len(tmpl), "top_terms": top, "top_headings": heads,
                         "provisional_rule_hits": dict(lab_ct), "proposed_name": name, "relevance": rel, "matches_provisional_rules": rule,
                         "status": "proposed, to be confirmed by a person", "examples": [{"unit_uid": units[i]["uid"], "text": units[i]["text"][:300]} for i in near]})
    # how well do the provisional keyword rules agree with the clusters?
    # For each keyword rule, count which clusters its hits land in and whether those clusters are named for it.
    # RESULT: some keyword rules are too broad: only 34% of termination, 38% of relocation_transfer and 61% of confidentiality hits land in clusters named for them (Phase3_M3/summary.json)
    by_rule = defaultdict(lambda: Counter())
    for cl in clusters:
        for r, n in cl["provisional_rule_hits"].items(): by_rule[r][(cl["cluster"], cl["proposed_name"], r in cl["matches_provisional_rules"])] += n
    rules = {}
    for r, cnt in by_rule.items():
        tot = sum(cnt.values()); agree = sum(n for (cid, nm, ok), n in cnt.items() if ok)
        rules[r] = {"units_hit": tot, "in_clusters_named_for_this_rule": agree, "share": round(agree / tot, 2),
                    "top_clusters": [{"cluster": cid, "named": nm, "units": n} for (cid, nm, ok), n in cnt.most_common(4)]}
    # Group clusters into the proposed clause types (keys starting with "_" are notes, not types).
    themes = {}
    named =NAMES["applies_to"]["k"] == a.k and not a.vectors      # the human names and clause-type groups belong to the TF-IDF run only
    for th, cids in (NAMES["proposed_clause_types"].items() if named else []):
        if th.startswith("_"): continue
        cs = [c for c in clusters if c["cluster"] in cids]
        themes[th] = {"clusters": cids, "units": sum(c["size"] for c in cs), "development_templates": sorted({t for c in cs for t in c["templates"]}),
                      "provisional_rules_covered": sorted({r for c in cs for r in c["matches_provisional_rules"]})}
    # Write the inventory (embedding runs go to a separate file so the shipped one is kept) and the unit-to-cluster map.
    covered = {r for v in themes.values() for r in v["provisional_rules_covered"]}
    json.dump({"method": method, "k": a.k, "development_letters": [l for _, _, l in letters], "unique_units": len(units),
               "note": "Built from the 10 development letters only. Identical units across letters of one template are counted once, so TCS (4 letters) does not dominate.",
               "clusters": clusters, "provisional_rules_vs_clusters": rules,
               "proposed_clause_types": themes,
               "provisional_rules_not_found_as_a_cluster_in_development": sorted(set(rules) - covered)},
              open(OUT / ("inventory_embeddings.json" if a.vectors else "inventory.json"), "w"), indent=1, ensure_ascii=False)
    json.dump({u["uid"]: {"cluster": f"C{lab[i]:02d}", "occurs": u["occurs"]} for i, u in enumerate(units)}, open(OUT / ("unit_assignments_embeddings.json" if a.vectors else "unit_assignments.json"), "w"), indent=0)
    # Console summary of the run.
    print("clusters", len(clusters), "| unique units", len(units))
    print("proposed clause types:", {k: (v["units"], len(v["development_templates"])) for k, v in themes.items()})
    print("relevance:", dict(Counter(c["relevance"] for c in clusters)), "| units by relevance:", {r: sum(c["size"] for c in clusters if c["relevance"] == r) for r in {c["relevance"] for c in clusters}})
    print("RULES:", {r: (v["units_hit"], v["share"]) for r, v in rules.items()})
