"""Run from the Phase3_M5 folder:  python -m unittest discover -s tests -v    (no network, no API key, no GPU)"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "code"))
import parsers as P, check as C, prompts as PR

# Q builds a fake question (override fields with kwargs); U is three fake letter units used as the "letter" below.
Q = lambda **kw: {"id": "E03", "party": "employee", "title": "t", "instructions": "i", "options": [{"key": "A", "text": "a", "risky": True}, {"key": "B", "text": "b", "risky": False}, {"key": "N", "text": "n", "risky": False}],
                  "none_key": "N", "extract": [], **kw}
U = [{"id": "U001", "heading": "Service", "text": "You will serve TCSL for a minimum period of one (1) year, failing which you will pay TCSL `50,000/- as training costs."},
     {"id": "U002", "heading": "Notice", "text": "Either party may end the employment on three months' notice."},
     {"id": "U003", "heading": "Annex", "text": "Second employee: <<pls insert employee name>> shall keep this confidential."}]

# Tests for the money and duration parsers.
class Parsers(unittest.TestCase):
    # Checks rupee formats (Rs., backtick, lakh/crore, Indian commas, words) become plain numbers, and non-money gives None.
    def test_money(self):
        for t, e in [("Rs. 50,000/-", 50000), ("`50,000/-", 50000), ("₹ 30,000", 30000), ("INR 3,36,877 per annum", 336877), ("Rs. 20,00,000", 2000000), ("3.5 lakhs", 350000),
                     ("2 crore", 2e7), ("Rupees Twenty Five Thousand Only", 25000), ("Rupees Three Lakhs Fifty Thousand Only", 350000), ("Rs.3 lacs", 300000), ("50000", 50000)]:
            self.assertEqual(P.parse_money(t), e, t)
        for t in ("twelve months", "12", "no amount"): self.assertIsNone(P.parse_money(t), t)
    # Checks durations in words/digits convert to the requested unit (days or months).
    def test_duration(self):
        for t, u, e in [("one (1) year", "months", 12), ("90 days", "days", 90), ("three months' notice", "days", 90), ("twenty four (24) months", "months", 24), ("6 months", "days", 180),
                        ("two years", "months", 24), ("forty five days", "days", 45), ("30 days", "months", 1)]:
            self.assertAlmostEqual(P.parse_duration(t, u), e, msg=t)
        self.assertIsNone(P.parse_duration("no period"))

# Tests for matching a model's quote back to the letter text.
class Quotes(unittest.TestCase):
    T = {u["id"]: u["text"] for u in U}
    # A verbatim quote is 'exact', even when the model writes the rupee sign for the letter's backtick.
    def test_exact_and_rupee_sign(self):
        self.assertEqual(C.find_quote("pay TCSL `50,000/- as training costs", self.T, "U001")[0], "exact")
        self.assertEqual(C.find_quote("pay TCSL ₹50,000/- as training costs", self.T, "U001")[0], "exact")   # model writes the rupee sign, letter has a backtick
    # A quote differing only in punctuation/brackets still matches, labelled 'normalised'.
    def test_normalised(self):
        self.assertEqual(C.find_quote("minimum period of one 1 year", self.T, "U001")[0], "normalised")
    # A quote found in a different unit is reported with that unit's id; an invented quote is 'not_found'.
    def test_other_unit_and_missing(self):
        s, found, _ = C.find_quote("on three months' notice", self.T, "U001"); self.assertEqual((s, found), ("exact_other_unit", "U002"))
        self.assertEqual(C.find_quote("the employee may leave any time without notice at all", self.T, "U001")[0], "not_found")
    # A merely similar quote must be flagged as fuzzy, not silently accepted as a real match.
    def test_fuzzy_is_flagged_not_accepted(self):
        s, _, score = C.find_quote("You will serve TCSL for a minimum period of one year, failing which you will pay TCSL 50000 as training cost", self.T, "U001"); self.assertIn(s, ("normalised", "fuzzy"))

# Tests for checking one model answer (option, values, evidence).
class Answers(unittest.TestCase):
    # Helper: a valid baseline answer; kwargs override single fields to break it in a chosen way.
    def ans(self, **kw):
        base = {"option": "A", "values": [{"name": "amount", "text": "`50,000/-"}, {"name": "period_months", "text": "one (1) year"}],
                "evidence": [{"unit_id": "U001", "quote": "failing which you will pay TCSL `50,000/- as training costs"}], "reason": "r"}; base.update(kw); return base
    q = Q(extract=[{"name": "amount", "type": "money", "unit": "INR"}, {"name": "period_months", "type": "duration", "unit": "months"}])
    # A well-formed answer has no failures, parses its values, and only warns when a value is outside the quote.
    def test_good_answer_passes(self):
        r = C.check_answer(self.ans(), self.q, U); self.assertEqual(r["failures"], [], r)
        self.assertEqual(r["values"]["amount"]["parsed"], 50000)
        self.assertTrue(r["values"]["period_months"]["in_unit"]); self.assertFalse(r["values"]["period_months"]["in_quote"]); self.assertIn("value_outside_quote", r["flags"])
    # A claimed amount that does not appear in the quoted text is a failure.
    def test_value_not_in_quote(self):
        r = C.check_answer(self.ans(values=[{"name": "amount", "text": "Rs. 75,000/-"}, {"name": "period_months", "text": "one (1) year"}]), self.q, U)
        self.assertIn("value_not_in_quote:amount", r["failures"])
    # Hallucinated evidence (made-up quote, non-existent unit id) is caught.
    def test_invented_quote_and_unknown_unit(self):
        r = C.check_answer(self.ans(evidence=[{"unit_id": "U777", "quote": "a sentence that is nowhere in the letter at all"}]), self.q, U)
        self.assertIn("quote_not_found", r["failures"]); self.assertIn("unit_id_unknown", r["failures"])
    # A real answer needs evidence and a valid option key; 'none' with no evidence is fine.
    def test_missing_evidence_and_invalid_option(self):
        self.assertIn("evidence_missing", C.check_answer(self.ans(evidence=[]), self.q, U)["failures"])
        self.assertIn("invalid_option", C.check_answer(self.ans(option="Z"), self.q, U)["failures"])
        self.assertEqual(C.check_answer({"option": "N", "values": [], "evidence": [], "reason": "x"}, Q(), U)["failures"], [])
    # Evidence taken from an excluded (unfilled template) unit is rejected.
    def test_unfilled_template_evidence_refused(self):
        a = {"option": "A", "values": [], "evidence": [{"unit_id": "U003", "quote": "shall keep this confidential"}], "reason": "r"}
        self.assertIn("evidence_from_unfilled_template", C.check_answer(a, Q(), U, excluded={"U003"})["failures"])
    # E04's option must agree with its values (equal notice periods cannot be 'employer notice shorter').
    def test_e04_consistency(self):
        q = Q(id="E04", extract=[{"name": "employer_notice_days", "type": "duration", "unit": "days"}, {"name": "employee_notice_days", "type": "duration", "unit": "days"}])
        ev = [{"unit_id": "U002", "quote": "on three months' notice"}]
        a = {"option": "A", "values": [{"name": "employer_notice_days", "text": "three months"}, {"name": "employee_notice_days", "text": "three months"}], "evidence": ev, "reason": "r"}
        self.assertIn("inconsistent_option_and_values", C.check_answer(a, q, U)["failures"])
    # Raw model text: prose or incomplete JSON is rejected; JSON inside a code fence is accepted.
    def test_parse_response(self):
        self.assertIsNone(C.parse_response("Sure! here it is")[0]); self.assertIsNone(C.parse_response('{"option": "A"}')[0])
        self.assertIsNotNone(C.parse_response('```json\n{"option":"A","values":[],"evidence":[],"reason":"x"}\n```')[0])

# Tests for combining the k repeated runs into one answer with an agreement score.
class Aggregation(unittest.TestCase):
    q = Q()
    # Helper: a fake run result with a chosen option (None = invalid run) and optional check failures.
    def run_(self, tag, opt, fails=()):
        p = {"option": opt, "values": [], "evidence": [], "reason": "r"} if opt else None
        return {"tag": tag, "parsed": p, "parse_errors": [], "check": {"option_ok": bool(opt), "failures": list(fails), "flags": [], "values": {}}}
    # Three identical runs give full agreement and no review.
    def test_unanimous(self):
        a = C.aggregate([self.run_("r0", "N"), self.run_("r1", "N"), self.run_("r2", "N")], self.q, 3); self.assertEqual((a["option"], a["agreement"], a["review"]), ("N", 1.0, False))
    # 2 of 3 agreeing is enough; a three-way split is flagged as low agreement.
    def test_two_of_three_passes_one_of_three_goes_to_review(self):
        a = C.aggregate([self.run_("r0", "A"), self.run_("r1", "A"), self.run_("r2", "B")], self.q, 3); self.assertFalse(a["review"]); self.assertEqual(a["option"], "A")
        b = C.aggregate([self.run_("r0", "A"), self.run_("r1", "B"), self.run_("r2", "N")], self.q, 3); self.assertIn("low_agreement", b["review_reasons"])
    # Runs that failed to parse count as disagreement, so the question goes to review.
    def test_invalid_run_counts_against_agreement(self):
        a = C.aggregate([self.run_("r0", "A"), self.run_("r1", None), self.run_("r2", None)], self.q, 3); self.assertTrue(a["review"]); self.assertIn("some_runs_invalid", a["review_reasons"])
    # Even unanimous runs go to review if their checks failed.
    def test_failed_check_routes_to_review(self):
        a = C.aggregate([self.run_("r0", "A", ["quote_not_found"]), self.run_("r1", "A", ["quote_not_found"]), self.run_("r2", "A", ["quote_not_found"])], self.q, 3)
        self.assertTrue(a["review"]); self.assertIn("check_failed:quote_not_found", a["review_reasons"])
    # If no run is valid, the only review reason is 'no_valid_run'.
    def test_no_valid_run(self):
        self.assertEqual(C.aggregate([self.run_("r0", None)], self.q, 3)["review_reasons"], ["no_valid_run"])

# Tests for prompt construction.
class Prompts(unittest.TestCase):
    # Prompt must not leak the 'risky' flag, must mark unfilled-template units, and puts the letter first.
    def test_prompt_hides_risky_flag_and_marks_template(self):
        q = Q(); system, user = PR.build_prompt("OL36", U, q, excluded={"U003"})
        self.assertNotIn("risky", user.lower()); self.assertIn("UNFILLED TEMPLATE", user); self.assertTrue(user.index("LETTER OL36") < user.index("QUESTION E03"))
        self.assertEqual(PR.response_schema(q)["properties"]["option"]["enum"], ["A", "B", "N"])

# Tests that run the command-line runner with the fake (mock) backend; no network needed.
class Runner(unittest.TestCase):
    # Helper: run run_stage45.py as a subprocess; without an env override, ALLOW_TEST is removed.
    def run_cli(self, *args, env=None):
        e = {**os.environ, **(env or {})}; e.pop("ALLOW_TEST", None) if env is None else None
        return subprocess.run([sys.executable, str(HERE / "code/run_stage45.py"), *args], capture_output=True, text=True, env=e)
    # Test-set letters are refused unless BOTH the flag and the environment variable are given.
    def test_test_letters_are_refused(self):
        r = self.run_cli("--backend", "mock", "--letters", "OL03", "--questions", "E01", "--dry-run"); self.assertNotEqual(r.returncode, 0); self.assertIn("REFUSED", r.stdout + r.stderr)
        r = self.run_cli("--backend", "mock", "--letters", "OL03", "--questions", "E01", "--dry-run", "--allow-test"); self.assertNotEqual(r.returncode, 0)   # flag without the env var still refused
    # The pilot mode rejects too-large requests; a dry run on one development letter succeeds.
    def test_pilot_limits_and_dry_run(self):
        r = self.run_cli("--backend", "mock", "--letters", "dev", "--pilot"); self.assertNotEqual(r.returncode, 0)
        r = self.run_cli("--backend", "mock", "--letters", "OL14", "--questions", "E03,E04", "--dry-run", "--k", "3"); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("= 3 calls", r.stdout)   # combined mode: 1 call per letter per run, k=3, no t0
    def test_mock_covers_every_question(self):   # R05's rules are a list of regexes that must all match; the fake model used to crash on them
        r = self.run_cli("--backend", "mock", "--letters", "OL14", "--questions", "all", "--run-id", "unittest_all_q"); self.assertEqual(r.returncode, 0, r.stderr)
        import shutil; shutil.rmtree(HERE / "runs/unittest_all_q"); (HERE / "reports/m5_MOCK_pipeline_test_report.json").unlink(missing_ok=True)
    # Full mock run with injected faults: checks call counts, run record, report warning, review routing and re-aggregation.
    def test_end_to_end_mock_with_faults(self):
        rid = "unittest_mock_run"
        r = self.run_cli("--backend", "mock", "--letters", "OL14,OL36", "--questions", "E03,E04,E17,R02", "--mock-fault-rate", "0.3", "--run-id", rid, "--k", "3", "--temperature", "0.7"); self.assertEqual(r.returncode, 0, r.stderr)
        run = HERE / "runs" / rid; ans = json.load(open(run / "answers.json")); rec = json.load(open(run / "run_record.json"))
        self.assertEqual(len(ans), 8); self.assertEqual(rec["backend"], "mock"); self.assertTrue(rec["combined"])
        self.assertEqual(len(list((run / "raw_calls").glob("*/*.json"))), 6)   # each letter sent 3 times, all questions in one reply
        self.assertEqual(json.load(open(run / "m5_MOCK_pipeline_test_report.json"))["calls"], 6); self.assertEqual(rec["bank_hash"], "a7e27eb2ff0ea5da")
        rep = json.load(open(run / "m5_MOCK_pipeline_test_report.json")); self.assertIn("MOCK RUN", rep["WARNING"]); self.assertLess(rep["json_valid_rate"], 1.0)   # injected faults were seen
        self.assertTrue(any(a["review"] for a in ans))
        r2 = self.run_cli("--aggregate-only", rid); self.assertEqual(r2.returncode, 0, r2.stderr)   # re-check without calls
        import shutil; shutil.rmtree(run); (HERE / "reports/m5_MOCK_pipeline_test_report.json").unlink(missing_ok=True)
    # (Checks the two ablation modes; details in the trailing note.)
    def test_ablations(self):   # milestone 7: no_headings drops only the '== ... ==' lines; no_bank writes boolean 'risky' with option null; both k=1 at temperature 0
        import shutil
        u = [{"id": "U001", "heading": "Notice", "text": "Either party may give 30 days notice."}]
        self.assertIn("== Notice ==", PR.build_combined_prompt("OLX", u, [Q()])[1]); self.assertNotIn("==", PR.build_combined_prompt("OLX", u, [Q()], headings=False)[1])
        for abl in ("no_headings", "no_bank"):
            rid = f"unittest_{abl}"; r = self.run_cli("--backend", "mock", "--letters", "OL14,OL36", "--questions", "E03,E07,E04,R08", "--ablation", abl, "--run-id", rid); self.assertEqual(r.returncode, 0, r.stderr)
            run = HERE / "runs" / rid; rec = json.load(open(run / "run_record.json")); ans = json.load(open(run / "answers.json"))
            self.assertEqual((rec["ablation"], rec["k"], rec["temperature"], rec["temperature0_run"]), (abl, 1, 0.0, False)); self.assertEqual(len(list((run / "raw_calls").glob("*/*.json"))), 2); self.assertEqual(len(ans), 8)
            if abl == "no_bank":
                self.assertTrue(all(a["option"] is None and isinstance(a["risky"], bool) for a in ans))
                byq = {(a["letter"], a["qid"]): a["answer"] for a in ans}; self.assertEqual(byq[("OL14", "E03")], byq[("OL14", "E07")])   # same clause type and party: one item
            shutil.rmtree(run)
        for f in ("m5_MOCK_pipeline_test_report.json", "m5_MOCK_no_bank_report.json"): (HERE / "reports" / f).unlink(missing_ok=True)

if __name__ == "__main__": unittest.main()
