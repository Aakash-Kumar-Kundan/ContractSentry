"""Optional, run on the team machine (needs internet once to download the model): sentence embeddings of the unique development units,
for build_inventory.py --vectors. Same unit order as inventory.load_dev_units(). Phase 2 used all-MiniLM-L6-v2, so the same model is used here.
  pip install sentence-transformers
  python embed_units.py --m1 <Phase3_M1_offer_letters> --m2 <Phase3_M2>      # writes ../units_embeddings.npy
  python build_inventory.py --m1 <...> --m2 <...> --vectors ../units_embeddings.npy --k 45   # writes inventory_embeddings.json, leaves inventory.json alone
Names in cluster_names.json apply only to the TF-IDF run; an embedding run gives unnamed clusters to be named again."""
import numpy as np
from pathlib import Path
from sentence_transformers import SentenceTransformer
import argparse
import inventory as I
# Command-line paths to the milestone 1 and 2 folders.
ap = argparse.ArgumentParser(); ap.add_argument("--m1", required=True, help="path to Phase3_M1_offer_letters"); ap.add_argument("--m2", required=True, help="path to Phase3_M2")
a = ap.parse_args(); I.set_paths(a.m1, a.m2)
letters, units = I.load_dev_units()
# Embed "heading. text" for each unique unit with the small MiniLM model (same model as Phase 2).
model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
docs = [((u["heading"] or "") + ". " + u["text"]) for u in units]
E = model.encode(docs, batch_size=64, show_progress_bar=True, normalize_embeddings=True)
# Save the matrix (one row per unit, unit-length) and print its shape.
np.save(Path(__file__).resolve().parent.parent / "units_embeddings.npy", E)
print(E.shape)
