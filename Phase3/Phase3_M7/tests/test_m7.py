"""Run from Phase3_M7:  python -m unittest discover -s tests -v   (offline; synthetic gold labels and answers, never real ones)"""
import json, shutil, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "code"))
import common as C, metrics as M, bootstrap as B, scoring as S, baselines as BL, evaluate as E

# Load the real bank and split once; the tests below only use synthetic answers and labels.
ctx = C.load(); Q = ctx["Q"]

# Tests of the pure maths: scoring, metrics and the bootstrap.
class Maths(unittest.TestCase):
    # Checks R(p) on a hand-worked example (weighted 66.67 vs unweighted 50.0) and Spearman = -1 for reversed ranks.
    def test_scoring_known_numbers(self):
        # Tiny two-question bank: weights 1.0 and 0.5, enforceability factors 1.0 and 0.5.
        q ={"A1": {"party": "employee", "weight": 1.0, "legal": {"factor": 1.0}}, "A2": {"party": "employee", "weight": 0.5, "legal": {"factor": 0.5}}}
        ans = {("L", "A1"): {"risky": True}, ("L", "A2"): {"risky": False}}
        self.assertAlmostEqual(S.letter_scores(ans, q)["L"]["employee"], 66.67, places=2); self.assertAlmostEqual(S.letter_scores(ans, q, weighted=False)["L"]["employee"], 50.0)
        self.assertAlmostEqual(S.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
    # Checks accuracy, value accuracy, false-positive values, evidence overlap, and that no evaluable questions gives None.
    def test_metrics(self):
        rows = [{"letter": "L1", "qid": "E03", "template": "T1", "gold": "A", "pred": "A", "gold_values": {"amount": 50000}, "pred_values": {"amount": 50000}, "gold_ev": ["U1"], "pred_ev": ["U1"], "risky_gold": True, "risky_pred": True},
                {"letter": "L2", "qid": "E03", "template": "T2", "gold": "N", "pred": "A", "gold_values": {"amount": None}, "pred_values": {"amount": 100}, "gold_ev": [], "pred_ev": ["U9"], "risky_gold": False, "risky_pred": True}]
        m = M.evaluate(rows, Q, {"E03"}); self.assertEqual(m["accuracy_evaluable"], 0.5); self.assertEqual((m["value_accuracy"], m["values_given_where_gold_has_none"]), (1.0, 1))
        self.assertEqual(M.evidence_overlap(rows)["cited_unit_in_gold_evidence"], 1.0)
        m2 = M.evaluate(rows, Q, set()); self.assertIsNone(m2["accuracy_evaluable"])                 # nothing evaluable: not 'perfect', just not measured
    # Checks the bootstrap is reproducible for a fixed seed, resamples the 4 templates, and the estimate lies in its CI.
    def test_bootstrap_is_seeded_and_resamples_templates(self):
        rows = [{"template": f"T{i % 4}", "gold": "A", "pred": "A" if i % 5 else "B", "qid": "E03", "risky_gold": True, "risky_pred": True, "gold_values": {}, "pred_values": {}} for i in range(80)]
        f = lambda rs: None if not rs else sum(r["gold"] == r["pred"] for r in rs) / len(rs)
        a = B.bootstrap({"x": rows, "y": rows[:40] + rows[40:]}, f, 200, 1); b = B.bootstrap({"x": rows, "y": rows}, f, 200, 1); self.assertEqual(a, b)
        self.assertEqual(a["templates_resampled"], 4); lo, hi = a["arms"]["x"]["ci95"]; self.assertTrue(lo <= a["arms"]["x"]["estimate"] <= hi)

# Tests of the two baselines on the masked development and test letters.
class Baselines(unittest.TestCase):
    # Checks both baselines give one valid option per (letter, question), 31 questions per letter.
    def test_rules_and_tfidf(self):
        dev = [l for l in ctx["sets"]["development"]]; units = {l: json.load(open(ctx["root"] / f"Phase3_M2/units/{l}.json"))["units"] for l in dev}
        rb = BL.rules_baseline(Q, units, dev); self.assertEqual(len(rb), len(dev) * 31); self.assertTrue(all(r["option"] in [o["key"] for o in Q[q]["options"]] for (l, q), r in rb.items()))
        gold = [{"letter": l, "qid": q, "set": "development", "template": ctx["sets"]["development"][l], "option": r["option"], "values": {}, "evidence_units": [e["unit_id"] for e in r["evidence"]]} for (l, q), r in rb.items()]
        tl = sorted(ctx["sets"]["test"])[:2]; tu = {l: json.load(open(ctx["root"] / f"Phase3_M2/units/{l}.json"))["units"] for l in tl}
        tf = BL.tfidf_baseline(Q, {**units, **tu}, gold, tl); self.assertEqual(len(tf), 2 * 31); self.assertTrue(all(r["option"] in [o["key"] for o in Q[q]["options"]] for (l, q), r in tf.items()))

# End-to-end tests of evaluate.py on synthetic data written to a temp folder (never the real reports folder).
class Pipeline(unittest.TestCase):
    # Build fake gold labels and fake model answers; every 10th answer is deliberately flipped to a wrong option.
    @classmethod
    def setUpClass(cls):
        cls.tmp =Path(tempfile.mkdtemp()); test = sorted(ctx["sets"]["test"]); dev = sorted(ctx["sets"]["development"])
        dunits = {l: json.load(open(ctx["root"] / f"Phase3_M2/units/{l}.json"))["units"] for l in dev}; rb = BL.rules_baseline(Q, dunits, dev)
        gold = [{"letter": l, "qid": q, "set": "development", "template": ctx["sets"]["development"][l], "option": r["option"], "values": {}, "evidence_units": [e["unit_id"] for e in r["evidence"]], "source": "x"} for (l, q), r in rb.items()]
        tt = sorted(set(ctx["sets"]["test"].values())); cls.flips = set(); ans = []
        for i, l in enumerate(test):
            for j, q in enumerate(ctx["qids"]):
                keys = [o["key"] for o in Q[q]["options"]]; opt = keys[(tt.index(ctx["sets"]["test"][l]) + j) % len(keys)]
                gold.append({"letter": l, "qid": q, "set": "test", "template": ctx["sets"]["test"][l], "option": opt, "values": {}, "evidence_units": ["U001"], "source": "x"})
                pred = keys[(keys.index(opt) + 1) % len(keys)] if (i * 31 + j) % 10 == 0 else opt
                if pred != opt: cls.flips.add((l, q))
                ans.append({"letter": l, "qid": q, "option": pred, "values": {}, "evidence": [{"unit_id": "U001", "quote": "x"}], "agreement": 1.0, "review": False, "single_run_option": pred})
        var = {"per_question": {q: {s: {"distinct_template_answers": len({g["option"] for g in gold if g["qid"] == q and g["set"] == s and g["template"] is not None})} for s in ("development", "test")} for q in ctx["qids"]}}
        cls.gp, cls.vp, cls.ap = cls.tmp / "gold.json", cls.tmp / "var.json", cls.tmp / "run/answers.json"; cls.ap.parent.mkdir()
        json.dump(gold, open(cls.gp, "w")); json.dump(var, open(cls.vp, "w")); json.dump(ans, open(cls.ap, "w")); cls.ev = {q for q, r in var["per_question"].items() if r["test"]["distinct_template_answers"] >= 2}
    # Remove the temp folder after the tests.
    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)
    # Helper: call evaluate.main on the synthetic files with a small B for speed.
    def run_(self, out, *extra, final=True, set_="test"):
        args = ["--set", set_, "--answers", str(self.ap), "--gold", str(self.gp), "--variability", str(self.vp), "--out", str(self.tmp / out), "--B", "100", *extra]
        return E.main(args + (["--final"] if final else []))
    # Checks that scoring the test set without --final is refused.
    def test_test_set_requires_final(self):
        with self.assertRaises(SystemExit): self.run_("o0", final=False)
    # Checks the development set scores without --final, and TF-IDF is left out there (it would leak).
    def test_development_set_can_be_scored_freely(self):
        r = self.run_("odev", final=False, set_="development"); self.assertFalse(r["final"]); self.assertIn("keyword_rules", r["metrics_by_arm"]); self.assertNotIn("tfidf_trained_on_development_labels", r["metrics_by_arm"])
    # Checks a final run gives the expected accuracy and intervals, then that a second final run is refused unless forced.
    def test_final_scores_once(self):
        # Expected accuracy = 1 - (flipped evaluable answers / evaluable rows).
        r =self.run_("o1"); m = r["metrics_by_arm"]; self.assertEqual(r["rows_per_arm"], 17 * 31)
        n = sum(q in self.ev for (_, q) in [(l, q) for l in sorted(ctx["sets"]["test"]) for q in ctx["qids"]]); bad = sum(q in self.ev for (_, q) in self.flips)
        self.assertAlmostEqual(m["main"]["accuracy_evaluable"], 1 - bad / n, places=3); self.assertIn("tfidf_trained_on_development_labels", m); self.assertEqual(r["pipeline_freeze"]["recorded"], False)
        self.assertEqual(len(r["bootstrap_over_templates"]["accuracy_evaluable"]["arms"]["main"]["ci95"]), 2); self.assertIn("difference_vs_main", r["bootstrap_over_templates"]["accuracy_evaluable"]["arms"]["keyword_rules"])
        self.assertIsNone(r["rq4"]["expert_spearman"])
        with self.assertRaises(SystemExit): self.run_("o1")                                     # a second final scoring is refused
        self.run_("o1", "--force", "documented re-score for the test"); self.assertTrue((self.tmp / "o1/rescoring.log").exists())
    # Checks a test run whose model differs from the frozen record is refused, unless explicitly allowed.
    def test_freeze_mismatch_is_refused(self):
        out = self.tmp / "o2"; out.mkdir(); json.dump({"model": "a", "prompt_hash": "p1"}, open(out / "freeze_record.json", "w")); json.dump({"model": "b", "prompt_hash": "p1"}, open(self.ap.parent / "run_record.json", "w"))
        try:
            with self.assertRaises(SystemExit): self.run_("o2")
            r = self.run_("o2", "--allow-changed-pipeline"); self.assertFalse(r["pipeline_freeze"]["matches"])
        finally: (self.ap.parent / "run_record.json").unlink()
    # Checks that a filled expert ranking sheet produces Spearman results for all four score variants.
    def test_rq4_with_a_filled_expert_sheet(self):
        tt = sorted(set(ctx["sets"]["test"].values())); sheet = {"rankings": {p: [{"template_id": t, "rank": i + 1} for i, t in enumerate(tt)] for p in ("employee", "employer")}}
        ep = self.tmp / "expert.json"; json.dump(sheet, open(ep, "w")); r = self.run_("o3", "--expert", str(ep)); es = r["rq4"]["expert_spearman"]
        self.assertEqual(set(es), {"model_weighted", "model_unweighted", "gold_weighted", "gold_unweighted"}); self.assertIn("variations", r["rq4"]["sensitivity_one_step_weight_changes"]["employee"])

if __name__ == "__main__": unittest.main()
