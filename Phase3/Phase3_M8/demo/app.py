"""ContractSentry demo: pick a masked offer letter and a party, see the weighted risk score, the risky clauses with the words that support them, and what needs review.
Run:  streamlit run demo/app.py   (from the folder that holds Phase3_M1_offer_letters, Phase3_M2, Phase3_M4, Phase3_M5 and Phase3_M8)
It shows SAVED results from a milestone 5 run; it never calls a model."""
# RETIRED: this Streamlit app was replaced by the offline demo.html built by build_static.py.
import sys
from pathlib import Path
import streamlit as st
# Make logic.py importable no matter where streamlit is launched from.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import logic as L

# Page setup, then load the question bank and the list of saved runs.
st.set_page_config(page_title="ContractSentry: offer letters", layout="wide")
bank, Q = L.load_bank(); runs = L.find_runs()
st.title("ContractSentry: reading an offer letter for one party")
st.caption("Research demo. Not legal advice. The letters are masked: names, addresses and contact details were removed before any model saw them.")
# Stop early if there is nothing to show.
if not runs:
    st.error("No saved run found. Run milestone 5 first (Phase3_M5/runs/<run>/answers.json)."); st.stop()
# Sidebar controls: which saved run, which letter, which party, and weighted or plain scoring.
with st.sidebar:
    st.header("Choose")
    run = st.selectbox("Saved run", runs, format_func=lambda r: r["label"])
    answers = __import__("json").load(open(run["dir"] / "answers.json"))
    letters = sorted({a["letter"] for a in answers}); meta = {a["letter"]: a for a in answers}
    letter = st.selectbox("Letter", letters, format_func=lambda l: f"{l}: {meta[l].get('employer', '')} ({meta[l].get('read_mode', '')})")
    party = st.radio("Party", ["employee", "employer"], format_func=lambda p: "Employee (the person who signs)" if p == "employee" else "Employer (the company)")
    weighted = st.toggle("Weight questions by importance", value=True, help="Weights come from the written hierarchy rule: severity and whether the clause binds after the job ends.")
# Warn loudly if the data is fake, and mark test-letter results as provisional.
if run["backend"] == "mock":
    st.error("FAKE MODEL OUTPUT: this run was made with an offline stand-in for the model, only to show the interface. The answers below mean nothing.")
elif meta[letter].get("set") == "test":
    st.warning("Provisional: results for this letter are agreement with agent-made labels; see the report for how far they can be trusted.")
# Build the cards and score for the chosen letter and party.
mine = [a for a in answers if a["letter"] == letter]; cs = L.cards(mine, Q, party); score = L.party_score(mine, Q, party, weighted)
risky_cards = [c for c in cs if c["risky"]]
# Three headline numbers: score, count of risky answers, count needing human review.
c1, c2, c3 = st.columns(3)
c1.metric(f"Risk score for the {party}", "n/a" if score is None else f"{score} / 100", help="100 x the weighted share of questions answered with the risky option, scaled by how enforceable each clause is. A research score, not a verdict.")
c2.metric("Risky answers", f"{len(risky_cards)} of {len(cs)}"); c3.metric("Need a person to check", sum(c["review"] for c in cs))
# Tab 1: the risky clauses with the quoted evidence highlighted (tier 1 expanded by default).
tab1, tab2, tab3, tab4 = st.tabs(["What to look at", "All questions", "The letter", "About"])
with tab1:
    if not risky_cards: st.success("No risky answers for this party in this letter.")
    for c in risky_cards:
        flag = "  ·  needs review" if c["review"] else ""
        with st.expander(f"Tier {c['tier']}  ·  {c['title']}{flag}", expanded=c["tier"] == 1):
            st.markdown(f"**What this letter says for you:** {c['message']}")
            st.markdown(f"**Answer:** {c['option_text']}")
            if c["values"]: st.markdown("**Values found:** " + ", ".join(f"{k.replace('_', ' ')} = {v}" for k, v in c["values"].items()))
            # Show each cited unit, with the quoted words highlighted in orange.
            units = {u["id"]: u for u in L.load_units(letter)}
            for e in c["evidence"]:
                u = units.get(e["unit_id"]); st.markdown(f"Evidence in unit **{e['unit_id']}**" + (f" (section: {u['heading']})" if u and u.get("heading") else ""))
                if u:
                    b, m, a = L.split_quote(u["text"], e["quote"]); st.markdown(f"> {b}**:orange[{m}]**{a}" if m else f"> {u['text']}")
            if c["agreement"] is not None: st.caption(f"Agreement across runs: {c['agreement']:.0%}  ·  enforceability factor {c['enforceability']}  ·  law as of {c['law_as_of']}")
            if c["review_reasons"]: st.caption("Why a person should check: " + "; ".join(c["review_reasons"]))
            st.caption(f"Legal basis (model-checked, not reviewed by a person): {c['legal_basis']}")
# Tab 2: every question for this party in a table.
with tab2:
    st.dataframe([{"Question": c["qid"], "Title": c["title"], "Tier": c["tier"], "Answer": c["option_text"], "Risky": "yes" if c["risky"] else "no", "Agreement": c["agreement"], "Review": "yes" if c["review"] else ""} for c in cs], use_container_width=True, hide_index=True)
# Tab 3: the masked letter unit by unit, with cited units marked (head = last heading shown, to avoid repeats).
with tab3:
    st.caption("Masked text, in numbered units. Cited units are marked.")
    cited = {e["unit_id"] for c in risky_cards for e in c["evidence"]}; head = object()
    for u in L.load_units(letter):
        if u["heading"] != head: head = u["heading"]; st.markdown(f"**{head}**" if head else "")
        st.markdown(("🟧 " if u["id"] in cited else "") + f"`{u['id']}` {u['text']}")
# Tab 4: plain description of the method and its limits.
with tab4:
    st.markdown("""**How it works.** A language model reads the whole masked letter and answers each question in a bank of 31, quoting the words that support its answer. Cheap checks test the quotes and values; three runs give an agreement figure; a written rule weights each question (severity and whether it binds after exit) and a legal factor scales each clause by how far the law is likely to enforce it.

**What it is not.** It is not legal advice and not a verdict. The question bank and its legal bases were built by model agents and have not been checked by a lawyer. The score is a research measure, tested on 12 templates only.""")
    st.caption(f"Question bank version {bank['version']}, hash {bank['bank_hash']}; run model: {run['model']}")
