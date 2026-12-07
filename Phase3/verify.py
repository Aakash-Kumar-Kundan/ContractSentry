"""Check that this folder reproduces the shipped results. Run from the folder that holds this file:  python verify.py
It works on a temporary copy, so the shipped files are never overwritten. No GPU, no network, no API key needed (about 1 minute).
Milestone 2 cannot be re-run here on purpose: it needs the unmasked letters, which are in the separate PRIVATE package.
Instead this checks the shipped milestone 2 outputs: totals, and that the masked text holds no e-mail, URL, phone or honorific plus name."""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
# Project root = the folder holding this script; all shipped files are found relative to it.
ROOT = Path(__file__).resolve().parent
results = []
# Record one check result and print PASS/FAIL immediately, with optional detail in brackets.
def check(name, ok, detail=""): results.append((name, bool(ok), detail)); print(("PASS  " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""))

# milestone 2 (shipped outputs)
# Load the masking report and the per-letter segmentation statistics.
rep =json.load(open(ROOT / "Phase3_M2/reports/mask_report.json")); st = json.load(open(ROOT / "Phase3_M2/reports/segment_stats.json"))
# RESULT: PASS, 27 of 27 letters passed the masking survival check (Phase3_M2/reports/mask_report.json)
check("M2 all 27 letters passed the masking checks", rep["all_passed"] and len(rep["letters"]) == 27, f"{len(rep['letters'])} letters")
# Totals across all letters: units, headings, dropped page-furniture lines (must equal the shipped numbers).
# RESULT: PASS, (2819, 863, 158) = units_total, headings_total, page_furniture_lines_dropped in Phase3_M2/reports/m2_summary.json
tot = (sum(v["units"] for v in st.values()), sum(v["headings"] for v in st.values()), sum(v["noise_lines_dropped"] for v in st.values()))
check("M2 totals: 2819 units, 863 headings, 158 furniture lines", tot == (2819, 863, 158), str(tot))
# Privacy scan of the masked text: any leftover e-mail/URL, phone number or "Mr. Name" counts as a leak.
bad = []
for f in sorted((ROOT / "Phase3_M2/masked").glob("*.txt")):
    t = f.read_text(encoding="utf-8")
    for name, rx in (("email/url", r"@|https?://|www\."), ("phone", r"\+?91[ -]?[0-9]{10}|[6-9][0-9]{9}"), ("honorific+name", r"\b(Mr|Ms|Mrs|Shri|Smt)\.? +[A-Z][a-z]+")):
        for m in re.finditer(rx, t):
            # "HRA @60%" is a pay term, not an e-mail address; skip that known false positive.
            if "HRA @60%" in t[max(0, m.start() - 4): m.end() + 12]: continue
            bad.append((f.name, name))
check("M2 masked text has no e-mail, URL, phone or honorific plus name", not bad and len(list((ROOT / "Phase3_M2/masked").glob("*.txt"))) == 27, str(bad[:3]))

# Copy the project to a temp folder so re-running builders never overwrites the shipped files.
tmp = Path(tempfile.mkdtemp()); work =tmp / "p"; shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "venv", ".venv", "__pycache__", "runs"))
# Run a command in a folder and capture its output instead of printing it.
def run(cmd, cwd): return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
# milestone 3 (clustering is deterministic for the pinned library versions)
r = run([sys.executable, "build_inventory.py"], work / "Phase3_M3/code")
inv = json.load(open(work / "Phase3_M3/inventory.json")) if r.returncode == 0 else None
check("M3 build runs", r.returncode == 0, r.stderr[-200:] if r.returncode else "")
if inv:
    # Count how many clusters fall under each relevance label.
    rel = {}
    for c in inv["clusters"]: rel[c["relevance"]] = rel.get(c["relevance"], 0) + 1
    # RESULT: PASS, 574 unique units, 45 clusters; risk 21, benefit 11, information 6, administrative 6, artifact 1 (Phase3_M3/summary.json)
    check("M3 574 unique units and 45 clusters", inv["unique_units"] == 574 and len(inv["clusters"]) == 45, f'{inv["unique_units"]} units, {len(inv["clusters"])} clusters')
    check("M3 relevance counts (risk 21, benefit 11, information 6, administrative 6, artifact 1)", rel == {"risk": 21, "benefit": 11, "information": 6, "administrative": 6, "artifact": 1}, str(rel))
    # Compare cluster sizes with the shipped inventory; a mismatch usually means different library versions.
    same = json.load(open(ROOT / "Phase3_M3/inventory.json"))["clusters"]
    check("M3 cluster sizes identical to the shipped inventory", [c["size"] for c in inv["clusters"]] == [c["size"] for c in same], "if this fails and counts above pass, library versions differ: see requirements-pinned.txt")
# milestone 4
# Rebuild the question bank; the hash below proves it is byte-for-byte the frozen version.
r = run([sys.executable, "build_bank.py"], work / "Phase3_M4/code")
check("M4 bank builds and freezes", r.returncode == 0, (r.stdout + r.stderr)[-200:] if r.returncode else r.stdout.strip())
b = json.load(open(work / "Phase3_M4/bank/bank_0.1.json"))
# RESULT: PASS, 31 questions, hash a7e27eb2ff0ea5da (Phase3_M4/reports/m4_summary.json); validator: 0 errors, 32 warnings (verify.py run, 2026-11-22)
check("M4 31 questions, hash a7e27eb2ff0ea5da", len(b["questions"]) == 31 and b["bank_hash"] == "a7e27eb2ff0ea5da", f'{len(b["questions"])} questions, {b["bank_hash"]}')
# Run the bank validator; exit code 0 means no schema or consistency errors.
v = run([sys.executable, "bank_validate.py", "../bank/bank_0.1.json"], work / "Phase3_M4/code")
check("M4 validator reports 0 errors", v.returncode == 0, v.stdout.splitlines()[0] if v.stdout else v.stderr[-200:])
# Clean up the temp copy, print the summary and exit non-zero if anything failed.
shutil.rmtree(tmp, ignore_errors=True)
failed =[n for n, ok, _ in results if not ok]
# RESULT: "10 of 10 checks passed" (verify.py run with PYTHONUTF8=1 on 2026-11-22; without it, 8 of 10: PHASE3_DETAILED_REPORT.md section 3.9)
print(f"\n{len(results) - len(failed)} of {len(results)} checks passed" + ("" if not failed else "; FAILED: " + "; ".join(failed)))
sys.exit(1 if failed else 0)
