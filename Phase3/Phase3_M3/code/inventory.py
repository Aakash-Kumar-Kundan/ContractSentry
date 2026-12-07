"""Milestone 3 / stage 3a: clause inventory. Group the units of the DEVELOPMENT letters by meaning, so the corpus decides which
clause types (and so which questions) are needed. Method here: TF-IDF + SVD + clustering; the same script accepts any other
unit vectors (for example MiniLM embeddings, see embed_units.py) through --vectors. Only development letters are read."""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import normalize

# Default locations of the milestone 1 and 2 folders (siblings of Phase3_M3).
ROOT = Path(__file__).resolve().parent.parent.parent
M1, M2 = ROOT / "Phase3_M1_offer_letters", ROOT / "Phase3_M2"

def set_paths(m1=None, m2=None):
    """Point at the milestone 1 and milestone 2 folders (they need not be siblings of this folder)."""
    global M1, M2
    if m1: M1 = Path(m1)
    if m2: M2 = Path(m2)

# Normal form used to spot identical units: lowercase, every digit becomes "#", whitespace collapsed.
def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"\d", "#", t.lower())).strip()

# Collect the units of the development letters only (per split.json), merging duplicates across letters.
# RESULT: 1,048 units in the 10 development letters reduce to 574 unique units; 45% are exact template repeats (Phase3_M3/summary.json)
def load_dev_units():
    split = json.load(open(M1 / "split.json"))["sets"]["development"]
    letters = [(t["template_id"], t["employer"], l) for t in split["templates"] for l in t["letters"]]
    # One entry per distinct normalised text; "occurs" records every letter/template/unit where it appears, so
    # template boilerplate counts once and one employer does not dominate.
    uniq = {}
    for tid, emp, l in letters:
        for u in json.load(open(M2 / "units" / f"{l}.json"))["units"]:
            k = norm(u["text"])
            if k not in uniq:
                uniq[k] = {"text": u["text"], "heading": u["heading"], "labels": u["clause_labels"], "occurs": []}
            uniq[k]["occurs"].append({"letter": l, "template": tid, "unit": u["id"]})
    # Give each unique unit a stable id D0000, D0001, ... (dict order = first appearance).
    units = list(uniq.values())
    for i, u in enumerate(units): u["uid"] = f"D{i:04d}"
    return letters, units

# Turn units into vectors: TF-IDF on text (heading repeated twice to weight it), then SVD to 80 dimensions.
def vectorise(units):
    docs =[((u["heading"] or "") + " . ") * 2 + u["text"] for u in units]
    # Words and word pairs; ignore terms in <2 units or in >40% of units; words need 2+ letters.
    tf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=2, max_df=0.4, token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b")
    X = tf.fit_transform(docs)
    # Fixed random_state keeps the result reproducible; unit-length rows make dot products equal cosine similarity.
    Z = normalize(TruncatedSVD(n_components=min(80, X.shape[1] - 1), random_state=2026).fit_transform(X))
    return tf, X, Z

# Help pick the number of clusters: silhouette score (higher = tighter, better separated) for each candidate k.
def choose_k(Z, lo=20, hi=60, step=5):
    res = {}
    for k in range(lo, hi + 1, step):
        lab = AgglomerativeClustering(n_clusters=k, metric="cosine", linkage="average").fit_predict(Z)
        res[k] = float(silhouette_score(Z, lab, metric="cosine"))
    return res

# Quick diagnostic when run directly: corpus size and silhouette scores for k = 20..60.
if __name__ == "__main__":
    letters, units = load_dev_units()
    tf, X, Z = vectorise(units)
    print("letters", len(letters), "| unique units", len(units), "| tfidf terms", X.shape[1])
    print({k: round(v, 3) for k, v in choose_k(Z).items()})
