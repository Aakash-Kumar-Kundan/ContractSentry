"""Run from Phase3_M6:  python -m unittest discover -s tests -v   (offline; uses synthetic answers and labels, never a real model or real labels)"""
import json, shutil, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "code"))
import common as C, label_agreement as LA, finalize_labels as FL, make_label_sheets as MS

# Tests for the agreement helpers.
class Kappa(unittest.TestCase):
    # Kappa: 1 if identical, negative if opposite, 0 at chance level, undefined with no variation.
    def test_values(self):
        self.assertAlmostEqual(LA.cohen_kappa(list("AABBN"), list("AABBN")), 1.0)
        self.assertLess(LA.cohen_kappa(list("AABB"), list("BBAA")), 0)
        self.assertIsNone(LA.cohen_kappa(list("NNNN"), list("NNNN")))          # no variation: undefined, not 'perfect'
        self.assertAlmostEqual(LA.cohen_kappa(list("AABB"), list("ABAB")), 0.0)
        self.assertTrue(LA.same_value(90, "90.0")); self.assertFalse(LA.same_value(90, 60))
        self.assertTrue(LA.same_value("India", " india ")); self.assertFalse(LA.same_value("India", "courts in Pune"))   # text values (governing_law, forum)
    # Jaccard overlap: two empty lists give 1; {U1,U2} vs {U2,U3} gives 1/3.
    def test_jaccard(self):
        self.assertEqual(LA.jaccard([], []), 1.0); self.assertAlmostEqual(LA.jaccard(["U1", "U2"], ["U2", "U3"]), 1 / 3)

# End-to-end sheets -> agreement -> adjudication -> gold labels, all on synthetic data in a temp folder.
class Pipeline(unittest.TestCase):
    @classmethod
    # Build fake pre-filled answers for every letter and question, then generate label sheets from them.
    def setUpClass(cls):
        cls.ctx = C.load(); cls.tmp = Path(tempfile.mkdtemp()); ctx = cls.ctx
        ans = []
        for i, (t, l) in enumerate(ctx["sets"]["development"] + ctx["sets"]["test"]):
            for j, q in enumerate(ctx["qids"]):
                keys = [o["key"] for o in ctx["Q"][q]["options"]]
                ans.append({"letter": l, "qid": q, "option": keys[(i + j) % len(keys)], "values": {e["name"]: 100.0 for e in ctx["Q"][q]["extract"]},
                            "evidence": [{"unit_id": "U001", "quote": "x"}], "reason": "r", "agreement": 1.0, "review": False})
        cls.prefill = cls.tmp / "answers.json"; json.dump(ans, open(cls.prefill, "w"))
        MS.main(["--prefill", str(cls.prefill), "--out", str(cls.tmp / "sheets")])
        cls.sheets = cls.tmp / "sheets"
    @classmethod
    # Delete the temp folder afterwards.
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    # Right number of sheets; blind letters have no pre-fill and a hidden key; 'risky' is never shown to annotators.
    def test_sheet_counts_and_blind_rule(self):
        n = len(self.ctx["qids"]); self.assertEqual(len(list((self.sheets / "A1").glob("*.json"))), 27); self.assertEqual(len(list((self.sheets / "A2").glob("*.json"))), 17)
        blind = C.blind_letters(self.ctx); self.assertEqual(len(blind), 6)
        s = json.load(open(self.sheets / "A2" / f"{blind[0]}.json")); self.assertTrue(s["blind"]); self.assertTrue(all(r["prefill"] is None for r in s["rows"])); self.assertEqual(len(s["rows"]), n)
        other = next(l for _, l in self.ctx["sets"]["test"] if l not in blind); s2 = json.load(open(self.sheets / "A1" / f"{other}.json")); self.assertFalse(s2["blind"]); self.assertTrue(all(r["prefill"] for r in s2["rows"]))
        self.assertTrue((self.sheets / "_blind_key" / f"{blind[0]}.json").exists())
        self.assertFalse(any('"risky"' in open(f).read() for f in (self.sheets / "A1").glob("*.json")))        # annotators are not told which option is risky
    # Helper: fill an annotator's sheets by accepting the pre-fill, except rows in 'flips' get a different option.
    def fill(self, who, flips=()):
        for f in (self.sheets / who).glob("*.json"):
            s = json.load(open(f))
            for r in s["rows"]:
                keys = [o["key"] for o in r["options"]]; opt = (r["prefill"] or {}).get("option") or keys[0]
                if (s["letter"], r["qid"]) in flips: opt = keys[(keys.index(opt) + 1) % len(keys)]
                r["label"].update({"option": opt, "values": {k: 100.0 for k in r["label"]["values"]}, "evidence_units": ["U001"], "status": "blind" if s["blind"] else "agree"})
            json.dump(s, open(f, "w"))
    # Three planted disagreements land in the queue; finalizing needs them settled; provisional/single/unreadable modes work.
    def test_agreement_queue_and_finalize(self):
        test_letters = [l for _, l in self.ctx["sets"]["test"]]; flips = {(test_letters[0], "E01"), (test_letters[3], "E03"), (test_letters[7], "R02")}
        self.fill("A1"); self.fill("A2", flips)
        out = self.tmp / "out"; rep = LA.main(["--sheets", str(self.sheets), "--out", str(out)])
        self.assertEqual(rep["disagreements"], 3); self.assertEqual(rep["test_rows_compared"], 17 * 31)
        self.assertLess(rep["pooled_percent_agreement"], 100); self.assertGreater(rep["pooled_kappa"], 0.5)
        queue = json.load(open(out / "labels/adjudication_queue.json")); self.assertEqual(len(queue), 3)
        self.assertIn("anchoring_gap_points", rep["correction_and_anchoring"]["A1"]); self.assertEqual(rep["correction_and_anchoring"]["A1"]["correction_rate"], 0.0)
        with self.assertRaises(SystemExit): FL.main(["--sheets", str(self.sheets), "--out", str(out)])           # unresolved disagreements stop the finalizer
        for r in queue: r["final"] = {"option": r["A1"]["option"], "values": r["A1"]["values"], "evidence_units": r["A1"]["evidence_units"], "note": "settled"}
        json.dump(queue, open(out / "labels/adjudication_queue.json", "w"))
        gold, var = FL.main(["--sheets", str(self.sheets), "--out", str(out)])
        self.assertEqual(len(gold), 27 * 31); src = {g["source"] for g in gold}; self.assertEqual(src, {"development_single_annotator", "test_agreed", "test_adjudicated"})
        self.assertIn("E01", var); self.assertIn("evaluable_on_test", var["E01"]); self.assertTrue((out / "labels/variability.json").exists())
        out2 = self.tmp / "out_prov"; gold2, _ = FL.main(["--sheets", str(self.sheets), "--out", str(out2), "--queue", str(out / "labels/adjudication_queue.json"), "--provisional"])
        out3 = self.tmp / "out_single"; gold3, _ = FL.main(["--sheets", str(self.sheets), "--out", str(out3), "--single", "--provisional"]); self.assertEqual(len(gold3), 837); self.assertIn("agent_provisional:test_single_annotator", {g["source"] for g in gold3})
        with self.assertRaises(SystemExit): FL.main(["--sheets", str(self.sheets), "--out", str(out3), "--single"])      # a single annotator is never presented as gold
        self.assertTrue(all(g["source"].startswith("agent_provisional:") for g in gold2)); self.assertTrue(json.load(open(out2 / "labels/PROVISIONAL.json"))["provisional"])
        f = next((self.sheets / "A1").glob("*.json")); s = json.load(open(f)); s["rows"][0]["label"].update({"option": None, "status": "unreadable"}); json.dump(s, open(f, "w"))   # garbled text: no label possible
        out4 = self.tmp / "out_unreadable"; gold4, _ = FL.main(["--sheets", str(self.sheets), "--out", str(out4), "--single", "--provisional"])
        self.assertEqual(len(gold4), 836); self.assertEqual(len(json.load(open(out4 / "labels/excluded_unreadable.json"))["rows"]), 1)   # excluded, not a problem and not scored

import plan_agent_labelling as PL, propagate_labels as PR, audit_sample as AS, audit_report as AR

# Tests for the agent-labelling tools: planning, alignment, propagation, adjudication and audit.
class AgentMode(unittest.TestCase):
    # The plan has 13 hand-labelled references and 14 siblings, with known sibling-reference pairs.
    def test_plan(self):
        plan = PL.make_plan(C.load()); own = {o["letter"] for o in plan["own"]}; sib = {s["letter"]: s["reference"] for s in plan["siblings"]}
        self.assertEqual((len(own), len(sib)), (13, 14)); self.assertTrue({"OL14", "OL04", "OL26", "OL24"} <= own)
        self.assertEqual((sib["OL30"], sib["OL03"], sib["OL15"]), ("OL26", "OL04", "OL14"))
    # Unit alignment: identical text is 'exact', a slightly different one is 'near', an unmatched one is dropped.
    def test_align(self):
        ref = [{"id": "U1", "text": "A b c"}, {"id": "U2", "text": "Notice period of 30 days applies"}, {"id": "U3", "text": "Something only in the reference"}]
        sib = [{"id": "U7", "text": "a  b c"}, {"id": "U8", "text": "Notice period of 30 days applies."}]
        m, used = PR.align(ref, sib); self.assertEqual(m, {"U1": ("U7", "exact"), "U2": ("U8", "near")}); self.assertEqual(used, {"U7", "U8"})
    # Propagation copies safe rows; flags rows where the sibling gained a matching unit or lost the evidence.
    def test_propagation_checks_each_row(self):
        ctx = C.load(); ref_units = [{"id": "U1", "heading": None, "text": "You will be on probation for a period of 6 months."}, {"id": "U2", "heading": None, "text": "Salary is paid monthly."}]
        sib_units = [dict(ref_units[0]), dict(ref_units[1]), {"id": "U3", "heading": None, "text": "You may be transferred to any other office at the Company's discretion."}]
        rows = []
        for qid in ctx["qids"]:
            r = MS.row(ctx["Q"][qid], None, False); keys = [o["key"] for o in r["options"]]
            r["label"].update({"option": keys[-1], "evidence_units": [], "status": "agent"})
            if qid == "E11": r["label"].update({"option": "A", "evidence_units": ["U1"], "values": {"probation_months": 6, "notice_during_probation_days": None}})
            rows.append(r)
        ref = {"letter": "OL14", "rows": rows}
        sheet, flagged = PR.propagate_sheet(ref, ref_units, sib_units, ctx, "AGENT-A", "OL15"); by = {r["qid"]: r for r in sheet["rows"]}
        self.assertEqual(by["E11"]["label"]["status"], "propagated"); self.assertEqual(by["E11"]["label"]["evidence_units"], ["U1"]); self.assertEqual(by["E11"]["label"]["values"]["probation_months"], 6)
        self.assertEqual(by["E13"]["label"]["status"], "needs_manual"); self.assertIsNone(by["E13"]["label"]["option"]); self.assertIn("E13", {f["qid"] for f in flagged})
        self.assertEqual(by["E03"]["label"]["status"], "propagated")
        sib2 = [dict(ref_units[1])]                                         # evidence unit missing in the sibling
        s2, f2 = PR.propagate_sheet(ref, ref_units, sib2, ctx, "AGENT-A", "OL15"); self.assertIn("E11", {f["qid"] for f in f2})
    # A settled answer updates the reference and propagated siblings but never a sibling row labelled by hand.
    def test_apply_adjudication(self):
        import apply_adjudication as AA
        ctx = C.load(); tmp = Path(tempfile.mkdtemp()); D = tmp / "sheets" / "AGENT-A"; D.mkdir(parents=True)
        plan = PL.make_plan(ctx); json.dump(plan, open(tmp / "plan.json", "w"))
        rows = []
        for qid in ctx["qids"]:
            r = MS.row(ctx["Q"][qid], None, False); r["label"].update({"option": r["options"][-1]["key"], "evidence_units": [], "status": "agent"}); rows.append(r)
        json.dump({"letter": "OL26", "rows": rows}, open(D / "OL26.json", "w"))
        PR.main(["--sheets", str(tmp / "sheets"), "--plan", str(tmp / "plan.json"), "--out-report", str(tmp / "prop.json")])
        s31 = json.load(open(D / "OL31.json")); next(r for r in s31["rows"] if r["qid"] == "E09")["label"].update({"status": "agent", "option": "B"}); json.dump(s31, open(D / "OL31.json", "w"))   # labelled by hand
        q = next(r for r in rows if r["qid"] == "E09"); first = q["options"][0]["key"]
        json.dump([{"letter": "OL26", "qid": "E09", "final": {"option": first, "values": {k: None for k in q["label"]["values"]}, "evidence_units": [], "note": "settled"}}], open(tmp / "queue.json", "w"))
        AA.main(["--sheets", str(tmp / "sheets"), "--queue", str(tmp / "queue.json"), "--plan", str(tmp / "plan.json")])
        get = lambda l: next(r for r in json.load(open(D / f"{l}.json"))["rows"] if r["qid"] == "E09")["label"]
        self.assertEqual((get("OL26")["option"], get("OL26")["status"]), (first, "adjudicated"))
        if get("OL30")["status"] == "propagated": self.assertEqual(get("OL30")["option"], first)     # copied sibling row follows the settled answer
        self.assertEqual(get("OL31")["option"], "B")                                                # a row labelled by hand is never overwritten
        shutil.rmtree(tmp, ignore_errors=True)
    # Audit sample is 60 rows, half 'not addressed', hides agent answers; report gives 54/60 agreement and a Wilson interval.
    def test_audit_sample_and_report(self):
        ctx = C.load(); tmp = Path(tempfile.mkdtemp()); gold = []
        for i, (t, l) in enumerate(ctx["sets"]["test"]):
            for j, q in enumerate(ctx["qids"]):
                keys = [o["key"] for o in ctx["Q"][q]["options"]]; none = ctx["Q"][q]["none_key"]; real = [k for k in keys if k != none][0]
                gold.append({"letter": l, "qid": q, "set": "test", "template": t, "option": none if (i + j) % 2 == 0 else real, "values": {}, "evidence_units": [], "source": "agent_provisional:x"})
        json.dump(gold, open(tmp / "gold.json", "w")); AS.main(["--gold", str(tmp / "gold.json"), "--out", str(tmp / "audit"), "--n", "60"])
        sheet = json.load(open(tmp / "audit" / "audit_sheet.json")); key = json.load(open(tmp / "audit" / "audit_key.json"))["key"]
        self.assertEqual(len(sheet["rows"]), 60); self.assertEqual(sum(k["is_none"] for k in key.values()), 30)
        self.assertNotIn("agent_option", json.dumps(sheet))                  # the auditor never sees the agents' answers
        for n, r in enumerate(sheet["rows"]):
            keys = [o["key"] for o in r["options"]]; a = key[r["row_id"]]["agent_option"]; r["label"]["option"] = a if n >= 6 else [k for k in keys if k != a][0]
        json.dump({"rows": sheet["rows"]}, open(tmp / "audit" / "audit_sheet.json", "w"))
        rep = AR.main(["--dir", str(tmp / "audit"), "--out", str(tmp / "rep")]); self.assertEqual(rep["overall"]["agree"], 54); self.assertAlmostEqual(rep["overall"]["rate"], 0.9)
        lo, hi = rep["overall"]["wilson_95"]; self.assertTrue(lo < 0.9 < hi); self.assertAlmostEqual(AR.wilson(54, 60)[0], 0.795, places=2)
        shutil.rmtree(tmp, ignore_errors=True)

# Test for the RQ4 expert ranking sheet.
class RQ4(unittest.TestCase):
    # The sheet covers 6 templates and both parties, and uses a digital letter as the Wipro representative.
    def test_sheet_has_six_templates_and_both_parties(self):
        import subprocess; subprocess.run([sys.executable, str(HERE / "code/rq4_sheet.py")], check=True, capture_output=True)
        s = json.load(open(HERE / "rq4/expert_ranking_sheet.json")); self.assertEqual(len(s["templates"]), 6); self.assertEqual(set(s["rankings"]), {"employee", "employer"})
        self.assertEqual(next(t for t in s["templates"] if t["template_id"] == "T03")["representative_letter"], "OL04")      # a digital Wipro letter, not garbled OCR

if __name__ == "__main__": unittest.main()
