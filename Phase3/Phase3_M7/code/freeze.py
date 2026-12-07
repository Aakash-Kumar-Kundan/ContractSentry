"""Freeze the pipeline BEFORE the test run. Usage: python freeze.py <path to the development run's run_record.json> [--note "..."]
Writes reports/freeze_record.json with the model, prompt, code and bank identifiers. evaluate.py --final compares the test run's run_record.json with it and refuses
if anything differs (tuning on the test set is not allowed)."""
import json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
# The run settings that must stay identical between the development run and the test run.
KEYS = ("model", "bank_hash", "prompt_hash", "prompt_version", "code_hash", "temperature", "k", "unfilled_template_policy", "thinking_level", "combined", "temperature0_run", "max_output_tokens")
# Read the dev run record (first CLI arg) and an optional --note from the command line.
rec = json.load(open(sys.argv[1])); note =sys.argv[sys.argv.index("--note") + 1] if "--note" in sys.argv else ""
# Keep only the frozen keys (plus a timestamp) so evaluate.py can later diff them against the test run.
out = {"frozen_at": time.strftime("%Y-%m-%d %H:%M"), "from_run": rec.get("run_id"), "note": note, **{k: rec.get(k) for k in KEYS if k in rec}}
# RESULT: frozen 2026-11-21 19:18 from freeze_record_k1_lite: gemini-3.5-flash-lite, k = 1, T = 0, prompt 5.1, bank a7e27eb2ff0ea5da, "No dev tuning" (Phase3_M7/reports/freeze_record.json)
# Write the freeze record to reports/ and echo it so the operator can see what was locked.
(HERE / "reports").mkdir(exist_ok=True); json.dump(out, open(HERE / "reports/freeze_record.json", "w"), indent=1); print(json.dumps(out, indent=1))
