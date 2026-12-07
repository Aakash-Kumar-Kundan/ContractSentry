"""Phase 3 reader: the Phase 2 P2_00 reading, OCR and cleaning code, ported unchanged into a module.
Source: contractsentry_phase2/P2_00_prepare_text.ipynb, cells 4, 6 (read_pages), 8 and 9."""
import os, re, time, unicodedata
from collections import Counter
from importlib.metadata import version as _pkg_version, PackageNotFoundError
import numpy as np
import pymupdf
from PIL import Image, ImageSequence
# Optional readers: if python-docx or BeautifulSoup is missing we set the name to None and fail only if needed.
try:
    import docx
except ImportError:
    docx = None
try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

# Settings: OCR on/off, render DPI for PDF pages, minimum image size, and when a page counts as "no text".
CONFIG = {"OCR_ENABLED": True, "OCR_DPI": 200, "OCR_MIN_LONG_SIDE": 2300, "OCR_MIN_CHARS_PER_PAGE": 25,
          "OCR_WARN_CONF": 85, "OCR_MIN_DRAWINGS": 50,  # Phase 3 change: also OCR pages whose text is drawn as vector outlines
          "OCR_RESTORE_RUPEE": "safe"}


# --- Repairing the rupee sign (see the Module 1 notes for the evidence behind these rules) ---
# A currency marker directly before a number (so we know the rupee sign is not missing).
CURRENCY_BEFORE = re.compile(r"(?:₹|Rs\.?|INR|Re\.?|\$|USD|€|£)\s*$", re.IGNORECASE)

# A non-money unit right after a number ("15,000 shares", "50%"): such numbers are not amounts.
UNIT_AFTER = re.compile(r"\s*(?:shares?|units?|employees?|hours?|days?|months?|years?|sq|square|kg|km|copies|pages|words|%)\b",
                        re.IGNORECASE)

# OCR often reads the rupee sign as a yen sign when a digit follows.
YEN_MISREAD = re.compile(r"[¥￥](?=\s?\d)")

SLASH_DASH_NUM = re.compile(r"(?<![\d,.])\d[\d,]*(?:\.\d+)?(?=/-)")                      # 5,00,000/-

LAKH_NUM = re.compile(r"(?<![\d,.])\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?(?!\d)(?!,\d)")      # 12,00,000  1,20,00,000

WESTERN_NUM = re.compile(r"(?<![\d,.])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)(?!,\d)")          # 15,000  (ambiguous)

# Words that suggest a nearby number is an amount of money (used for the ambiguous Western-style numbers).
MONEY_CUES = re.compile(r"\b(?:stipend|salary|ctc|fees?|penalty|penalties|bonus|compensation|remuneration|amount|"
                        r"sum|payable|pay|paid|rent|deposit|costs?|damages|rupees)\b", re.IGNORECASE)

def repair_ocr_text(text, mode=None):
    # Returns (repaired_text, number_of_rupee_signs_added_or_fixed, number_of_unresolved_candidates).
    # Modes: "off" (do nothing), "safe" (only confident repairs), "context" (also guess from nearby money words).
    mode = (mode or CONFIG["OCR_RESTORE_RUPEE"]).lower()
    if mode == "off":
        return text, 0, 0
    # Step 1: turn yen signs into rupee signs.
    text, n_yen = YEN_MISREAD.subn("₹", text)
    # True if a currency marker already sits in the 6 characters before this position.
    has_marker = lambda pos: bool(CURRENCY_BEFORE.search(text[max(0, pos - 6):pos]))
    inserts, unresolved = set(), 0
    # Step 2: "5,00,000/-" always means money, so add a missing rupee sign.
    for m in SLASH_DASH_NUM.finditer(text):
        if not has_marker(m.start()):
            inserts.add(m.start())
    # Step 3: Indian lakh-style grouping (12,00,000) is distinctive enough to treat as money.
    for m in LAKH_NUM.finditer(text):
        if not has_marker(m.start()) and not UNIT_AFTER.match(text, m.end()):
            inserts.add(m.start())
    # Step 4: "15,000" is ambiguous; only insert in "context" mode, otherwise just count it as unresolved.
    for m in WESTERN_NUM.finditer(text):
        if m.start() in inserts or has_marker(m.start()) or UNIT_AFTER.match(text, m.end()):
            continue                     # already restored by an earlier rule, already marked, or not money
        if MONEY_CUES.search(text[max(0, m.start() - 40):m.start()]):
            if mode == "context":
                inserts.add(m.start())
            else:
                unresolved += 1
    # Insert from the end backwards so earlier positions stay valid.
    for pos in sorted(inserts, reverse=True):
        text = text[:pos] + "₹" + text[pos:]
    return text, n_yen + len(inserts), unresolved

# --- RapidOCR engine: loaded once, lazily ---
# Cache so the (slow) OCR model is loaded at most once per run, and only if a scanned page appears.
_OCR = {"tried": False, "engine": None, "version": ""}

# Load RapidOCR on first use; on failure, warn loudly and return None (scanned pages then come out empty).
def get_ocr():
    if _OCR["tried"]:
        return _OCR["engine"]
    _OCR["tried"] = True
    if not CONFIG["OCR_ENABLED"]:
        print("OCR is switched off (CONFIG['OCR_ENABLED'] = False): scanned pages will be left empty.")
        return None
    try:
        from rapidocr import RapidOCR
        _OCR["engine"] = RapidOCR(params={"Global.log_level": "warning"})
        try:
            _OCR["version"] = _pkg_version("rapidocr")
        except PackageNotFoundError:
            pass
        print(f"OCR engine: RapidOCR {_OCR['version']} (loaded now because a scanned page was found)")
    except Exception as e:
        print(f"!! RapidOCR could not be loaded ({type(e).__name__}: {str(e)[:100]}).")
        print("   Scanned pages will be EMPTY. Fix:  pip install -U rapidocr onnxruntime")
    return _OCR["engine"]

def _ocr_lines(img, engine):
    # Run RapidOCR and rebuild reading order: group text boxes that share a line, then read top to bottom.
    res = engine(np.asarray(img.convert("RGB")))
    if res is None or res.txts is None or len(res.txts) == 0:
        return "", 0.0
    # One item per detected box: (vertical centre, left edge, height, text, confidence).
    items = []
    for box, txt, sc in zip(res.boxes, res.txts, res.scores):
        ys =[p[1] for p in box]; xs = [p[0] for p in box]
        items.append((float(np.mean(ys)), min(xs), max(ys) - min(ys), txt, float(sc)))
    items.sort(key=lambda t: t[0])
    # Boxes whose vertical centres are within 0.6 of a text height belong to the same visual line.
    lines, cur, cur_y, cur_h = [], [], None, 0.0
    for y, x, h, txt, sc in items:
        if cur_y is None or abs(y - cur_y) <= 0.6 * max(cur_h, h):
            cur.append((x, txt)); cur_y = y if cur_y is None else (cur_y + y) / 2; cur_h = max(cur_h, h)
        else:
            lines.append(" ".join(t for _, t in sorted(cur))); cur, cur_y, cur_h = [(x, txt)], y, h
    if cur:
        lines.append(" ".join(t for _, t in sorted(cur)))
    # Return the page text and the mean OCR confidence as a 0-100 score.
    return "\n".join(lines), 100 * float(np.mean([i[4] for i in items]))

# Render a PDF page to a greyscale image at the OCR resolution.
def page_to_image(page):
    pix = page.get_pixmap(dpi=CONFIG["OCR_DPI"], colorspace=pymupdf.csGRAY)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)

def enlarge_for_ocr(img):
    # Image files arrive at whatever resolution they have (PDF pages are re-rendered at OCR_DPI instead).
    # Small images lose or garble whole lines, so enlarge them to the minimum size; never shrink.
    long_side = max(img.size)
    if long_side >= CONFIG["OCR_MIN_LONG_SIDE"]:
        return img, 1.0
    scale = CONFIG["OCR_MIN_LONG_SIDE"] / long_side
    return img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS), scale

# Safe OCR wrapper: (None, None) = no engine; ("", 0.0) = this page failed; otherwise (text, confidence).
def _ocr(img):
    engine = get_ocr()
    if engine is None:
        return None, None
    try:
        return _ocr_lines(img, engine)
    except Exception as e:
        print(f"    OCR failed on one page ({type(e).__name__}); page left empty")
        return "", 0.0

def read_pages(path):
    """-> list of {"text", "ocr": bool, "conf": float|None, "unread": bool}"""
    ext = os.path.splitext(path)[1].lower()
    # PDFs: use the text layer; OCR a page only if it has almost no text but has images or vector drawings.
    if ext == ".pdf":
        pages = []
        with pymupdf.open(path) as doc:
            for pno, page in enumerate(doc):
                txt = page.get_text()
                # RESULT: 289 pages read; 75 by OCR, mean OCR confidence 96.0; the drawings rule rescued 35 vector-outline pages (Phase3_M1_offer_letters/summary.json)
                if len(txt.strip()) < CONFIG["OCR_MIN_CHARS_PER_PAGE"] and (page.get_images() or len(page.get_drawings()) > CONFIG["OCR_MIN_DRAWINGS"]):
                    t0 = time.perf_counter(); text, conf = _ocr(page_to_image(page))
                    if text is None:
                        pages.append({"text": "", "ocr": False, "conf": None, "unread": True}); continue
                    print(f"    OCR page {pno + 1}/{doc.page_count}: {time.perf_counter() - t0:.1f}s, confidence {conf:.0f}")
                    pages.append({"text": text, "ocr": True, "conf": conf, "unread": False})
                else:
                    pages.append({"text": txt, "ocr": False, "conf": None, "unread": False})
        return pages
    # Image files (including multi-frame TIFFs): every frame is enlarged if small, then OCR'd.
    if ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"):
        pages = []
        with Image.open(path) as im:
            frames = [f.convert("L").copy() for f in ImageSequence.Iterator(im)]
        for f in frames:
            f, _ = enlarge_for_ocr(f); text, conf = _ocr(f)
            pages.append({"text": text or "", "ocr": text is not None, "conf": conf, "unread": text is None})
        return pages
    # Word, HTML and plain text have no pages, so they come back as a single "page".
    if ext == ".docx":
        text = "\n".join(p.text for p in docx.Document(path).paragraphs)
    elif ext in (".html", ".htm"):
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = BeautifulSoup(f.read(), "html.parser").get_text(separator="\n")
    else:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    return [{"text": text, "ocr": False, "conf": None, "unread": False}]



# Word starts that form real hyphenated compounds, so the hyphen is kept when a line break splits them.
KEEP_HYPHEN = {"non", "self", "co", "ex", "anti", "work", "part", "full", "year", "long", "short",
               "third", "cross", "on", "off", "in", "out", "pre", "post", "sub", "inter", "multi"}

# Abbreviations ending in a full stop, which do NOT mark the end of a sentence.
ABBR_END = re.compile(r"\b(?:Pvt|Ltd|Co|Inc|No|Rs|Sr|Jr|Dr|Mr|Mrs|Ms|viz|Govt|Dept)\.$")

def _dehyphenate(m):
    # "termi-\nnation" -> "termination", but "non-\ncompete" -> "non-compete" (a real compound).
    return f"{m.group(1)}-{m.group(2)}" if m.group(1).lower() in KEEP_HYPHEN else f"{m.group(1)}{m.group(2)}"

def rejoin_wrapped_lines(lines):
    """Join hard-wrapped lines (common in PDFs, universal in OCR output) back into paragraphs.
    A line is joined to the next when it does not end a sentence AND either the next line starts
    lowercase or this physical line runs close to the document's typical line width."""
    # "Typical line width" = the 90th percentile length of the longer lines.
    lens = sorted(len(l) for l in lines if len(l) > 20)
    width = lens[int(0.9 * (len(lens) - 1))] if lens else 0
    out, last_len = [], 0
    for l in lines:
        if out and out[-1] and l:
            prev = out[-1]
            # A line "ends" if it finishes with . : ; ! or ? (but not an abbreviation like "Pvt.").
            ended = bool(re.search(r"[.:;!?]$", prev)) and not ABBR_END.search(prev)
            if not ended and (l[0].islower() or last_len >= 0.8 * width):
                out[-1] = prev + " " + l; last_len = len(l)
                continue
        out.append(l); last_len = len(l)
    return out

def clean_text(text):
    """Conservative cleaning. Removes layout noise, keeps legal content."""
    text = unicodedata.normalize("NFKC", text)            # unify look-alike characters; keeps the rupee sign
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[\u2018\u2019]", "'", text)             # curly single quotes
    text = re.sub(r"[\u201c\u201d]", '"', text)             # curly double quotes
    text = re.sub(r"(\w+)-\n(\w)", _dehyphenate, text)     # re-join words hyphenated across a line break
    text = re.sub(r"(?im)^\s*page\s+\d+(\s+of\s+\d+)?\s*$", "", text)   # "Page 1 of 2"
    text = re.sub(r"(?m)^\s*\d+\s*$", "", text)            # bare page numbers
    text = re.sub(r"(?m)^\s*(?:\d+(?:\.\d+)*|[a-z]|[ivx]+)[.)]\s+", "", text)  # enumeration labels "1.", "(a)", "iv)"
    # Strip each line, then drop short lines that repeat 3+ times (page headers and footers).
    lines = [l.strip() for l in text.split("\n")]
    counts = Counter(l for l in lines if 0 < len(l) < 60)
    repeated = {l for l, c in counts.items() if c >= 3}    # running headers/footers repeated on many pages
    lines = [l for l in lines if l not in repeated]
    # Rebuild paragraphs, then tidy spaces and blank lines.
    lines = rejoin_wrapped_lines(lines)
    text = "\n".join(lines)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()

# "ninety (90) days" style: a number, then words in brackets, then a time unit.
DUR_PAREN = re.compile(r"\b(\d+)\s*\(\s*[a-z\- ]+\s*\)\s*(days?|weeks?|months?|years?)", re.IGNORECASE)

# A plain duration such as "90 days" or "2 years" (defined here but not used in this file).
DURATION = re.compile(r"\b\d+\s+(?:days?|weeks?|months?|years?)\b", re.IGNORECASE)

# Rewrite "ninety (90) days" as "90 days" so the number appears once.
def normalise_numbers(text):
    return DUR_PAREN.sub(lambda m: f"{m.group(1)} {m.group(2)}", text)

def build_versions(pages):
    """raw = extracted text as-is; clean = rupee repair (OCR pages only) + cleaning + number normalisation."""
    raw = "\n".join(p["text"] for p in pages)
    # Rupee repair only applies to OCR pages, since digital text layers already have the right characters.
    repaired, n_rep, n_unres = [], 0, 0
    for p in pages:
        if p["ocr"]:
            t, r, u = repair_ocr_text(p["text"]); n_rep += r; n_unres += u; repaired.append(t)
        else:
            repaired.append(p["text"])
    clean = normalise_numbers(clean_text("\n".join(repaired)))
    return raw, clean, n_rep, n_unres
