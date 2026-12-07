"""Run from Phase3_M8:  python -m unittest discover -s tests -v   (offline; uses the fake sample run shipped with the demo)"""
import json, sys, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "demo"))
import logic as L

# Load the real bank and the fake sample run shipped with the demo (no real letters involved).
bank, Q = L.load_bank(); ans = json.load(open(HERE / "demo/sample_run/answers.json"))

# Tests of the plain-Python demo logic.
class Logic(unittest.TestCase):
    # Checks Indian digit grouping (3,36,877; 20,00,000) and that small numbers get no comma.
    def test_inr_grouping(self):
        self.assertEqual(L.inr(336877), "Rs. 3,36,877"); self.assertEqual(L.inr(50000), "Rs. 50,000"); self.assertEqual(L.inr(2000000), "Rs. 20,00,000"); self.assertEqual(L.inr(999), "Rs. 999")
    # Checks values are inserted into messages, missing values show "[not stated]", and no {placeholder} is left over.
    def test_message_fills_values_and_marks_missing(self):
        q = Q["E11"]; m = L.message(q, {"probation_months": 12, "notice_during_probation_days": 30}); self.assertIn("12 months", m); self.assertIn("30 days", m)
        self.assertIn("[not stated]", L.message(q, {"probation_months": None})); self.assertNotIn("{", L.message(Q["E03"], {}))
    # Checks card counts per party (19 employee, 12 employer), risky-first ordering, and scores stay within 0-100.
    def test_cards_and_scores(self):
        mine = [a for a in ans if a["letter"] == "OL14"]; cs = L.cards(mine, Q, "employee")
        self.assertEqual(len(cs), 19); self.assertEqual([c["risky"] for c in cs], sorted([c["risky"] for c in cs], key=lambda r: not r))   # risky first
        s_w, s_u = L.party_score(mine, Q, "employee", True), L.party_score(mine, Q, "employee", False); self.assertTrue(0 <= s_w <= 100 and 0 <= s_u <= 100)
        self.assertEqual(len(L.cards(mine, Q, "employer")), 12)
    # Checks the quote is found despite extra spaces (text is split around it) and a missing quote gives None.
    def test_split_quote(self):
        b, m, a = L.split_quote("You shall  not disclose any confidential information.", "not disclose any"); self.assertEqual((b, m, a), ("You shall  ", "not disclose any", " confidential information."))
        self.assertIsNone(L.split_quote("abc", "zzz")[1])
    # Checks the fake (mock) run is listed last so real runs are shown first.
    def test_find_runs_puts_the_fake_sample_last(self):
        runs = L.find_runs(); self.assertEqual(runs[-1]["backend"], "mock")

# Tests of the retired Streamlit app; skipped automatically when Streamlit is not installed.
@unittest.skipUnless(__import__("importlib.util").util.find_spec("streamlit"), "Streamlit removed (2026-11-21): the demo is the static demo.html")
class App(unittest.TestCase):
    # Checks the app runs without errors, warns on fake output, and responds to party and letter changes.
    def test_app_runs_and_warns_on_fake_output(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(str(HERE / "demo/app.py"), default_timeout=60).run(); self.assertFalse(at.exception, at.exception); self.assertEqual(len(at.metric), 3)
        at.selectbox[0].select(at.selectbox[0].options[-1]).run(); self.assertFalse(at.exception, at.exception)   # real runs come first; the fake sample is last
        self.assertTrue(any("FAKE MODEL OUTPUT" in e.value for e in at.error)); self.assertEqual(len(at.metric), 3)
        at.radio[0].set_value("employer").run(); self.assertFalse(at.exception, at.exception); self.assertIn("employer", at.metric[0].label)
        at.selectbox[1].select(at.selectbox[1].options[-1]).run(); self.assertFalse(at.exception, at.exception)

# Tests of the offline demo.html builder.
class Static(unittest.TestCase):
    # Checks the static page builds from the fake run, its JS parses (if Node exists), and law links are official only.
    def test_static_demo_builds_from_the_fake_sample(self):   # the no-server demo: one HTML file with the run, the cards and the masked units embedded
        import tempfile, build_static as BS
        out = Path(tempfile.mkdtemp()) / "demo.html"; d = BS.build(HERE / "demo/sample_run", out); h = out.read_text(encoding="utf-8")
        self.assertTrue(d["mock"]); self.assertEqual(set(d["letters"]), {"OL14", "OL36"}); self.assertIn("Fake model output", h); self.assertNotIn("__DATA__", h)
        self.assertEqual(len(d["letters"]["OL14"]["parties"]["employee"]["cards"]), 19)
        import shutil, subprocess   # the page script must parse (a stray quote once broke it); needs Node, skipped without it
        if shutil.which("node"):
            js = h.split("<script>")[1].split("</script>")[0]
            r = subprocess.run(["node", "-e", "new Function(require('fs').readFileSync(0,'utf8'))"], input=js, capture_output=True, text=True, encoding="utf-8"); self.assertEqual(r.returncode, 0, r.stderr[-300:])
        laws = [x for c in d["letters"]["OL14"]["parties"]["employee"]["cards"] for x in c["laws"] if x["url"]]
        self.assertTrue(laws and all(any(h_ in x["url"] for h_ in BS.OFFICIAL) for x in laws))   # only official or primary-text sites are linked

if __name__ == "__main__": unittest.main()
