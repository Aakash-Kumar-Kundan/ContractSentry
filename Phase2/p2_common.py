"""
p2_common.py : shared code for the ContractSentry Phase 2 notebooks (P2_00 to P2_08).

Phase 2 builds the decision layer: for each party's question bank (question_banks/*.json), a fine-tuned, calibrated
Laya model answers every question about every paragraph ("unit") of a contract, and the unit-level answers are
aggregated into one calibrated probability per (contract, question).

Run the notebooks in order from the folder that contains this file. Set CS_SMOKE_TEST=1 for a tiny end-to-end check.
"""
import os, re, json, math, random, hashlib, collections, zipfile, urllib.request, warnings
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_DIR = Path(os.environ.get("CS_PROJECT_DIR", Path(__file__).resolve().parent))
SMOKE = os.environ.get("CS_SMOKE_TEST", "0") == "1"

_A = PROJECT_DIR / "artifacts"
P = {
    "data": PROJECT_DIR / "data", "contracts": PROJECT_DIR / "data" / "indian_contracts", "cuad": PROJECT_DIR / "data" / "cuad",
    "artifacts": _A, "raw": _A / "corpora" / "indian" / "raw", "clean": _A / "corpora" / "indian" / "clean",
    "cache": _A / "cache", "units": _A / "units", "candidates": _A / "candidates", "aliases": _A / "aliases",
    "training": _A / "training", "models": _A / "models", "scores": _A / "scores", "outputs": _A / "outputs",
    "banks": PROJECT_DIR / "question_banks", "annotations": PROJECT_DIR / "annotations",
    "results": PROJECT_DIR / "results", "figures": PROJECT_DIR / "results" / "figures",
}
for _k, _p in P.items():
    if _k != "banks":
        _p.mkdir(parents=True, exist_ok=True)

CONFIG = {
    "SEED": 42,
    # ---- Laya ----
    "LAYA_BASE": os.environ.get("CS_LAYA_BASE", "typed-decisions"),  # alias ('typed-decisions', 'multilingual', 'english') or a local folder you downloaded
    "SCORE_BATCH_SIZE": 32, "ROTATIONS": 1,  # ROTATIONS > 1 averages answers over rotated option orders (k times the cost)
    # ---- clause units ----
    "UNIT_MAX_CHARS": 900, "UNIT_MIN_CHARS": 40,
    # ---- training data ----
    "NEG_UNITS_PER_DOC": 15, "NEG_QUESTIONS_PER_UNIT": 3, "TARGET_SMOOTHING": 0.0,
    "S1_MAX_POS": 400, "S1_NEG_RATIO": 1.5,
    # ---- training ----
    "CV_FOLDS": 5, "EPOCHS_STAGE1": 1, "EPOCHS_STAGE2": 4, "MICRO_BATCH": 8, "GRAD_ACCUM": 4, "SHUFFLE_OPTIONS": True,
    "MAX_LEN": 1024, "HEAD_MAX_LEN": 256,
    # ---- evaluation ----
    "BOOTSTRAP_SAMPLES": 1000, "ECE_BINS": 5, "REVIEW_TARGET_ERROR": 0.10,
    # ---- OCR (notebook P2_00) ----
    "OCR_ENABLED": True, "OCR_DPI": 200, "OCR_MIN_LONG_SIDE": 2300, "OCR_MIN_CHARS_PER_PAGE": 25,
    "OCR_WARN_CONF": 85, "OCR_RESTORE_RUPEE": "safe",
    # ---- which models to compare (notebook P2_06). Remove an arm you do not want; unavailable arms are skipped. ----
    "ARMS": [a.strip() for a in os.environ.get("CS_ARMS", "tfidf,minilm,laya_zero,laya_s2,laya_s1s2").split(",") if a.strip()],
    "MINILM_MODEL": "sentence-transformers/all-MiniLM-L6-v2",
}
if SMOKE:
    CONFIG.update({"NEG_UNITS_PER_DOC": 4, "NEG_QUESTIONS_PER_UNIT": 2, "S1_MAX_POS": 12, "CV_FOLDS": 2,
                   "EPOCHS_STAGE1": 1, "EPOCHS_STAGE2": 2, "MICRO_BATCH": 4, "GRAD_ACCUM": 2,
                   "MAX_LEN": 256, "HEAD_MAX_LEN": 128, "BOOTSTRAP_SAMPLES": 100, "SCORE_BATCH_SIZE": 8})


def set_seed(seed=None):
    seed = CONFIG["SEED"] if seed is None else seed
    random.seed(seed); np.random.seed(seed)
    try:
        import torch
        torch.manual_seed(seed)
    except ImportError:
        pass


def save_json(obj, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# =====================================================================================================
# Documents and clause units
# =====================================================================================================
def list_docs():
    return sorted(p.stem for p in P["clean"].glob("*.txt"))


def read_clean(doc_id):
    return (P["clean"] / f"{doc_id}.txt").read_text(encoding="utf-8")


_SENT = re.compile(r'(?<=[.;:!?])\s+(?=[A-Z(\["\u201c\'\d])')


def segment_units(text, max_chars=None, min_chars=None):
    """Split a cleaned contract into paragraph-level units. A short heading-like line is merged with the paragraph
    after it; a paragraph longer than max_chars is split at sentence boundaries. Offsets index into `text`
    (approximate for the pieces of a split paragraph)."""
    max_chars = max_chars or CONFIG["UNIT_MAX_CHARS"]
    min_chars = min_chars or CONFIG["UNIT_MIN_CHARS"]
    pieces, pos = [], 0
    for line in text.split("\n"):
        ls = pos
        pos += len(line) + 1
        s = line.strip()
        if s:
            off = ls + (len(line) - len(line.lstrip()))
            pieces.append({"text": s, "start": off, "end": off + len(s)})
    merged, carry = [], None
    for i, pc in enumerate(pieces):
        if carry is not None:
            pc = {"text": carry["text"] + " " + pc["text"], "start": carry["start"], "end": pc["end"]}
            carry = None
        if len(pc["text"]) < min_chars and not re.search(r"[.;!?]$", pc["text"]) and i + 1 < len(pieces):
            carry = pc
            continue
        merged.append(pc)
    if carry is not None:
        merged.append(carry)
    units = []
    for pc in merged:
        t = pc["text"]
        if len(t) <= max_chars:
            units.append(pc)
            continue
        chunks, cur = [], ""
        for s in _SENT.split(t):
            if cur and len(cur) + 1 + len(s) > max_chars:
                chunks.append(cur)
                cur = s
            else:
                cur = (cur + " " + s) if cur else s
        if cur:
            chunks.append(cur)
        final = []
        for c in chunks:
            while len(c) > max_chars:
                cut = c.rfind(" ", 0, max_chars)
                cut = cut if cut > max_chars // 2 else max_chars
                final.append(c[:cut].strip())
                c = c[cut:].strip()
            if c:
                final.append(c)
        if len(final) > 1 and len(final[-1]) < min_chars:
            final[-2] = final[-2] + " " + final[-1]
            final.pop()
        search = 0
        for c in final:
            idx = t.find(c[:30], search)
            idx = search if idx < 0 else idx
            units.append({"text": c, "start": pc["start"] + idx, "end": pc["start"] + idx + len(c)})
            search = idx + len(c)
    return [{"id": f"U{i + 1:03d}", **u} for i, u in enumerate(units)]


def save_units(doc_id, text=None, force=False):
    """Write units/<doc>.json once. Unit ids must stay stable after annotation starts, so an existing file is only
    replaced with force=True, and a changed contract text is reported."""
    text = read_clean(doc_id) if text is None else text
    path = P["units"] / f"{doc_id}.json"
    if path.exists() and not force:
        old = load_json(path)
        if old["text_sha256"] != sha256(text):
            warnings.warn(f"{doc_id}: the cleaned text changed since its units were created. Annotations made against the "
                          f"old units no longer line up. Re-run with force=True only if you will re-annotate.")
        return old
    payload = {"doc_id": doc_id, "text_sha256": sha256(text), "units": segment_units(text)}
    save_json(payload, path)
    return payload


def load_units(doc_id):
    return load_json(P["units"] / f"{doc_id}.json")["units"]


def units_by_doc(docs=None):
    return {d: load_units(d) for d in (docs or list_docs()) if (P["units"] / f"{d}.json").exists()}


def parse_units(s):
    return [u.strip().upper() for u in re.split(r"[;,\s]+", str(s or "")) if u.strip()]


# =====================================================================================================
# Party and alias resolution (rule-based baseline for RQ1)
# =====================================================================================================
EMPLOYER_WORDS = ["employer", "company", "organization", "organisation", "firm", "client", "principal", "corporation",
                  "management", "first party", "party a", "institute", "college", "university", "society", "trust"]
EMPLOYEE_WORDS = ["employee", "consultant", "contractor", "intern", "trainee", "apprentice", "worker", "freelancer",
                  "service provider", "associate", "second party", "party b", "executive", "professional", "partner"]
_SUFFIX = (r"(?i:Private\s+Limited|Pvt\.?\s*Ltd\.?|Limited|Ltd\.?|LLP|LLC|Inc\.?|Incorporated|Corporation|Corp\.?|"
           r"College(?:\s+of\s+\w+)?|University|Institute|Foundation|Trust|Society|Bank)")
_ORG = re.compile(r"((?:[A-Z][\w&.\-']*\s+){0,6}?[A-Z][\w&.\-']*\s*" + _SUFFIX + r")")
_TOKEN = r"(?:[A-Z][a-z]+|[A-Z]\.)"
_NAME = _TOKEN + r"(?:\s+" + _TOKEN + r"){0,3}"
_TITLED = re.compile(r"\b(?:Mr|Ms|Mrs|Miss|Dr|Shri|Smt|Sri|Prof)\.?\s+(" + _NAME + r")")
_DESCRIBED = re.compile(r"\b(" + _TOKEN + r"(?:\s+" + _TOKEN + r"){1,3})\s*,\s*(?:S/o|D/o|W/o|aged|residing|resident|a student|an individual|a resident|son of|daughter of|wife of|a citizen|a professional)")
_AFTER_AND = re.compile(r"\b(?:and|between|with|to)\s+(" + _TOKEN + r"(?:\s+" + _TOKEN + r"){1,3})\b")
_NOT_NAME = {"This", "That", "Agreement", "Employment", "Internship", "Consultancy", "Offer", "Appointment", "Contract", "The", "Company",
             "Employee", "Employer", "Services", "Service", "Between", "Effective", "Date", "Act", "Part", "Parties", "Party", "Letter"}
_STOP_LEAD = {"BY", "AND", "BETWEEN", "THE", "OF", "THIS", "M/S", "MS", "AGREEMENT", "WITH"}
_QUOTED = re.compile(r"[\u201c\"\u2018']([^\u201c\u201d\"\u2018\u2019']{1,40})[\u201d\"\u2019']")
_DEF_BARE = re.compile(r"(?:hereinafter|hereafter)\s+(?:referred\s+to\s+as\s+|referred\s+as\s+|called\s+|termed\s+)?(?:the\s+)?"
                       r"[\u201c\"\u2018']([^\u201c\u201d\"\u2018\u2019']{1,40})[\u201d\"\u2019']", re.I)
NON_PARTY_ALIASES = {"agreement", "effective date", "commencement date", "confidential information", "services", "affiliate", "affiliates",
                     "business", "work product", "intellectual property", "position", "salary", "ctc", "term", "premises", "act", "applicable law",
                     "parties", "party", "territory", "termination date", "date of joining", "joining date", "probation period", "notice period",
                     "deliverables", "fees", "project", "site", "policies", "handbook", "designation", "restricted period", "laws", "material"}


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"^the\s+", "", s.strip().lower())).strip()


def _role_of_alias(alias):
    a = _norm(alias)
    if any(a == w or a.endswith(" " + w) for w in EMPLOYER_WORDS):
        return "employer"
    if any(a == w or a.endswith(" " + w) for w in EMPLOYEE_WORDS):
        return "employee"
    return None


def _clean_org(name):
    toks = name.replace("M/s.", " ").replace("M/s", " ").split()
    while toks and toks[0].upper().strip(".,") in _STOP_LEAD:
        toks.pop(0)
    return " ".join(toks).strip(" ,.;")


def _find_org(seg):
    for m in _ORG.finditer(seg):
        c = _clean_org(m.group(1))
        if c and len(c.split()) >= 2:
            return c
    return None


def _find_person(seg):
    for rx in (_TITLED, _DESCRIBED, _AFTER_AND):
        for m in rx.finditer(seg):
            toks = m.group(1).split()
            if toks and not any(t in _NOT_NAME for t in toks):
                return " ".join(toks).strip(" ,.")
    return None


def extract_parties(text, head_chars=4000):
    """-> {"employer": {"name", "aliases", "source"} | None, "employee": ..., "unassigned": [...]}.
    Finds defined terms (with or without parentheses) such as hereinafter referred to as the "Company", takes the party
    name from the text just before each one, ignores defined terms that are not parties ("Effective Date"), and falls
    back to the most frequent role word when a contract defines no terms. A rule-based baseline: check its output."""
    head = text[:head_chars]
    found = []
    for m in re.finditer(r"\(([^()]{1,200})\)", head):
        inner = m.group(1)
        quoted = [q.strip() for q in _QUOTED.findall(inner)]
        if quoted and re.search(r"hereinafter|hereafter|referred|called|termed|means|^\s*[\u201c\"\u2018']|^\s*the\b", inner, re.I):
            found.append((m.start(), m.end(), quoted))
    for m in _DEF_BARE.finditer(head):
        if not any(s <= m.start() < e for s, e, _ in found):
            found.append((m.start(), m.end(), [m.group(1).strip()]))
    found.sort()
    defs = []
    for s0, e0, quoted in found:
        aliases = []
        for q in quoted:
            q = re.sub(r"^the\s+", "", q, flags=re.I).strip()
            if q and q.lower() not in [a.lower() for a in aliases] and q.lower() not in NON_PARTY_ALIASES:
                aliases.append(q)
        if aliases:
            defs.append((s0, e0, aliases))
    out = {"employer": None, "employee": None, "unassigned": []}
    prev_end = 0
    for idx, (s0, e0, aliases) in enumerate(defs):
        seg = head[prev_end:s0]
        prev_end = e0
        role = next((r for r in (_role_of_alias(a) for a in aliases) if r), None)
        org, person = _find_org(seg), _find_person(seg)
        source = "alias"
        if role is None and idx < 2:                # only the first two defined terms can name a party by position
            role = "employer" if org else ("employee" if person else None)
            source = "name"
        name = org if role == "employer" else (person or org)
        entry = {"name": name, "aliases": aliases, "source": source}
        if role is None:
            out["unassigned"].append(entry)
        elif out[role] is None:
            out[role] = entry
        else:
            for a in aliases:
                if a.lower() not in [x.lower() for x in out[role]["aliases"]]:
                    out[role]["aliases"].append(a)
    for role, words in (("employer", ["Employer", "Company", "Organisation", "Organization", "Client", "Principal"]),
                        ("employee", ["Employee", "Consultant", "Contractor", "Intern", "Trainee", "Freelancer"])):
        if out[role] is None:
            counts = {w: len(re.findall(rf"\b{w}\b", text)) for w in words}
            best = max(counts, key=counts.get)
            if counts[best] >= 2:
                out[role] = {"name": None, "aliases": [best], "source": "frequency"}
    return out


def alias_fills(party_info):
    """Text used to fill {employer} and {employee} in the attribution questions."""
    fills = {}
    for role in ("employer", "employee"):
        e = (party_info or {}).get(role)
        if e and (e.get("name") or e.get("aliases")):
            nm = e.get("name") or ""
            al = e["aliases"][0] if e.get("aliases") else ""
            fills[role] = (f"{nm[:40]} (the {al})" if nm and al else (nm[:40] or f"the {al}")).strip()
        else:
            fills[role] = f"the {role}"
    return fills


def evaluate_aliases(pred_by_doc, gold_df):
    """gold_df columns: doc_id, role, name, aliases ('a;b'). Returns (summary dict, per-doc DataFrame)."""
    rows = []
    for r in gold_df.itertuples():
        pred = (pred_by_doc.get(r.doc_id) or {}).get(r.role)
        g_aliases = {_norm(a) for a in str(r.aliases).split(";") if a.strip()}
        p_aliases = {_norm(a) for a in (pred["aliases"] if pred else [])}
        tp = len(g_aliases & p_aliases)
        gn, pn = _norm(str(r.name)), _norm((pred or {}).get("name") or "")
        rows.append({"doc_id": r.doc_id, "role": r.role, "found": pred is not None,
                     "name_ok": bool(gn) and bool(pn) and (gn in pn or pn in gn),
                     "tp": tp, "n_pred": len(p_aliases), "n_gold": len(g_aliases)})
    d = pd.DataFrame(rows)
    if d.empty:
        return {}, d
    tp, npred, ngold = d.tp.sum(), d.n_pred.sum(), d.n_gold.sum()
    prec, rec = tp / npred if npred else 0.0, tp / ngold if ngold else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"alias_precision": prec, "alias_recall": rec, "alias_f1": f1, "party_found_rate": float(d.found.mean()),
            "name_match_rate": float(d.name_ok.mean()), "n_roles": len(d)}, d


# =====================================================================================================
# Question banks
# =====================================================================================================
CUAD_CATEGORIES = [
    "Document Name", "Parties", "Agreement Date", "Effective Date", "Expiration Date", "Renewal Term",
    "Notice Period To Terminate Renewal", "Governing Law", "Most Favored Nation", "Competitive Restriction Exception",
    "Non-Compete", "Exclusivity", "No-Solicit Of Customers", "No-Solicit Of Employees", "Non-Disparagement",
    "Termination For Convenience", "Rofr/Rofo/Rofn", "Change Of Control", "Anti-Assignment", "Revenue/Profit Sharing",
    "Price Restrictions", "Minimum Commitment", "Volume Restriction", "Ip Ownership Assignment", "Joint Ip Ownership",
    "License Grant", "Non-Transferable License", "Affiliate License-Licensor", "Affiliate License-Licensee",
    "Unlimited/All-You-Can-Eat-License", "Irrevocable Or Perpetual License", "Source Code Escrow",
    "Post-Termination Services", "Audit Rights", "Uncapped Liability", "Cap On Liability", "Liquidated Damages",
    "Warranty Duration", "Insurance", "Covenant Not To Sue", "Third Party Beneficiary"]


def load_bank(name):
    return load_json(P["banks"] / f"{name}.json")


def all_qspecs(parties=("employee", "employer")):
    """{qid: qspec with 'party' added} across the party banks."""
    out = {}
    for name in parties:
        b = load_bank(name)
        for q in b["questions"]:
            out[q["id"]] = {**q, "party": b["party"]}
    return out


def option_keys(q):
    return [o["key"] for o in q["options"]]


def risky_keys(q):
    return [o["key"] for o in q["options"] if o.get("risky")]


def gold_is_risky(q, answer):
    if q["risk_mode"] == "absent":
        return answer == q["none_key"]
    return answer in risky_keys(q)


def _pattern_list(q):
    pats = list(q.get("keywords", []))
    for lst in q.get("rules", {}).values():
        for p in lst:
            pats += (p if isinstance(p, list) else [p])
    return pats


def validate_bank(bank):
    """Return a list of problems (empty list = valid)."""
    problems, seen = [], set()
    for q in bank.get("questions", []):
        qid = q.get("id", "?")
        if qid in seen:
            problems.append(f"{qid}: duplicate id")
        seen.add(qid)
        keys = [o["key"] for o in q.get("options", [])]
        if len(keys) != len(set(keys)):
            problems.append(f"{qid}: duplicate option keys")
        if not (2 <= len(keys) <= 6):
            problems.append(f"{qid}: needs 2 to 6 options")
        if q.get("none_key") not in keys:
            problems.append(f"{qid}: none_key missing from options")
        elif any(o["risky"] for o in q["options"] if o["key"] == q["none_key"]):
            problems.append(f"{qid}: the 'not addressed' option cannot be risky")
        if q.get("risk_mode") == "present_variant" and not risky_keys(q):
            problems.append(f"{qid}: present_variant needs at least one risky option")
        if q.get("risk_mode") == "absent" and q.get("protective_key") not in keys:
            problems.append(f"{qid}: absent-type question needs a protective_key that is an option")
        if q.get("risk_mode") not in ("present_variant", "absent", None):
            problems.append(f"{qid}: unknown risk_mode {q.get('risk_mode')!r}")
        if not str(q.get("instructions", "")).strip().endswith("?"):
            problems.append(f"{qid}: instructions should be a question ending in '?'")
        if q.get("risk_mode") and not (0 < float(q.get("weight", 0)) <= 1):
            problems.append(f"{qid}: weight must be in (0, 1]")
        lg = q.get("legal", {})
        if not str(lg.get("basis", "")).strip():
            problems.append(f"{qid}: legal.basis is empty (write 'none' reasons explicitly)")
        if q.get("risk_mode") and not (0 < float(lg.get("factor", 0)) <= 1):
            problems.append(f"{qid}: legal.factor must be in (0, 1]")
        for c in q.get("cuad_categories", []):
            if c not in CUAD_CATEGORIES:
                problems.append(f"{qid}: unknown CUAD category {c!r}")
        for pat in _pattern_list(q):
            try:
                re.compile(pat)
            except re.error as e:
                problems.append(f"{qid}: bad regex {pat!r}: {e}")
        for ex in q.get("examples", []):
            if ex.get("option") not in keys:
                problems.append(f"{qid}: example option {ex.get('option')!r} is not an option key")
    return problems


def laya_question(q, fills=None):
    """The bank question as Laya's typed `choice` question."""
    crit = {}
    for o in q["options"]:
        t = o["text"]
        for k, v in (fills or {}).items():
            t = t.replace("{" + k + "}", v)
        crit[o["key"]] = t
    return {"type": "choice", "instructions": q["instructions"], "criteria": crit}


def laya_questions(qspecs, qids=None, fills=None):
    return {qid: laya_question(q, fills) for qid, q in qspecs.items() if qids is None or qid in qids}


# =====================================================================================================
# Scoring units with Laya, and aggregating to one answer per (contract, question)
# =====================================================================================================
def load_agent(path_or_alias=None, device=None):
    import laya
    path_or_alias = path_or_alias or CONFIG["LAYA_BASE"]
    if str(path_or_alias) in ("english", "multilingual", "typed-decisions"):
        return laya.load("convaiinnovations/laya", subfolder=str(path_or_alias), device=device)
    return laya.load(str(path_or_alias), device=device)


def score_units(agent, unit_texts, questions, batch_size=None, rotations=None):
    """-> {qid: float array (n_units, n_options)} in the option order of each question."""
    batch_size = batch_size or CONFIG["SCORE_BATCH_SIZE"]
    rotations = rotations or CONFIG["ROTATIONS"]
    keys = {qid: list(q["criteria"].keys()) for qid, q in questions.items()}
    qs = {}
    for qid, q in questions.items():
        k = len(keys[qid])
        for r in range(rotations):
            qs[qid if rotations == 1 else f"{qid}__r{r}"] = q if rotations == 1 else dict(q, option_order=[(i + r) % k for i in range(k)])
    results = agent.predict_batch(list(unit_texts), qs, batch_size=batch_size)
    out = {qid: np.zeros((len(unit_texts), len(keys[qid])), dtype=np.float32) for qid in questions}
    for i, res in enumerate(results):
        for name, ans in res["answers"].items():
            qid = name.split("__r")[0]
            out[qid][i] += np.array([ans["probabilities"][k] for k in keys[qid]], dtype=np.float32) / rotations
    return out


def aggregate_question(Pm, q, mask=None):
    """Pm: (n_units, n_options) probabilities in the question's option order. mask: boolean array of units allowed.
    present_variant: P(risky) is the highest, over units, of the probability mass on the risky options.
    absent:          P(risky) is 1 minus the highest, over units, of the probability of the protective option."""
    keys = option_keys(q)
    none_i = keys.index(q["none_key"])
    use = np.where(mask)[0] if mask is not None else np.arange(Pm.shape[0])
    if len(use) == 0:
        return {"p_risky": 1.0 if q["risk_mode"] == "absent" else 0.0, "addresses": 0.0, "best_unit": None,
                "pred": q["none_key"], "option_probs": {}}
    Pu = Pm[use]
    addr = 1.0 - Pu[:, none_i]
    bi = int(np.argmax(addr))
    nonnone = [i for i in range(len(keys)) if i != none_i]
    if q["risk_mode"] == "absent":
        pi = keys.index(q["protective_key"])
        p_risky = float(1.0 - Pu[:, pi].max())
        pred = q["protective_key"] if p_risky <= 0.5 else q["none_key"]
        bi = int(np.argmax(Pu[:, pi]))
    else:
        ri = [keys.index(k) for k in risky_keys(q)]
        p_risky = float(Pu[:, ri].sum(axis=1).max())
        pred = q["none_key"] if addr[bi] < 0.5 else keys[nonnone[int(np.argmax(Pu[bi, nonnone]))]]
    return {"p_risky": p_risky, "addresses": float(addr[bi]), "best_unit": int(use[bi]), "pred": pred,
            "option_probs": {k: float(v) for k, v in zip(keys, Pm[use[bi]])}}


# =====================================================================================================
# Rule-based baseline (written from the question banks' own keyword and rule patterns)
# =====================================================================================================
def _match_any(patterns, text):
    for p in patterns:
        if isinstance(p, list):
            if all(re.search(x, text, re.I) for x in p):
                return True
        elif re.search(p, text, re.I):
            return True
    return False


def rule_unit_option(q, text):
    """The option a single unit gets under the rules, or None. Rules are tried in the order they are written."""
    for key, pats in q["rules"].items():
        if _match_any(pats, text):
            return key
    return None


def rule_predict(unit_texts, q):
    keys = option_keys(q)
    hits = [sum(1 for k in q.get("keywords", []) if re.search(k, t, re.I)) for t in unit_texts]
    cand = [i for i, h in enumerate(hits) if h > 0]
    if q["risk_mode"] == "absent":
        for i in cand or range(len(unit_texts)):
            if rule_unit_option(q, unit_texts[i]) == q["protective_key"]:
                return {"pred": q["protective_key"], "p_risky": 0.0, "best_unit": i}
        return {"pred": q["none_key"], "p_risky": 1.0, "best_unit": None}
    risky = set(risky_keys(q))
    default = next((k for k in keys if k not in risky and k != q["none_key"]), q["none_key"])
    found = []
    for i in sorted(cand, key=lambda i: -hits[i]):
        opt = rule_unit_option(q, unit_texts[i]) or default
        found.append((i, opt))
    for i, opt in found:                       # risk first: any unit with a risky option decides
        if opt in risky:
            return {"pred": opt, "p_risky": 1.0, "best_unit": i}
    if found:
        return {"pred": found[0][1], "p_risky": 0.0, "best_unit": found[0][0]}
    return {"pred": q["none_key"], "p_risky": 0.0, "best_unit": None}


# =====================================================================================================
# Gold decisions (annotation) and training data
# =====================================================================================================
GOLD_COLS = ["doc_id", "party", "qid", "answer", "evidence_units", "bound_agent", "deontic", "annotator", "notes"]
AGENTS = ["employer", "employee", "both", "neither"]
DEONTICS = ["obligation", "prohibition", "permission", "entitlement", "none"]


def gold_path(second=False):
    return P["annotations"] / ("gold_decisions_second.csv" if second else "gold_decisions.csv")


def make_gold_template(docs, qspecs):
    return pd.DataFrame([{"doc_id": d, "party": q["party"], "qid": qid, "answer": "", "evidence_units": "",
                          "bound_agent": "", "deontic": "", "annotator": "", "notes": ""}
                         for d in docs for qid, q in qspecs.items()], columns=GOLD_COLS)


def load_gold(second=False, reviewed_only=True):
    p = gold_path(second)
    if not p.exists():
        raise FileNotFoundError(f"{p} not found. Run notebook P2_04 first.")
    df = pd.read_csv(p, dtype=str).fillna("")
    for c in ("answer", "bound_agent", "deontic"):
        df[c] = df[c].str.strip()
    df["answer"] = df["answer"].str.upper()
    df["bound_agent"] = df["bound_agent"].str.lower()
    df["deontic"] = df["deontic"].str.lower()
    return df[df.answer != ""] if reviewed_only else df


def validate_gold(df, ubd, qspecs, require_attribution=False):
    """-> list of (doc, qid, problem). Rows with a blank answer are 'not reviewed' and are skipped."""
    problems = []
    for r in df.itertuples():
        a = str(r.answer).strip().upper()
        if a == "":
            continue
        q = qspecs.get(r.qid)
        if q is None:
            problems.append((r.doc_id, r.qid, "unknown question id"))
            continue
        keys = option_keys(q)
        if a not in keys:
            problems.append((r.doc_id, r.qid, f"answer {a!r} is not one of {keys}"))
            continue
        ev = parse_units(r.evidence_units)
        valid_ids = {u["id"] for u in ubd.get(r.doc_id, [])}
        if a == q["none_key"]:
            if ev:
                problems.append((r.doc_id, r.qid, "answer is 'not addressed' but evidence units are listed"))
            continue
        if not ev:
            problems.append((r.doc_id, r.qid, "clause present but no evidence_units"))
        for u in ev:
            if u not in valid_ids:
                problems.append((r.doc_id, r.qid, f"unit {u} does not exist in this contract"))
        ag, de = str(r.bound_agent).strip().lower(), str(r.deontic).strip().lower()
        if ag and ag not in AGENTS:
            problems.append((r.doc_id, r.qid, f"bound_agent {ag!r} not in {AGENTS}"))
        if de and de not in DEONTICS:
            problems.append((r.doc_id, r.qid, f"deontic {de!r} not in {DEONTICS}"))
        if require_attribution and (not ag or not de):
            problems.append((r.doc_id, r.qid, "bound_agent and deontic are required"))
    return problems


def make_folds(docs, k, seed=0):
    docs = sorted(docs)
    rng = random.Random(seed)
    rng.shuffle(docs)
    k = max(2, min(k, len(docs)))
    return [sorted(docs[i::k]) for i in range(k)]


def _kw_hits(q, text):
    return sum(1 for k in q.get("keywords", []) if re.search(k, text, re.I))


def _gold_probs(keys, answer, eps=0.0):
    k = len(keys)
    return {key: (1.0 - eps if key == answer else (eps / (k - 1) if k > 1 else 0.0)) for key in keys}


def build_stage2_rows(gold, ubd, qspecs, att_specs, aliases, docs, seed=0):
    """Training rows in Laya's {state, questions, gold} format, one row per unit. Positives come from the annotated
    evidence units. Negatives (label 'not addressed') are other units of the same contracts, hard ones first."""
    rng = random.Random(seed)
    eps = CONFIG["TARGET_SMOOTHING"]
    rows, stats = [], collections.Counter()
    for doc in docs:
        gd = gold[gold.doc_id == doc]
        if gd.empty or doc not in ubd:
            continue
        units = ubd[doc]
        by_id = {u["id"]: u for u in units}
        reviewed = {r.qid: r for r in gd.itertuples() if r.qid in qspecs}
        pos, att = collections.defaultdict(dict), collections.defaultdict(set)
        for qid, r in reviewed.items():
            q = qspecs[qid]
            if r.answer != q["none_key"]:
                for uid in parse_units(r.evidence_units):
                    if uid in by_id:
                        pos[uid][qid] = r.answer
                        if r.bound_agent and r.deontic:
                            att[uid].add((r.bound_agent, r.deontic))
        kw_total = {u["id"]: sum(_kw_hits(qspecs[q], u["text"]) for q in reviewed) for u in units}
        pool = sorted((u["id"] for u in units if u["id"] not in pos), key=lambda x: -kw_total[x])
        n_neg = CONFIG["NEG_UNITS_PER_DOC"]
        n_hard = n_neg // 2
        neg_units = pool[:n_hard] + rng.sample(pool[n_hard:], min(len(pool[n_hard:]), n_neg - n_hard))
        fills = alias_fills(aliases.get(doc))
        for uid in list(pos) + neg_units:
            text = by_id[uid]["text"]
            qs, gp = {}, {}
            for qid, ans in pos.get(uid, {}).items():
                keys = option_keys(qspecs[qid])
                qs[qid] = laya_question(qspecs[qid])
                gp[qid] = {"probabilities": _gold_probs(keys, ans, eps)}
                stats["positive_items"] += 1
            others = [q for q in reviewed if q not in pos.get(uid, {})]
            hard = [q for q in others if _kw_hits(qspecs[q], text) > 0]
            rest = [q for q in others if q not in hard]
            kq = CONFIG["NEG_QUESTIONS_PER_UNIT"]
            picks = hard[:kq] + rng.sample(rest, min(len(rest), max(0, kq - len(hard[:kq]))))
            for qid in picks:
                keys = option_keys(qspecs[qid])
                qs[qid] = laya_question(qspecs[qid])
                gp[qid] = {"probabilities": _gold_probs(keys, qspecs[qid]["none_key"], eps)}
                stats["negative_items"] += 1
            if uid in pos and len(att[uid]) == 1:
                ag, de = next(iter(att[uid]))
                for qid, val in (("AG1", ag), ("AG2", de)):
                    sp = att_specs[qid]
                    if val in sp["gold_map"]:
                        qs[qid] = laya_question(sp, fills)
                        gp[qid] = {"probabilities": _gold_probs(option_keys(sp), sp["gold_map"][val], eps)}
                        stats["attribution_items"] += 1
            if qs:
                rows.append({"state": text, "questions": qs, "gold": gp, "meta": {"doc": doc, "unit": uid}})
    stats["rows"] = len(rows)
    return rows, dict(stats)


def write_jsonl(rows, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)


# ---------- stage 1: decisions derived from CUAD's clause labels ----------
CUAD_URL = "https://github.com/TheAtticusProject/cuad/raw/main/data.zip"


def ensure_cuad_train():
    p = P["cuad"] / "train_separate_questions.json"
    if not p.exists():
        P["cuad"].mkdir(parents=True, exist_ok=True)
        zp = P["cuad"] / "data.zip"
        if not zp.exists():
            urllib.request.urlretrieve(CUAD_URL, zp)
        with zipfile.ZipFile(zp) as z:
            z.extractall(P["cuad"])
    return load_json(p)


def build_stage1_rows(cuad_raw, s1, max_pos=None, neg_ratio=None, seed=0):
    """Two-option decisions 'does this text contain <category>?'. Positives are CUAD's answer spans; negatives are
    paragraphs of the same contracts that do not overlap a gold span for that category (half of them are paragraphs
    that ARE gold for another category, which makes the negatives informative)."""
    max_pos = max_pos or CONFIG["S1_MAX_POS"]
    neg_ratio = neg_ratio if neg_ratio is not None else CONFIG["S1_NEG_RATIO"]
    rng = random.Random(seed)
    cats = s1["categories"]
    contracts = []
    for art in cuad_raw["data"]:
        para = art["paragraphs"][0]
        ctx = para["context"]
        paras = []
        for m in re.finditer(r"\S[\s\S]*?(?=\n\s*\n|\Z)", ctx):
            t = re.sub(r"\s+", " ", m.group(0)).strip()
            if len(t) >= 120:
                paras.append((m.start(), m.end(), t[:1200]))
        gold = collections.defaultdict(list)
        for qa in para["qas"]:
            c = re.sub(r"_\d+$", "", qa["id"].split("__")[-1])
            if c in cats:
                for a in qa["answers"]:
                    gold[c].append((a["answer_start"], a["answer_start"] + len(a["text"]), re.sub(r"\s+", " ", a["text"]).strip()))
        contracts.append({"paras": paras, "gold": gold})

    def overlaps(a0, a1, spans):
        return any(a0 < s1_ and s0 < a1 for s0, s1_, _ in spans)

    rows, stats = [], collections.Counter()
    for c, instr in cats.items():
        qid = "S1_" + re.sub(r"[^A-Za-z0-9]", "", c)
        question = {"type": "choice", "instructions": instr, "criteria": {"A": s1["yes_text"], "B": s1["no_text"]}}
        pos = [(i, t) for i, ct in enumerate(contracts) for (_, _, t) in ct["gold"].get(c, []) if len(t) >= 30]
        rng.shuffle(pos)
        pos = pos[:max_pos]
        for i, t in pos:
            rows.append({"state": t[:1200], "questions": {qid: question}, "gold": {qid: {"probabilities": {"A": 1.0, "B": 0.0}}},
                         "meta": {"stage": 1, "category": c}})
        n_neg = int(round(len(pos) * neg_ratio))
        hard_pool, easy_pool = [], []
        for ct in contracts:
            own = ct["gold"].get(c, [])
            other = [s for cc, lst in ct["gold"].items() if cc != c for s in lst]
            for a0, a1, t in ct["paras"]:
                if overlaps(a0, a1, own):
                    continue
                (hard_pool if overlaps(a0, a1, other) else easy_pool).append(t)
        rng.shuffle(hard_pool)
        rng.shuffle(easy_pool)
        negs = hard_pool[: n_neg // 2] + easy_pool[: n_neg - min(len(hard_pool), n_neg // 2)]
        for t in negs:
            rows.append({"state": t, "questions": {qid: question}, "gold": {qid: {"probabilities": {"A": 0.0, "B": 1.0}}},
                         "meta": {"stage": 1, "category": c}})
        stats[c] = (len(pos), len(negs))
    rng.shuffle(rows)
    return rows, dict(stats)


# =====================================================================================================
# Training wrapper around laya.train.finetune
# =====================================================================================================
def finetune_stage(train_jsonl, base_dir, out_dir, epochs, eval_jsonl=None, device="auto", calib_frac=0.1):
    """Fine-tune with Laya's own trainer. Returns (summary, list of warning messages). Read the warnings: Laya reports
    when predictions collapsed to the class prior or when too few items were available to fit temperatures."""
    import laya.train as lt
    cfg = lt.TrainConfig(epochs=epochs, micro_batch=CONFIG["MICRO_BATCH"], grad_accum=CONFIG["GRAD_ACCUM"],
                         max_len=CONFIG["MAX_LEN"], head_max_len=CONFIG["HEAD_MAX_LEN"],
                         shuffle_options=("choice",) if CONFIG["SHUFFLE_OPTIONS"] else (),
                         calib_frac=calib_frac, eval_data=str(eval_jsonl) if eval_jsonl else None,
                         seed=CONFIG["SEED"], log_every=50, min_abstain_n=5 if SMOKE else 10)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        summary = lt.finetune(str(train_jsonl), str(base_dir), str(out_dir), cfg, device=device)
    msgs = sorted({str(w.message) for w in caught if "laya" in str(w.message).lower() or "calibration" in str(w.message).lower()})
    return summary, msgs


def resolve_base():
    import laya.train as lt
    return lt.resolve_checkpoint_dir(CONFIG["LAYA_BASE"])


# =====================================================================================================
# Evaluation: tables, metrics, cross-fitted calibration, bootstrap, review gate
# =====================================================================================================
def brier(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2)) if len(p) else float("nan")


def ece(p, y, bins=None):
    bins = bins or CONFIG["ECE_BINS"]
    p, y = np.asarray(p, float), np.asarray(y, float)
    if len(p) == 0:
        return float("nan")
    idx = np.minimum((p * bins).astype(int), bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(total)


def reliability_table(p, y, bins=None):
    bins = bins or CONFIG["ECE_BINS"]
    p, y = np.asarray(p, float), np.asarray(y, float)
    idx = np.minimum((p * bins).astype(int), bins - 1)
    rows = []
    for b in range(bins):
        m = idx == b
        rows.append({"bin": f"{b / bins:.1f}-{(b + 1) / bins:.1f}", "n": int(m.sum()),
                     "mean_confidence": float(p[m].mean()) if m.any() else float("nan"),
                     "observed_rate": float(y[m].mean()) if m.any() else float("nan")})
    return pd.DataFrame(rows)


def auroc(p, y):
    p, y = np.asarray(p, float), np.asarray(y, int)
    pos, neg = p[y == 1], p[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    ranks = pd.Series(np.concatenate([pos, neg])).rank().to_numpy()
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def f1_binary(pred, y):
    pred, y = np.asarray(pred, int), np.asarray(y, int)
    tp, fp, fn = int(((pred == 1) & (y == 1)).sum()), int(((pred == 1) & (y == 0)).sum()), int(((pred == 0) & (y == 1)).sum())
    return 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else float("nan")


def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_temperature(p, y):
    """One-parameter calibration: p' = sigmoid(logit(p) / tau). Returns tau (1.0 when there is too little data)."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    if len(p) < 10 or len(set(y.tolist())) < 2:
        return 1.0
    z = _logit(p)
    best_tau, best = 1.0, float("inf")
    for tau in np.exp(np.linspace(np.log(0.2), np.log(10.0), 200)):
        q = 1 / (1 + np.exp(-z / tau))
        nll = -np.mean(y * np.log(np.clip(q, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - q, 1e-9, 1)))
        if nll < best:
            best, best_tau = nll, float(tau)
    return best_tau


def apply_temperature(p, tau):
    return 1 / (1 + np.exp(-_logit(p) / tau))


def crossfit_calibrate(df, p_col="p_raw", y_col="y", group_col="doc_id", k=5, seed=0):
    """Calibrated probabilities where each contract's value comes from a temperature fitted on OTHER contracts only,
    so the calibration is not tuned on the rows it is scored on."""
    docs = sorted(df[group_col].unique())
    folds = make_folds(docs, min(k, len(docs)), seed)
    out = pd.Series(index=df.index, dtype=float)
    taus = []
    for f in folds:
        test = df[group_col].isin(f)
        tau = fit_temperature(df.loc[~test, p_col].to_numpy(), df.loc[~test, y_col].to_numpy())
        taus.append(tau)
        out[test] = apply_temperature(df.loc[test, p_col].to_numpy(), tau)
    return out.to_numpy(), taus


def summarize(df, p_col="p_raw", y_col="y"):
    p, y = df[p_col].to_numpy(), df[y_col].to_numpy()
    return {"n": int(len(df)), "risky_rate": float(np.mean(y)) if len(y) else float("nan"), "auroc": auroc(p, y),
            "brier": brier(p, y), "ece": ece(p, y), "accuracy@0.5": float(np.mean((p >= 0.5) == (y == 1))) if len(y) else float("nan"),
            "f1_risky": f1_binary(p >= 0.5, y)}


def bootstrap_docs(df, stat_fn, n=None, seed=0, group_col="doc_id"):
    """95% interval of stat_fn(df_resample), resampling contracts (not rows)."""
    n = n or CONFIG["BOOTSTRAP_SAMPLES"]
    groups = {d: g for d, g in df.groupby(group_col)}
    docs = sorted(groups)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        sample = rng.choice(docs, size=len(docs), replace=True)
        v = stat_fn(pd.concat([groups[d] for d in sample], ignore_index=True))
        if v == v:
            vals.append(v)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (float("nan"), float("nan"))


def selective_curve(p, y, steps=10):
    """Accuracy of the 0.5-threshold decision among the most confident share of predictions."""
    p, y = np.asarray(p, float), np.asarray(y, int)
    conf = np.maximum(p, 1 - p)
    order = np.argsort(-conf)
    correct = ((p >= 0.5).astype(int) == y)[order]
    rows = []
    for frac in np.linspace(1.0 / steps, 1.0, steps):
        m = max(1, int(round(frac * len(p))))
        rows.append({"coverage": m / len(p), "accuracy": float(correct[:m].mean()), "min_confidence": float(conf[order][m - 1])})
    return pd.DataFrame(rows)


def review_threshold(p, y, target_error=None):
    """Lowest confidence cut such that the error among accepted decisions is <= target_error. Returns (cut, coverage)."""
    target_error = CONFIG["REVIEW_TARGET_ERROR"] if target_error is None else target_error
    p, y = np.asarray(p, float), np.asarray(y, int)
    conf = np.maximum(p, 1 - p)
    wrong = ((p >= 0.5).astype(int) != y)
    best = (None, 0.0)
    for cut in sorted(set(np.round(conf, 4))):
        m = conf >= cut
        if m.sum() and wrong[m].mean() <= target_error and m.mean() > best[1]:
            best = (float(cut), float(m.mean()))
    return best


# =====================================================================================================
# Model backends ("arms"). Every backend only needs a predict_batch(states, questions) method that returns,
# for each state, {"answers": {qid: {"probabilities": {option_key: p}}}}. Laya does; so do the two tiny classes below.
# =====================================================================================================
ARM_INFO = {
    "tfidf": {"kind": "light", "label": "TF-IDF + logistic regression (CPU only, a few MB)"},
    "minilm": {"kind": "light", "label": "MiniLM embeddings + logistic regression (CPU, ~90 MB download)"},
    "laya_zero": {"kind": "laya", "label": "Laya zero-shot (no training)"},
    "laya_s2": {"kind": "laya", "label": "Laya fine-tuned on the Indian annotations"},
    "laya_s1s2": {"kind": "laya", "label": "Laya fine-tuned on CUAD-derived decisions, then on the Indian annotations"},
}


def arm_available(arm):
    """-> (bool, reason). Cheap checks only; a missing download surfaces when the arm runs."""
    kind = ARM_INFO[arm]["kind"]
    try:
        if kind == "laya":
            import laya  # noqa: F401
            import laya.train  # noqa: F401
        else:
            import sklearn  # noqa: F401
            if arm == "minilm":
                import transformers, torch  # noqa: F401
    except ImportError as e:
        return False, f"missing library: {e.name} (see requirements_phase2.txt)"
    return True, ""


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


_EMB = {}
_MODELS = {}


def embed_minilm(texts, model_name=None, batch=32):
    """Mean-pooled, L2-normalised sentence embeddings, cached on disk by text hash."""
    import joblib, torch
    from transformers import AutoModel, AutoTokenizer
    model_name = model_name or CONFIG["MINILM_MODEL"]
    cache_path = P["cache"] / "minilm_embeddings.joblib"
    if not _EMB and cache_path.exists():
        _EMB.update(joblib.load(cache_path))
    keys = [sha256(model_name + "|" + t) for t in texts]
    todo = [i for i, k in enumerate(keys) if k not in _EMB]
    if todo:
        if model_name not in _MODELS:
            _MODELS[model_name] = (AutoTokenizer.from_pretrained(model_name), AutoModel.from_pretrained(model_name).eval())
        tok, mdl = _MODELS[model_name]
        for b in range(0, len(todo), batch):
            idx = todo[b:b + batch]
            enc = tok([texts[i] for i in idx], padding=True, truncation=True, max_length=256, return_tensors="pt")
            with torch.no_grad():
                out = mdl(**enc).last_hidden_state
            m = enc["attention_mask"].unsqueeze(-1).float()
            v = (out * m).sum(1) / m.sum(1).clamp(min=1)
            v = torch.nn.functional.normalize(v, dim=-1).numpy()
            for i, vec in zip(idx, v):
                _EMB[keys[i]] = vec.astype(np.float32)
        joblib.dump(dict(_EMB), cache_path)
    return np.stack([_EMB[k] for k in keys])


class LightDecider:
    """A tiny CPU-only stand-in for a Laya agent: one logistic regression per question, on TF-IDF or MiniLM features.
    Trained on the same {state, questions, gold} rows that Laya fine-tuning uses, so it drops into every notebook."""

    def __init__(self, featurizer="tfidf", C=4.0, class_weight="balanced"):
        self.featurizer, self.C, self.class_weight = featurizer, C, class_weight
        self.vec, self.models, self.priors, self.keys = None, {}, {}, {}

    def _features(self, texts):
        if self.featurizer == "tfidf":
            return self.vec.transform(texts)
        return embed_minilm(list(texts))

    def fit(self, rows):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        texts = sorted({r["state"] for r in rows})
        if self.featurizer == "tfidf":
            self.vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, lowercase=True).fit(texts)
        index = {t: i for i, t in enumerate(texts)}
        F = self._features(texts)
        per_q = collections.defaultdict(lambda: ([], []))
        for r in rows:
            for qid, g in r["gold"].items():
                probs = g["probabilities"]
                per_q[qid][0].append(index[r["state"]])
                per_q[qid][1].append(max(probs, key=probs.get))
                self.keys[qid] = list(r["questions"][qid]["criteria"].keys())
        for qid, (idx, ys) in per_q.items():
            self.priors[qid] = {k: (ys.count(k) + 1) / (len(ys) + len(self.keys[qid])) for k in self.keys[qid]}
            if len(set(ys)) < 2:
                self.models[qid] = None
                continue
            self.models[qid] = LogisticRegression(C=self.C, max_iter=3000, class_weight=self.class_weight).fit(F[idx], ys)
        return self

    def predict_batch(self, states, questions, batch_size=None, **kw):
        states = list(states)
        F = self._features(states)
        out = [{"answers": {}} for _ in states]
        for name, q in questions.items():
            qid = name.split("__r")[0]
            keys = list(q["criteria"].keys())
            clf = self.models.get(qid)
            if clf is None:
                pri = self.priors.get(qid, {})
                Pm = np.tile([pri.get(k, 1.0 / len(keys)) for k in keys], (len(states), 1))
            else:
                proba, Pm = clf.predict_proba(F), np.full((len(states), len(keys)), 1e-3)
                for j, c in enumerate(clf.classes_):
                    if c in keys:
                        Pm[:, keys.index(c)] = proba[:, j]
                Pm = Pm / Pm.sum(1, keepdims=True)
            for i in range(len(states)):
                out[i]["answers"][name] = {"probabilities": {k: float(Pm[i, j]) for j, k in enumerate(keys)},
                                           "choice": keys[int(Pm[i].argmax())]}
        return out

    def save(self, path):
        import joblib
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path):
        import joblib
        return joblib.load(path)


def new_light(arm):
    return LightDecider("tfidf" if arm == "tfidf" else "minilm")


# =====================================================================================================
# Scoring whole contracts, stored per arm
# =====================================================================================================
def score_contract(agent, doc_id, ubd, qspecs, att_specs, aliases):
    """Probabilities for every unit and every question (both party banks plus the two attribution questions)."""
    units = ubd[doc_id]
    texts = [u["text"] for u in units]
    S = score_units(agent, texts, laya_questions(qspecs))
    fills = alias_fills(aliases.get(doc_id))
    S.update(score_units(agent, texts, {qid: laya_question(sp, fills) for qid, sp in att_specs.items()}))
    return S


def save_scores(arm, doc_id, S, units):
    d = P["scores"] / arm
    d.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(d / f"{doc_id}.npz", unit_ids=np.array([u["id"] for u in units]), **S)


def load_scores(arm, doc_id):
    p = P["scores"] / arm / f"{doc_id}.npz"
    if not p.exists():
        return None
    z = np.load(p, allow_pickle=False)
    return {k: z[k] for k in z.files if k != "unit_ids"}


def arm_has_scores(arm, docs):
    return all((P["scores"] / arm / f"{d}.npz").exists() for d in docs)


# =====================================================================================================
# Candidate strategies, evaluation tables, and the hand-off to Phase 3
# =====================================================================================================
def candidate_unit_set(cand_doc, q, topk=3):
    """Unit indices selected by the extractor for the CUAD categories of question q (empty set if none)."""
    out = set()
    for cat in q.get("cuad_categories", []):
        for c in (cand_doc or {}).get("categories", {}).get(cat, [])[:topk]:
            out.update(c.get("unit_idx", []))
    return out


def strategy_mask(strategy, q, units, cand_doc=None):
    if strategy == "all":
        return None
    n = len(units)
    kw = np.array([_kw_hits(q, u["text"]) > 0 for u in units], dtype=bool)
    ex = np.zeros(n, dtype=bool)
    for i in candidate_unit_set(cand_doc, q):
        if i < n:
            ex[i] = True
    return {"keywords": kw, "extractor": ex, "keywords+extractor": kw | ex}[strategy]


def eval_table(arm, docs, gold, ubd, qspecs, strategy="all", cand=None):
    """One row per (contract, question) with the aggregated raw P(risky), the prediction and the gold answer."""
    rows = []
    g = gold.set_index(["doc_id", "qid"])
    for d in docs:
        S = load_scores(arm, d)
        if S is None:
            continue
        for qid, q in qspecs.items():
            if (d, qid) not in g.index:
                continue
            r = g.loc[(d, qid)]
            mask = strategy_mask(strategy, q, ubd[d], (cand or {}).get(d))
            a = aggregate_question(S[qid], q, mask)
            ev = set(parse_units(r.evidence_units))
            bu = ubd[d][a["best_unit"]]["id"] if a["best_unit"] is not None else None
            rows.append({"doc_id": d, "qid": qid, "party": q["party"], "arm": arm, "strategy": strategy, "p_raw": a["p_risky"],
                         "pred": a["pred"], "gold": r.answer, "y": int(gold_is_risky(q, r.answer)), "addresses": a["addresses"],
                         "best_unit": bu, "evidence_hit": (bu in ev) if ev else np.nan})
    return pd.DataFrame(rows)


def party_score(items):
    """Preview of the report's Eq. (1): sum(w * P * L) / sum(w) * 100 over one party's questions."""
    w = np.array([i["weight"] for i in items], float)
    v = np.array([i["weight"] * i["p_risky_calibrated"] * i["legal_factor"] for i in items], float)
    return float(100 * v.sum() / w.sum()) if w.sum() else float("nan")


def decision_layer_doc(doc_id, S, units, qspecs, att_specs, aliases, tau=1.0, review_cut=None, strategy="all", cand_doc=None):
    """The Phase 2 hand-off for one contract: per party, per question, a calibrated probability with its evidence."""
    out = {"doc_id": doc_id, "parties": aliases.get(doc_id), "strategy": strategy, "reports": {"employee": [], "employer": []}}
    for qid, q in qspecs.items():
        mask = strategy_mask(strategy, q, units, cand_doc)
        a = aggregate_question(S[qid], q, mask)
        p = float(apply_temperature(np.array([a["p_risky"]]), tau)[0])
        conf = max(p, 1 - p)
        ev, agent, deontic = None, None, None
        if a["best_unit"] is not None and a["pred"] != q["none_key"]:      # a clause was found; otherwise there is no evidence to show
            u = units[a["best_unit"]]
            ev = {"unit_id": u["id"], "text": u["text"], "start": u["start"], "end": u["end"]}
            for aq, label_map in (("AG1", att_specs["AG1"]["gold_map"]), ("AG2", att_specs["AG2"]["gold_map"])):
                if aq in S:
                    keys = option_keys(att_specs[aq])
                    inv = {v: k for k, v in label_map.items()}
                    val = inv.get(keys[int(np.argmax(S[aq][a["best_unit"]]))])
                    if aq == "AG1":
                        agent = val
                    else:
                        deontic = val
        out["reports"][q["party"]].append({
            "qid": qid, "title": q["title"], "p_risky_raw": a["p_risky"], "p_risky_calibrated": p, "confidence": conf,
            "needs_review": bool(review_cut is not None and conf < review_cut), "predicted_option": a["pred"],
            "option_text": next((o["text"] for o in q["options"] if o["key"] == a["pred"]), ""), "addresses": a["addresses"],
            "evidence": ev, "bound_agent": agent, "deontic": deontic, "weight": q["weight"], "legal_factor": q["legal"]["factor"],
            "legal_basis": q["legal"]["basis"], "legal_basis_verified": not q["legal"].get("verify", True),
            "intimation_template": q.get("intimation", "")})
    for party, items in out["reports"].items():
        items.sort(key=lambda i: -i["weight"] * i["p_risky_calibrated"] * i["legal_factor"])
        out.setdefault("party_score_preview", {})[party] = party_score(items)
    return out


# =====================================================================================================
# Small shared helpers used by several notebooks
# =====================================================================================================
def _bank_hashes():
    return {n: sha256((P["banks"] / f"{n}.json").read_text(encoding="utf-8")) for n in ("employee", "employer", "attribution")}


def freeze_banks():
    """Record the current question banks. Later notebooks warn if a bank changed after this point."""
    import datetime
    payload = {"frozen_at": datetime.datetime.now().isoformat(timespec="seconds"), "sha256": _bank_hashes()}
    save_json(payload, P["artifacts"] / "banks_frozen.json")
    return payload


def check_banks_frozen(verbose=True):
    """-> True when banks are frozen and unchanged. Annotations and models only mean something for the banks they were made with."""
    p = P["artifacts"] / "banks_frozen.json"
    if not p.exists():
        if verbose:
            print("NOTE: the question banks are not frozen yet (run the freeze cell in P2_03 before annotating).")
        return False
    changed = [n for n, h in _bank_hashes().items() if load_json(p)["sha256"].get(n) != h]
    if changed and verbose:
        print(f"!! WARNING: these question banks changed after they were frozen: {changed}. "
              f"Annotations made earlier may not match; re-freeze only if you will re-annotate.")
    return not changed


def load_aliases():
    p = P["aliases"] / "aliases.json"
    return load_json(p) if p.exists() else {}


def load_candidates(docs):
    out = {}
    for d in docs:
        p = P["candidates"] / f"{d}.json"
        if p.exists():
            out[d] = load_json(p)
    return out


def att_specs():
    return {q["id"]: q for q in load_bank("attribution")["questions"]}


def cohen_kappa(a, b):
    from sklearn.metrics import cohen_kappa_score
    a, b = list(a), list(b)
    if len(a) < 2 or len(set(a) | set(b)) < 2:
        return float("nan")
    return float(cohen_kappa_score(a, b))


def is_sample_data(gold=None):
    """True when the annotations are the simulated ones shipped with the sample dataset."""
    try:
        g = gold if gold is not None else load_gold(reviewed_only=False)
        return bool(g.annotator.astype(str).str.startswith("SIMULATED").any())
    except FileNotFoundError:
        return False


SAMPLE_BANNER = ("SAMPLE DATA: the contracts and annotations in this run are synthetic, generated from templates. "
                 "Nothing printed below is a research finding. It only shows that the pipeline runs and what the outputs look like.")


def bootstrap_docs_multi(df, stat_fns, n=None, seed=0, group_col="doc_id"):
    """95% intervals for several statistics at once, resampling contracts. stat_fns: {name: fn(df) -> float}."""
    n = n or CONFIG["BOOTSTRAP_SAMPLES"]
    groups = {d: g for d, g in df.groupby(group_col)}
    docs = sorted(groups)
    rng = np.random.default_rng(seed)
    vals = {k: [] for k in stat_fns}
    for _ in range(n):
        sample = pd.concat([groups[d] for d in rng.choice(docs, size=len(docs), replace=True)], ignore_index=True)
        for k, fn in stat_fns.items():
            v = fn(sample)
            if v == v:
                vals[k].append(v)
    return {k: ((float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) if v else (float("nan"), float("nan"))) for k, v in vals.items()}

