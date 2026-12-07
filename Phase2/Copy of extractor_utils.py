"""
extractor_utils.py : the tested CUAD clause-extractor utilities, used by Phase 2 notebook P2_01 only.

Run the notebooks in order from the folder that contains this file. Functions marked
"verbatim" are copied unchanged from ContractSentry_Stage1_ModernBERT_CUAD_v3.ipynb (model
code that already ran on your GPU) and from Domain_Text_Analysis_Retrieval_OCR_v2.ipynb (hybrid
tokenizer and custom NER). The OCR itself lives inside notebook 01, as requested.

Quick end-to-end check on any machine (tiny model settings, minutes not hours):
    set the environment variable CS_SMOKE_TEST=1 before starting Jupyter, or put
    os.environ["CS_SMOKE_TEST"] = "1" in a notebook's first cell before `import cs_common`.
Smoke-test numbers are meaningless; they only prove the series runs.
"""
import os, re, json, math, random, time, collections, zipfile, urllib.request, hashlib, shutil
from pathlib import Path
import numpy as np
import pandas as pd
from tqdm.auto import tqdm

PROJECT_DIR = Path(os.environ.get("CS_PROJECT_DIR", Path(__file__).resolve().parent))
SMOKE = os.environ.get("CS_SMOKE_TEST", "0") == "1"

# The categories evaluated on the Indian and US employment sets. All are real CUAD category names whose
# CUAD definitions genuinely apply to employment contracts. Do NOT add "Notice Period To Terminate Renewal":
# in CUAD it means notice to stop a contract renewing, not an employee's notice period, and mapping one onto
# the other would invent errors.
EVAL_CATEGORIES = ["Parties", "Agreement Date", "Effective Date", "Governing Law", "Non-Compete",
                   "No-Solicit Of Employees", "No-Solicit Of Customers", "Ip Ownership Assignment",
                   "Termination For Convenience", "Liquidated Damages", "Non-Disparagement"]

CORPORA = {
    "indian":     {"prefix": "IN", "label": "Indian employment", "dir": PROJECT_DIR / "data" / "indian_contracts"},
}

CONFIG = {
    # ---- model (the v3 defaults that ran on your 32GB GPU) ----
    "MODEL_NAME": "answerdotai/ModernBERT-base",
    "MAX_LENGTH": 4096, "STRIDE": 512,            # 8192 preset: MAX_LENGTH 8192, STRIDE 1024, batch 1, accum 16, needs flash-attn
    "TRAIN_BATCH_SIZE": 4, "GRADIENT_ACCUMULATION_STEPS": 4, "EVAL_BATCH_SIZE": 4,
    "LEARNING_RATE": 1e-4, "NUM_EPOCHS": 4, "WARMUP_RATIO": 0.1,
    "BF16": True, "FP16": False, "USE_FLASH_ATTENTION": True, "GRADIENT_CHECKPOINTING": False,
    "N_BEST": 20, "MAX_ANSWER_LENGTH": 512, "SOFTMAX_TEMPERATURE": 1.0,
    "USE_HARD_NEGATIVE_MINING": True, "HARD_NEGATIVE_FRACTION": 0.7, "SEED": 42,
    "DEBUG_SUBSET": False,
    # ---- evaluation ----
    "BOOTSTRAP_SAMPLES": 1000,
    # ---- OCR (used by notebook 01) ----
    "OCR_ENABLED": True, "OCR_DPI": 200, "OCR_MIN_LONG_SIDE": 2300, "OCR_MIN_CHARS_PER_PAGE": 25,
    "OCR_WARN_CONF": 85, "OCR_RESTORE_RUPEE": "safe",
}
if SMOKE:   # tiny settings so the whole series runs in minutes on a CPU
    CONFIG.update({"MAX_LENGTH": 512, "STRIDE": 128, "TRAIN_BATCH_SIZE": 2, "GRADIENT_ACCUMULATION_STEPS": 1,
                   "EVAL_BATCH_SIZE": 8, "NUM_EPOCHS": 1, "BF16": False, "USE_FLASH_ATTENTION": False,
                   "BOOTSTRAP_SAMPLES": 50, "SMOKE_TRAIN_CONTRACTS": 4, "SMOKE_TEST_CONTRACTS": 2,
                   "SMOKE_MAX_CHARS": 6000})

P = {
    "data": PROJECT_DIR / "data", "cuad": PROJECT_DIR / "data" / "cuad",
    "artifacts": PROJECT_DIR / "artifacts", "corpora": PROJECT_DIR / "artifacts" / "corpora",
    "cache": PROJECT_DIR / "artifacts" / "cache", "model_dir": PROJECT_DIR / "artifacts" / "model" / "final_model",
    "model_pointer": PROJECT_DIR / "artifacts" / "model_location.txt",
    "predictions": PROJECT_DIR / "artifacts" / "predictions", "results": PROJECT_DIR / "results",
    "figures": PROJECT_DIR / "results" / "figures", "annotations": PROJECT_DIR / "annotations",
}
for _k, _p in list(P.items()) + [(n, c["dir"]) for n, c in CORPORA.items()]:
    if _k != "model_dir" and not _p.suffix:        # model_dir only exists once a model is saved
        _p.mkdir(parents=True, exist_ok=True)

DEVICE = None
tokenizer = None          # set by load_tokenizer(); the verbatim windowing code reads this global

def set_seed(seed=None):
    import torch
    seed = CONFIG["SEED"] if seed is None else seed
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)

def get_device():
    global DEVICE
    import torch
    DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
    return DEVICE

def save_json(obj, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)

def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# =====================================================================================
# CUAD data
# =====================================================================================
CUAD_URL = "https://github.com/TheAtticusProject/cuad/raw/main/data.zip"

def ensure_cuad():
    """Download the official CUAD v1 data once; return (train_raw, test_raw)."""
    train_p, test_p = P["cuad"] / "train_separate_questions.json", P["cuad"] / "test.json"
    if not (train_p.exists() and test_p.exists()):
        zp = P["cuad"] / "data.zip"
        if not zp.exists():
            print(f"Downloading CUAD v1 (~18 MB) from {CUAD_URL}")
            urllib.request.urlretrieve(CUAD_URL, zp)
        with zipfile.ZipFile(zp) as z:
            z.extractall(P["cuad"])
    return load_json(train_p), load_json(test_p)

def cuad_questions():
    """{category: CUAD question text}. The question carries CUAD's own definition after 'Details:'."""
    train_raw, _ = ensure_cuad()
    qs = {}
    for art in train_raw["data"]:
        for para in art["paragraphs"]:
            for qa in para["qas"]:
                qs.setdefault(category_from_id(qa["id"]), qa["question"].strip())
    return qs


# =====================================================================================
# CUAD format helpers, from v3 (verbatim)
# =====================================================================================
def flatten_squad(raw, limit_contracts=None):
    """Flatten CUAD's SQuAD-2.0-style nested JSON into a flat list of
    {id, question, context, answers} examples (one per question/answer-span)."""
    examples = []
    data = raw["data"][:limit_contracts] if limit_contracts else raw["data"]
    for art in data:
        for para in art["paragraphs"]:
            context = para["context"]
            for qa in para["qas"]:
                examples.append({
                    "id": qa["id"],
                    "title": art["title"],
                    "question": qa["question"].strip(),
                    "context": context,
                    "answers": {
                        "text": [a["text"] for a in qa["answers"]],
                        "answer_start": [a["answer_start"] for a in qa["answers"]],
                    },
                })
    return examples

def category_from_id(qa_id):
    """CUAD ids look like '<contract_title>__<Category Name>_<span_index>'."""
    after = qa_id.split("__")[-1]
    return re.sub(r"_\d+$", "", after)

# =====================================================================================
# Sliding-window tokenization and class balancing, from v3 (verbatim)
# =====================================================================================
import torch

def make_windows(question, context, max_length, stride):
    """Slide a window over `context` (by token->char alignment) so the WHOLE
    context is guaranteed to be covered. Returns list of (char_start, window_text)."""
    context_enc = tokenizer(context, add_special_tokens=False, return_offsets_mapping=True)
    context_ids = context_enc["input_ids"]
    context_offsets = context_enc["offset_mapping"]
    if len(context_ids) == 0:
        return [(0, "")]
    q_ids = tokenizer(question, add_special_tokens=False)["input_ids"]
    special_overhead = tokenizer.num_special_tokens_to_add(pair=True)
    max_context_tokens = max_length - len(q_ids) - special_overhead
    if max_context_tokens <= stride:
        raise ValueError("max_length too small relative to question length + stride; increase MAX_LENGTH or shorten STRIDE.")
    window_step = max_context_tokens - stride

    windows = []
    start, n = 0, len(context_ids)
    while True:
        end = min(start + max_context_tokens, n)
        char_start = context_offsets[start][0]
        char_end = context_offsets[end - 1][1]
        windows.append((char_start, context[char_start:char_end]))
        if end >= n:
            break
        start += window_step
    return windows

def encode_example(example, max_length, stride, is_train):
    """Tokenize one QA example into one-or-more window features.
    If is_train: also compute start/end token positions (for the loss).
    Always: keep offset_mapping (remapped to GLOBAL context chars) + example_id
    so predictions can be traced back and aggregated across windows later."""
    feats = []
    windows = make_windows(example["question"], example["context"], max_length, stride)
    answers = example["answers"]
    has_answer = len(answers["text"]) > 0
    gold_start_char = answers["answer_start"][0] if has_answer else None
    gold_end_char = (gold_start_char + len(answers["text"][0])) if has_answer else None

    for char_start, wtext in windows:
        enc = tokenizer(example["question"], wtext, max_length=max_length, truncation="only_second",
                         padding="max_length", return_offsets_mapping=True)
        seq_ids = enc.sequence_ids(0)
        offsets = [
            (o[0] + char_start, o[1] + char_start) if seq_ids[k] == 1 else None
            for k, o in enumerate(enc["offset_mapping"])
        ]
        feat = {
            "example_id": example["id"],
            "input_ids": enc["input_ids"],
            "attention_mask": enc["attention_mask"],
            "offset_mapping": offsets,
        }
        if is_train:
            cls_index = 0
            if not has_answer:
                feat["start_position"], feat["end_position"] = cls_index, cls_index
                feat["is_positive"] = False
            else:
                covers = any(o is not None and o[0] <= gold_start_char and o[1] >= gold_end_char for o in offsets)
                if not covers:
                    feat["start_position"], feat["end_position"] = cls_index, cls_index
                    feat["is_positive"] = False
                else:
                    tok_start = next(k for k, o in enumerate(offsets) if o is not None and o[0] <= gold_start_char < o[1])
                    tok_end = next(k for k, o in enumerate(offsets) if o is not None and o[0] < gold_end_char <= o[1])
                    feat["start_position"], feat["end_position"] = tok_start, tok_end
                    feat["is_positive"] = True
        feats.append(feat)
    return feats

STOPWORDS = set("the a an of to in and or for is are be shall this that any which contains related parts highlight review lawyer details".split())

def category_keywords(question):
    words = re.findall(r"[a-zA-Z]+", question.lower())
    return set(w for w in words if len(w) > 3 and w not in STOPWORDS)

def hard_negative_score(window_text, keywords):
    text_words = set(re.findall(r"[a-zA-Z]+", window_text.lower()))
    return len(text_words & keywords)

def build_balanced_train_features(examples, max_length, stride, use_hard_negative_mining, hard_neg_fraction, seed=42):
    rng = random.Random(seed)
    all_feats = []
    n_pos_total, n_neg_kept_total, n_neg_seen_total = 0, 0, 0

    for example in tqdm(examples, desc="Encoding + balancing train examples"):
        feats = encode_example(example, max_length, stride, is_train=True)
        pos_feats = [f for f in feats if f["is_positive"]]
        neg_feats = [f for f in feats if not f["is_positive"]]
        n_pos_total += len(pos_feats)
        n_neg_seen_total += len(neg_feats)

        all_feats.extend(pos_feats)

        if len(neg_feats) == 0:
            continue
        keep_frac = min(1.0, max(len(pos_feats), 1) / max(len(neg_feats), 1))
        n_keep = max(1, int(round(keep_frac * len(neg_feats)))) if len(pos_feats) > 0 else 0
        n_keep = min(n_keep, len(neg_feats))
        if n_keep == 0:
            continue

        if use_hard_negative_mining:
            keywords = category_keywords(example["question"])
            scored = []
            for f in neg_feats:
                ctx_chars = [o for o in f["offset_mapping"] if o is not None]
                wtext = example["context"][ctx_chars[0][0]:ctx_chars[-1][1]] if ctx_chars else ""
                scored.append((hard_negative_score(wtext, keywords), f))
            scored.sort(key=lambda x: x[0], reverse=True)
            n_hard = int(round(n_keep * hard_neg_fraction))
            hard_pool = [f for score, f in scored if score > 0][:n_hard]
            hard_pool_ids = set(id(f) for f in hard_pool)
            remaining_pool = [f for f in neg_feats if id(f) not in hard_pool_ids]
            rng.shuffle(remaining_pool)
            n_random = n_keep - len(hard_pool)
            kept_neg = hard_pool + remaining_pool[:max(0, n_random)]
        else:
            shuffled = neg_feats[:]
            rng.shuffle(shuffled)
            kept_neg = shuffled[:n_keep]

        n_neg_kept_total += len(kept_neg)
        all_feats.extend(kept_neg)

    print(f"\nPositive windows: {n_pos_total}")
    print(f"Negative windows seen: {n_neg_seen_total}, kept after (hard-negative-aware) downsampling: {n_neg_kept_total}")
    print(f"Final train feature count: {len(all_feats)}  (~{n_neg_kept_total / max(n_pos_total,1):.2f} negatives per positive)")
    rng.shuffle(all_feats)
    return all_feats

# =====================================================================================
# Dataset, evaluation features, inference, post-processing, from v3 (verbatim)
# =====================================================================================
class QAFeaturesDataset(torch.utils.data.Dataset):
    def __init__(self, features):
        self.features = features

    def __len__(self):
        return len(self.features)

    def __getitem__(self, idx):
        f = self.features[idx]
        item = {
            "input_ids": torch.tensor(f["input_ids"], dtype=torch.long),
            "attention_mask": torch.tensor(f["attention_mask"], dtype=torch.long),
        }
        if "start_position" in f:
            item["start_positions"] = torch.tensor(f["start_position"], dtype=torch.long)
            item["end_positions"] = torch.tensor(f["end_position"], dtype=torch.long)
        return item

def build_eval_features(examples, max_length, stride):
    all_feats = []
    for example in tqdm(examples, desc="Encoding eval examples"):
        feats = encode_example(example, max_length, stride, is_train=False)
        all_feats.extend(feats)
    return all_feats

@torch.no_grad()
def run_inference(model, features, batch_size=8, device="cuda"):
    """v2: runs under autocast (matches training dtype) and reports OOM actionably."""
    model.eval()
    _amp_dtype = torch.bfloat16 if CONFIG["BF16"] else torch.float16
    _use_amp = (CONFIG["BF16"] or CONFIG["FP16"]) and torch.cuda.is_available()

    all_start_logits, all_end_logits = [], []
    try:
        for i in tqdm(range(0, len(features), batch_size), desc="Inference"):
            batch = features[i:i+batch_size]
            input_ids = torch.tensor([f["input_ids"] for f in batch], dtype=torch.long).to(device)
            attention_mask = torch.tensor([f["attention_mask"] for f in batch], dtype=torch.long).to(device)
            with torch.amp.autocast("cuda", dtype=_amp_dtype, enabled=_use_amp):
                outputs = model(input_ids=input_ids, attention_mask=attention_mask)
            # cast to float32 before numpy -- bf16 isn't directly convertible
            all_start_logits.append(outputs.start_logits.float().detach().cpu().numpy())
            all_end_logits.append(outputs.end_logits.float().detach().cpu().numpy())
    except torch.cuda.OutOfMemoryError:
        raise RuntimeError(
            f"OOM during inference at EVAL_BATCH_SIZE={batch_size}. "
            "Lower CONFIG['EVAL_BATCH_SIZE'] (try 2, then 1) and re-run this cell. "
            "Training weights are already saved, so you do NOT need to retrain."
        )

    return np.concatenate(all_start_logits, axis=0), np.concatenate(all_end_logits, axis=0)

def postprocess_predictions(examples, features, start_logits, end_logits, n_best=20, max_answer_length=512, softmax_temperature=1.0):
    example_id_to_context = {e["id"]: e["context"] for e in examples}
    features_per_example = collections.defaultdict(list)
    for i, f in enumerate(features):
        features_per_example[f["example_id"]].append(i)

    all_nbest = {}
    for example_id, feat_indices in tqdm(features_per_example.items(), desc="Postprocessing"):
        context = example_id_to_context[example_id]
        prelim = []
        min_null_score = None
        for fi in feat_indices:
            sl, el = start_logits[fi], end_logits[fi]
            offsets = features[fi]["offset_mapping"]
            null_score = float(sl[0] + el[0])
            if min_null_score is None or null_score < min_null_score:
                min_null_score = null_score
            s_idx = np.argsort(sl)[-n_best:][::-1]
            e_idx = np.argsort(el)[-n_best:][::-1]
            for s in s_idx:
                for e in e_idx:
                    if offsets[s] is None or offsets[e] is None:
                        continue
                    if e < s or (e - s + 1) > max_answer_length:
                        continue
                    prelim.append({"score": float(sl[s] + el[e]), "text": context[offsets[s][0]:offsets[e][1]]})
        prelim.append({"score": min_null_score, "text": ""})
        prelim = sorted(prelim, key=lambda x: x["score"], reverse=True)[:n_best]
        scores = np.array([p["score"] for p in prelim]) / max(softmax_temperature, 1e-6)
        probs = np.exp(scores - scores.max())
        probs = probs / probs.sum()
        for p, prob in zip(prelim, probs):
            p["probability"] = float(prob)
        all_nbest[example_id] = prelim
    return all_nbest

# =====================================================================================
# CUAD's official metrics (ported from evaluate.py), from v3 (verbatim)
# =====================================================================================
from sklearn import metrics as skmetrics

IOU_THRESH = 0.5

def get_jaccard(gt, pred):
    for token in [".", ",", ";", ":"]:
        gt = gt.replace(token, "")
        pred = pred.replace(token, "")
    gt, pred = gt.lower().replace("/", " "), pred.lower().replace("/", " ")
    gt_words, pred_words = set(gt.split(" ")), set(pred.split(" "))
    union = gt_words.union(pred_words)
    return len(gt_words.intersection(pred_words)) / len(union) if union else 0.0

def get_preds(nbest_preds_dict, conf=None):
    results = {}
    for qid, pred_list in nbest_preds_dict.items():
        preds = {p["text"]: p["probability"] for p in pred_list if p["text"] != ""}
        results[qid] = [t for t, prob in preds.items() if prob > conf]
    return results

def compute_precision_recall(gt_dict, preds_dict, category=None):
    tp, fp, fn = 0, 0, 0
    for key in gt_dict:
        if category and category not in key:
            continue
        substr_ok = "Parties" in key
        answers, preds = gt_dict[key], preds_dict[key]
        if len(answers) == 0:
            fp += len(preds)
        else:
            for ans in answers:
                match = any(get_jaccard(ans, p) >= IOU_THRESH or (substr_ok and ans in p) for p in preds)
                tp += 1 if match else 0
                fn += 0 if match else 1
            for p in preds:
                match = any(get_jaccard(ans, p) >= IOU_THRESH or (substr_ok and ans in p) for ans in answers)
                fp += 0 if match else 1
    precision = tp / (tp + fp) if (tp + fp) > 0 else np.nan
    recall = tp / (tp + fn) if (tp + fn) > 0 else np.nan
    return precision, recall

def process_precisions(precision):
    p = list(precision)[::-1]
    for i in range(1, len(p)):
        p[i] = max(p[i - 1], p[i])
    return p[::-1]

def get_prec_at_recall(precisions, recalls, recall_thresh=0.9):
    processed = process_precisions(precisions)
    for prec, recall in zip(processed, recalls):
        if recall >= recall_thresh:
            return prec
    return 0

def get_precisions_recalls(pred_dict, gt_dict, category=None):
    precisions, recalls = [1], [0]
    for conf in list(np.arange(0.99, 0, -0.01)) + [0.001, 0]:
        thresholded = get_preds(pred_dict, conf)
        prec, recall = compute_precision_recall(gt_dict, thresholded, category=category)
        precisions.append(prec)
        recalls.append(recall)
    return precisions, recalls

def get_aupr(precisions, recalls):
    processed = process_precisions(precisions)
    aupr = skmetrics.auc(recalls, processed)
    return 0 if np.isnan(aupr) else aupr

def get_answers_dict(raw_json):
    results = {}
    for art in raw_json["data"]:
        for para in art["paragraphs"]:
            for qa in para["qas"]:
                results[qa["id"]] = [a["text"] for a in qa["answers"]]
    return results

# =====================================================================================
# Hybrid tokenizer and domain entities, from the Assessment-1 notebook (verbatim)
# =====================================================================================
from spacy.util import filter_spans

ABBREVIATIONS = r"(?:Pvt|Ltd|Co|Inc|No|Rs|Sr|Jr|Dr|Mr|Mrs|Ms|viz|approx|Govt|Dept)\.|w\.e\.f\.|i\.e\.|e\.g\.|a\.m\.|p\.m\.|B\.Tech|M\.Tech|B\.E\.|M\.B\.A\.|etc\."

# ORDER MATTERS: most specific first.
CUSTOM_PATTERNS = [
    ("MONEY",   r"(?:₹|Rs\.?|INR)\s?\d[\d,]*(?:\.\d+)?(?:/-)?(?:\s?(?:LPA|lakhs?|crores?))?"),
    ("STATUTE", r"(?:[A-Z][a-z]+\s)+Act,?\s\d{4}|(?:Section|Sec\.)\s\d+[A-Z]?(?:\(\d+\))?"),
    ("CLAUSE",  r"(?:Clause|Article)\s\d+(?:\.\d+)*(?:\([a-z]{1,3}\))?|\b\d+\.\d+(?:\.\d+)*\([a-z]{1,3}\)"),
    ("DATE",    r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
    ("TIME",    r"\b\d{1,2}(?::\d{2})?\s?(?:a\.m\.|p\.m\.)"),
    ("ABBR",    ABBREVIATIONS),
    ("HYPHEN",  r"\b[A-Za-z]+(?:-[A-Za-z]+)+\b"),
    ("NUMBER",  r"\b\d+(?:,\d+)*(?:\.\d+)?\b"),
    ("WORD",    r"[A-Za-z]+(?:'[a-z]+)?"),
    ("PUNCT",   r"[^\w\s]"),
]

CUSTOM_RE = re.compile("|".join(f"(?P<{n}>{p})" for n, p in CUSTOM_PATTERNS))

PROTECTED = {"MONEY", "STATUTE", "CLAUSE", "DATE", "TIME", "ABBR", "HYPHEN"}

def custom_tokenize(text, with_types=False):
    out = [(m.group(), m.lastgroup) for m in CUSTOM_RE.finditer(text)]
    return out if with_types else [t for t, _ in out]

def hybrid_doc(text):
    """spaCy tokenization, then merge every span the custom rules protect."""
    d = nlp.tokenizer(text)
    spans = []
    for m in CUSTOM_RE.finditer(text):
        if m.lastgroup in PROTECTED:
            sp = d.char_span(m.start(), m.end(), alignment_mode="expand")
            if sp is not None and len(sp) > 1:
                spans.append(sp)
    with d.retokenize() as retok:
        for sp in filter_spans(spans):
            retok.merge(sp)
    return d

def hybrid_tokenize(text):
    return [t.text for t in hybrid_doc(text) if not t.is_space]

DOMAIN_ENT_PATTERNS = [
    ("MONEY", CUSTOM_PATTERNS[0][1]),
    ("DATE", r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),       # spaCy misses slash dates common in Indian contracts
    ("LAW", r"(?:Section|Sec\.)\s\d+[A-Z]?(?:\(\d+\))?|(?:[A-Z][a-z]+\s)+Act,?\s\d{4}"),
    ("DURATION", r"\b\d+\s*(?:\([a-z\- ]+\)\s*)?(?:days?|weeks?|months?|years?)\b"),
    ("DESIGNATION", r"\b(?:(?:Senior|Junior|Lead|Principal|Associate|Chief)\s)?(?:(?:Software|Data|Research|Sales|"
                    r"Marketing|HR|Finance|Product|Technical)\s)?(?:Engineer|Developer|Analyst|Manager|Consultant|"
                    r"Executive|Scientist|Designer|Officer|Architect)\b"),
]

def domain_entities(doc):
    new = []
    for label, pat in DOMAIN_ENT_PATTERNS:
        for m in re.finditer(pat, doc.text):
            sp = doc.char_span(m.start(), m.end(), label=label, alignment_mode="expand")
            if sp is not None:
                new.append(sp)
    kept = [e for e in doc.ents if not any(e.start < n.end and n.start < e.end for n in new)]
    doc.ents = filter_spans(new + kept)
    return doc

# =====================================================================================
# Model loading
# =====================================================================================
def load_tokenizer(name_or_dir):
    global tokenizer
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(str(name_or_dir))
    return tokenizer

def load_model(name_or_dir, for_training=False):
    """Flash Attention 2 when installed, SDPA otherwise.
    for_training=True keeps the weights in float32. That is essential: the Trainer's bf16=True is MIXED precision and
    needs full-precision master weights. Weights loaded in bf16 hold only 2-3 significant digits, so most optimizer
    updates round away (measured on ModernBERT: only 19% of weights change per step at lr 1e-4, 5% at 2e-5).
    That bug is why the v3/v4 runs scored AUPR near zero. For inference, bf16 weights are fine and halve memory."""
    import torch
    from transformers import AutoModelForQuestionAnswering
    dev = get_device()
    if for_training:
        dtype = torch.float32
    else:
        dtype = torch.bfloat16 if (CONFIG["BF16"] and dev == "cuda") else (torch.float16 if (CONFIG["FP16"] and dev == "cuda") else torch.float32)
    attn = "sdpa"
    if CONFIG["USE_FLASH_ATTENTION"] and dev == "cuda":
        try:
            import flash_attn  # noqa: F401
            attn = "flash_attention_2"
        except ImportError:
            print("flash-attn not installed: using SDPA attention.")
            if CONFIG["MAX_LENGTH"] >= 8192:
                print("!! MAX_LENGTH >= 8192 with SDPA will very likely run out of memory. Use the 4096 preset or install flash-attn.")
    try:
        model = AutoModelForQuestionAnswering.from_pretrained(str(name_or_dir), attn_implementation=attn, dtype=dtype)
    except (TypeError, ValueError) as e:
        print(f"Custom load failed ({type(e).__name__}); retrying with defaults.")
        model = AutoModelForQuestionAnswering.from_pretrained(str(name_or_dir)); attn = "default"
    model.to(dev)
    if CONFIG["GRADIENT_CHECKPOINTING"]:
        model.gradient_checkpointing_enable(); model.config.use_cache = False
    print(f"Model: {name_or_dir} | {sum(p.numel() for p in model.parameters())/1e6:.1f}M params | attention={attn} | dtype={dtype} | device={dev}")
    return model

def trained_model_dir():
    """Where notebook 02 recorded the trained model (its own output, or a model you trained earlier with v3)."""
    if not P["model_pointer"].exists():
        raise FileNotFoundError("No trained model recorded yet. Run notebook 02 first.")
    d = Path(P["model_pointer"].read_text().strip())
    if not (d / "config.json").exists():
        raise FileNotFoundError(f"The recorded model folder {d} has no config.json. Re-run notebook 02.")
    return d

def model_signature(model_dir):
    """Changes whenever the model files change, so cached predictions are never reused for a different model."""
    h = hashlib.md5()
    for f in sorted(Path(model_dir).glob("*")):
        if f.is_file():
            st = f.stat(); h.update(f"{f.name}|{st.st_size}|{st.st_mtime_ns}".encode())
    return h.hexdigest()[:12]


# =====================================================================================
# Prediction on any corpus
# =====================================================================================
def corpus_examples(texts, categories, questions):
    """texts: {doc_id: text}. One SQuAD-style example per (document, category); ids look like 'IN01__Governing Law'."""
    ex = []
    for did, text in texts.items():
        if SMOKE:
            text = text[:CONFIG["SMOKE_MAX_CHARS"]]
        for cat in categories:
            ex.append({"id": f"{did}__{cat}", "title": did, "question": questions[cat], "context": text,
                       "answers": {"text": [], "answer_start": []}})
    return ex

def predict(model, examples, desc="Predicting"):
    """Windowing -> inference -> n-best aggregation across windows (the v3 pipeline)."""
    feats = build_eval_features(examples, CONFIG["MAX_LENGTH"], CONFIG["STRIDE"])
    start, end = run_inference(model, feats, batch_size=CONFIG["EVAL_BATCH_SIZE"], device=DEVICE or get_device())
    return postprocess_predictions(examples, feats, start, end, n_best=CONFIG["N_BEST"],
                                   max_answer_length=CONFIG["MAX_ANSWER_LENGTH"],
                                   softmax_temperature=CONFIG["SOFTMAX_TEMPERATURE"])


# =====================================================================================
# Gold annotations (written in notebook 03)
# =====================================================================================
ANSWER_SEP = " || "

def gold_path(corpus):
    return P["annotations"] / f"gold_{corpus}.csv"

def load_gold(corpus, categories=None):
    """-> (gt, reviewed_df). gt = {'IN01__Governing Law': [answer texts]} with [] meaning 'clause absent'.
    Rows you have not reviewed yet (blank status) are left out, so 'not annotated' is never mistaken for 'absent'."""
    p = gold_path(corpus)
    if not p.exists():
        raise FileNotFoundError(f"{p} not found. Run notebook 03 and fill it in.")
    df = pd.read_csv(p, dtype=str).fillna("")
    df["status"] = df["status"].str.strip().str.lower()
    df = df[df.status.isin(["present", "absent"])]
    if categories:
        df = df[df.category.isin(categories)]
    gt = {}
    for r in df.itertuples():
        answers = [a.strip() for a in r.gold_answer_text.split(ANSWER_SEP.strip()) if a.strip()] if r.status == "present" else []
        gt[f"{r.doc_id}__{r.category}"] = answers
    return gt, df


# =====================================================================================
# Metrics: CUAD's official ones, plus simple top-1 rates, plus bootstrap intervals over documents
# =====================================================================================
def official_metrics(nbest, gt):
    nb = {k: v for k, v in nbest.items() if k in gt}
    g = {k: gt[k] for k in nb}
    if not g:
        return {"AUPR": np.nan, "P@80R": np.nan, "P@90R": np.nan}
    precisions, recalls = get_precisions_recalls(nb, g)
    return {"AUPR": get_aupr(precisions, recalls), "P@80R": get_prec_at_recall(precisions, recalls, 0.8),
            "P@90R": get_prec_at_recall(precisions, recalls, 0.9)}

def top1(nbest, key):
    preds = nbest.get(key, [])
    return preds[0]["text"] if preds else ""

def top1_match(pred, answers, category=""):
    return bool(pred) and any(get_jaccard(a, pred) >= IOU_THRESH or ("Parties" in category and a in pred) for a in answers)

def top1_metrics(nbest, gt):
    """Hit rate: share of present clauses whose top prediction matches (Jaccard >= 0.5).
    False-alarm rate: share of absent clauses where the top prediction is not 'no answer'."""
    hits = pres = fa = absn = 0
    for k, answers in gt.items():
        if k not in nbest: continue
        pred = top1(nbest, k)
        if answers:
            pres += 1; hits += top1_match(pred, answers, k)
        else:
            absn += 1; fa += bool(pred)
    return {"hit_rate": hits / pres if pres else np.nan, "false_alarm_rate": fa / absn if absn else np.nan,
            "n_present": pres, "n_absent": absn}

def all_metrics(nbest, gt):
    return {**official_metrics(nbest, gt), **top1_metrics(nbest, gt)}

def _docs_of(gt):
    by_doc = collections.defaultdict(list)
    for k in gt:
        by_doc[k.split("__")[0]].append(k)
    return by_doc

def _resample_metric(nbests, gt, metric, sample, by_doc):
    out = []
    for nbest in nbests:
        g, nb = {}, {}
        for i, d in enumerate(sample):
            for k in by_doc[d]:
                kk = f"{k}#{i}"; g[kk] = gt[k]; nb[kk] = nbest.get(k, [])
        out.append(all_metrics(nb, g)[metric])
    return out

def bootstrap_dist(nbest, gt, metric, n=None, seed=0):
    """Bootstrap distribution of one metric, resampling DOCUMENTS (clauses in one contract are not independent)."""
    n = n or CONFIG["BOOTSTRAP_SAMPLES"]; by_doc = _docs_of(gt); docs = sorted(by_doc)
    rng = np.random.default_rng(seed); vals = []
    for _ in range(n):
        v = _resample_metric([nbest], gt, metric, rng.choice(docs, size=len(docs), replace=True), by_doc)[0]
        if not (isinstance(v, float) and np.isnan(v)):
            vals.append(v)
    return np.array(vals)

def ci(dist):
    return (float(np.percentile(dist, 2.5)), float(np.percentile(dist, 97.5))) if len(dist) else (np.nan, np.nan)

def bootstrap_ci(nbest, gt, metric, n=None, seed=0):
    return ci(bootstrap_dist(nbest, gt, metric, n, seed))

def paired_diff_ci(nbest_a, nbest_b, gt, metric, n=None, seed=0):
    """95% interval for metric(A) - metric(B) on the SAME documents (e.g. clean vs raw text of the same contracts)."""
    n = n or CONFIG["BOOTSTRAP_SAMPLES"]; by_doc = _docs_of(gt); docs = sorted(by_doc)
    rng = np.random.default_rng(seed); diffs = []
    for _ in range(n):
        a, b = _resample_metric([nbest_a, nbest_b], gt, metric, rng.choice(docs, size=len(docs), replace=True), by_doc)
        if not any(isinstance(v, float) and np.isnan(v) for v in (a, b)):
            diffs.append(a - b)
    return ci(np.array(diffs))

def independent_diff_ci(dist_a, dist_b, seed=0):
    """95% interval for A - B when A and B are different document sets (e.g. US vs Indian contracts)."""
    if not len(dist_a) or not len(dist_b):
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed); m = min(len(dist_a), len(dist_b))
    return ci(rng.choice(dist_a, m) - rng.choice(dist_b, m))


# =====================================================================================
# Hybrid tokenizer and custom NER (verbatim from the Assessment-1 notebook), loaded on demand
# =====================================================================================
nlp = None
nlp_custom = None

def load_spacy():
    """Loads spaCy and the custom NER pipeline used by notebooks 01 and 05."""
    global nlp, nlp_custom
    import spacy
    from spacy.language import Language
    if nlp is None:
        try:
            nlp = spacy.load("en_core_web_sm")
        except OSError:
            from spacy.cli import download
            download("en_core_web_sm"); nlp = spacy.load("en_core_web_sm")
        nlp.max_length = 3_000_000
        if not Language.has_factory("domain_entities"):
            Language.component("domain_entities")(domain_entities)
        nlp_custom = spacy.load("en_core_web_sm"); nlp_custom.max_length = 3_000_000
        nlp_custom.add_pipe("domain_entities", after="ner")
    return nlp, nlp_custom
