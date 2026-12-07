"""Timing log for RQ1 (minutes per step per question). Usage:
  python timing.py start E11 draft  --who A1 --mode assisted      # starts the clock
  python timing.py stop  E11                                       # stops it and appends a row to timing.jsonl
Steps: draft, legal_check, review, hierarchy. mode: assisted or manual. A row is written only when a person runs both commands."""
import json, sys, time, argparse
from pathlib import Path
# LOG: finished timings, one JSON object per line (JSONL). STATE: clocks that are started but not stopped yet.
LOG = Path(__file__).resolve().parent.parent / "reports" / "timing.jsonl"; STATE = Path(__file__).resolve().parent / ".timing_state.json"
# Parse the command line, then either start a clock for a question or stop it and log the minutes taken.
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("action", choices=["start", "stop"]); ap.add_argument("qid"); ap.add_argument("step", nargs="?", default="draft")
    ap.add_argument("--who", default=""); ap.add_argument("--mode", default="assisted", choices=["assisted", "manual"]); a = ap.parse_args()
    # Load the running clocks (if any); start saves the current time t0 for this question.
    st = json.load(open(STATE)) if STATE.exists() else {}
    if a.action == "start":
        st[a.qid] = {"step": a.step, "who": a.who, "mode": a.mode, "t0": time.time()}; json.dump(st, open(STATE, "w")); print("started", a.qid, a.step)
    else:
        # Stop: remove the clock, convert seconds elapsed to minutes, append one line to the log.
        s = st.pop(a.qid, None)
        if not s: sys.exit("no running clock for " + a.qid)
        row = {"qid": a.qid, "step": s["step"], "who": s["who"], "mode": s["mode"], "minutes": round((time.time() - s["t0"]) / 60, 2), "ended": time.strftime("%Y-%m-%d %H:%M")}
        LOG.parent.mkdir(exist_ok=True); open(LOG, "a").write(json.dumps(row) + "\n"); json.dump(st, open(STATE, "w")); print(row)
if __name__ == "__main__": main()
