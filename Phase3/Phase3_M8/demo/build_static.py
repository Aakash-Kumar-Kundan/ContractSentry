"""Build the demo as ONE self-contained HTML file (no Streamlit, no server, works offline): open demo.html by double-clicking it.
It embeds the saved answers of one milestone 5 run, the bank's questions and the masked units of those letters; nothing is sent anywhere.
Usage (from the project folder): python Phase3_M8/demo/build_static.py [--run test_k1_lite] [--out Phase3_M8/demo/demo.html]"""
import argparse, ast, json, re, sys
from urllib.parse import urlparse, quote
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import logic as L

# Only official or primary-text sites are linked: India Code (statutes), the Supreme Court, and Indian Kanoon (full judgment texts).
# Blogs and law-firm commentary in the library are left out. Statute entries with no URL reuse their Act's official text from another entry.
OFFICIAL = ("indiacode.nic.in", "sci.gov.in", "indiankanoon.org")

# Build {citation id: link info} from the legal library, keeping only official/primary-text links.
def law_links(root=L.ROOT):
    lib = json.load(open(root / "Phase3_M4/sources/legal_library.json", encoding="utf-8"))["entries"]
    # The library stores URLs as a list, or sometimes as a string that looks like a list; normalise to a real list.
    def urls(e):
        u = e.get("source_urls") or []
        return ast.literal_eval(u) if isinstance(u, str) and u.startswith("[") else (u if isinstance(u, list) else [])
    # Pick the best official URL for an entry (hostname must end with an allowed site), or None.
    def official(e):
        good =[u for u in urls(e) if any(urlparse(u).hostname and urlparse(u).hostname.endswith(h) for h in OFFICIAL)]
        good.sort(key=lambda u: ("indiankanoon" not in u) if e["kind"] == "case" else ("/handle/" not in u))   # judgments: Indian Kanoon first; Acts: the India Code page first
        return good[0] if good else None
    # Remember one official page per Act so statute entries without their own URL can reuse it.
    act = {}
    for e in lib:
        if e["kind"] == "statute" and official(e): act.setdefault(e["instrument"], official(e))
    # Make one record per library entry: a readable label for the tooltip, a short tag name, the link and its site.
    out = {}
    for e in lib:
        inst =e["instrument"] if e["kind"] == "case" else re.sub(r"\s*\(.*$", "", e["instrument"]).strip()     # drop a trailing note in brackets
        prov = e["provision"].split(";")[0].strip()
        label = inst if e["kind"] in ("case", "commencement") or prov in ("general", "not identified") else f"{inst}, {prov}"
        if "Shops" in inst: label += " (a state law: it applies only where it covers the employer)"
        url = official(e) or (act.get(e["instrument"]) if e["kind"] == "statute" else None)
        out[e["id"]] = {"id": e["id"], "label": label, "short": short_name(e, inst, prov), "kind": e["kind"], "url": url, "site": SITE.get(next((h for h in OFFICIAL if url and h in url), None))}
    return out

# Friendly site names for tooltips, and fixed short names (with year) for the three judgments cited.
SITE = {"indiacode.nic.in": "India Code", "sci.gov.in": "Supreme Court", "indiankanoon.org": "Indian Kanoon"}
CASE_SHORT = {"Golikari": "Golikari, 1967", "Krishan Murgai": "Krishan Murgai, 1980", "Zaheer Khan": "Zaheer Khan, 2006"}

# Shorten a law or case name so it fits on a small citation tag.
def short_name(e, inst, prov):
    """The text on a citation tag: 'Contract Act s.27', 'Krishan Murgai, 1980'. The full name stays in the tag's tooltip."""
    if e["kind"] == "case":
        return next((v for k, v in CASE_SHORT.items() if k in inst), inst.split(" v ")[0][:28])
    # Regex: strip a leading "Indian ", a trailing year and commas; the inner sub removes " 2019"-style years.
    name = re.sub(r"^Indian |,? \d{4}$|,", "",re.sub(r"\s\d{4}\b", "", inst)).strip()
    for long, short in (("Shops and Commercial Establishments Act", "Shops Act"), ("Digital Personal Data Protection Act", "DPDP Act"),
                        ("Four labour codes: commencement and repeals", "Labour codes in force"), (": commencement", " in force")):
        name = name.replace(long, short)
    # Keep the section short: long provisions are cut at the first comma, and "to" becomes an en dash (14 = tag width limit).
    p = (prov if len(prov) <= 14 else prov.split(",")[0]).replace(" to ", "–").strip()
    return name if e["kind"] == "commencement" or prov in ("general", "not identified") else f"{name} {p}"

# Assemble all data for one saved run and write the single self-contained demo.html.
# RESULT: "17 letters from run test_k1_lite (gemini-3.5-flash-lite)"; 1,226,498 bytes, identical to the shipped Phase3_M8/demo/demo.html (build to a temp file, 2026-11-22)
def build(run_dir, out):
    # Load the bank, the run record and the saved answers (nothing is sent to a model or a server).
    bank, Q =L.load_bank(); rec = json.load(open(run_dir / "run_record.json", encoding="utf-8")); answers = json.load(open(run_dir / "answers.json", encoding="utf-8"))
    links = law_links(); letters = {}
    # For every letter in the run: its answers, its masked units, and one set of cards per party.
    for letter in sorted({a["letter"] for a in answers}):
        mine =[a for a in answers if a["letter"] == letter]; m = mine[0]
        units = L.load_units(letter); byid = {u["id"]: u for u in units}
        parties = {}
        for p in ("employee", "employer"):
            cs = L.cards(mine, Q, p)
            for c in cs:     # the supporting words, split around the quote so the page can highlight them
                c["evidence"] = [{"unit": e["unit_id"], "heading": (byid.get(e["unit_id"]) or {}).get("heading"),
                                  "parts": list(L.split_quote(byid[e["unit_id"]]["text"], e["quote"])) if e["unit_id"] in byid else [e["quote"], None, ""]} for e in c["evidence"]]
            # Attach the law and judgment citation tags that each question's legal basis relies on.
            for c in cs: c["laws"] =[links[i] for i in Q[c["qid"]]["legal"].get("citations", []) if i in links]
            # Both the weighted and the plain score are embedded so the page's checkbox can switch instantly.
            parties[p] = {"cards": cs, "score_w": L.party_score(mine, Q, p, True), "score_u": L.party_score(mine, Q, p, False)}
        letters[letter] = {"employer": m.get("employer"), "template": m.get("template"), "read_mode": m.get("read_mode"), "set": m.get("set"), "parties": parties,
                           "units": [{"id": u["id"], "heading": u["heading"], "text": u["text"]} for u in units]}
    # Top-level payload the page's JavaScript reads; "mock" marks fake output so the page can warn about it.
    data = {"run": rec.get("run_id"), "model": rec.get("model"), "k": rec.get("k"), "temperature": rec.get("temperature"), "mock": rec.get("backend") == "mock",
            "bank": f"{bank['version']} ({bank['bank_hash']})", "letters": letters}
    # Inline the brand logo (as page logo and as a data-URI favicon) so the file needs no other files.
    mark = (L.DEMO.parent / "brand/logo-mark.svg").read_text(encoding="utf-8").strip()
    html = TEMPLATE.replace("__LOGO__", mark.replace(' role="img"', ' aria-hidden="true" focusable="false"')).replace("__FAVICON__", "data:image/svg+xml," + quote(mark))
    # Embed the data as JSON; "</" is escaped so the text can never close the surrounding script tag early.
    html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    Path(out).write_text(html, encoding="utf-8"); return data

# The whole page (HTML, CSS with the brand palette, and JavaScript) as one string; __LOGO__, __FAVICON__ and __DATA__
# are placeholders that build() fills in. It is left untouched here: all page code lives inside this string.
TEMPLATE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ContractSentry: offer letter check</title>
<link rel="icon" type="image/svg+xml" href="__FAVICON__">
<style>
:root{--ink:#18243A;--page:#FFFFFF;--desk:#E6EAF0;--pen:#A4282B;--hl:#FFE38A;--statute:#24548F;--judgment:#6E3B7E;--muted:#5A6577;--rule:#C8D0DB;--pen-soft:#F7E6E6;--note:#FAFBFC;--tag:#EEF1F5;--fine:#2E6B4F;--caution:#8A5A00;--caution-soft:#FFF6DB}
*{box-sizing:border-box}
html{background:var(--desk)}
body{margin:0;font-variant-numeric:lining-nums;color:var(--ink);font:16px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;background:var(--desk)}
.wrap{max-width:1280px;margin:0 auto;padding:20px 24px 48px}
.top{display:flex;flex-wrap:wrap;align-items:center;gap:12px 20px;margin-bottom:18px}
.brand{font:600 15px/1 "Segoe UI",system-ui,sans-serif;color:var(--muted);margin-right:auto}
.brand{display:flex;align-items:center;gap:12px}.brand svg{width:44px;height:44px;flex:none}.brand .name{display:flex;flex-direction:column;gap:3px}.brand b{font:700 22px/1 Cambria,Georgia,serif;color:var(--ink);letter-spacing:-.2px}.brand small{font:400 13px/1.2 "Segoe UI",system-ui,sans-serif;color:var(--muted)}
select,button{font:inherit;color:var(--ink)}
select{padding:7px 10px;border:1px solid var(--rule);border-radius:4px;background:var(--page);max-width:100%}
.toggle{display:inline-flex;border:1px solid var(--rule);border-radius:4px;overflow:hidden;background:var(--page)}
.toggle button{border:0;background:none;padding:7px 14px;cursor:pointer}
.toggle button[aria-pressed="true"]{background:var(--ink);color:#fff}
.check{display:inline-flex;gap:8px;align-items:center;color:var(--muted);font-size:15px}
:focus-visible{outline:3px solid var(--statute);outline-offset:2px}
.verdict{display:grid;grid-template-columns:1fr minmax(220px,320px);gap:12px 32px;align-items:end;margin:6px 0 22px}
.verdict h1{margin:0;font:400 30px/1.25 Cambria,Georgia,"Times New Roman",serif;max-width:32ch}
.verdict h1 strong{font-weight:700}
.meter{font-size:14px;color:var(--muted)}
.meter .bar{height:10px;background:var(--page);border:1px solid var(--rule);border-radius:5px;overflow:hidden;margin:6px 0 4px}
.meter .fill{height:100%;background:var(--pen)}
.meter .num{font:700 22px/1 Cambria,Georgia,serif;color:var(--ink)}
.flag{margin:0 0 16px;padding:9px 14px;border-left:4px solid var(--caution);background:var(--caution-soft);font-size:15px}
.flag.fake{border-color:var(--pen);background:var(--pen-soft)}
.views{display:flex;gap:2px;border-bottom:1px solid var(--rule);margin-bottom:18px}
.views button{border:0;background:none;padding:8px 14px;cursor:pointer;color:var(--muted);border-bottom:2px solid transparent;margin-bottom:-1px}
.views button[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--ink);font-weight:600}
.desk{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:28px;align-items:start}
.paper{position:relative;font-variant-numeric:lining-nums;background:var(--page);box-shadow:0 1px 2px rgba(24,36,58,.12),0 8px 24px rgba(24,36,58,.08);padding:44px 52px;max-height:78vh;overflow:auto;font:17px/1.65 Cambria,Georgia,"Times New Roman",serif}
.paper h2{font:700 15px/1.3 Cambria,Georgia,serif;margin:22px 0 6px;color:var(--ink)}
.paper h2:first-child{margin-top:0}
.u{margin:0 0 10px;max-width:68ch;padding-left:14px;border-left:3px solid transparent}
.u .id{font:12px/1 "Segoe UI",system-ui,sans-serif;color:var(--muted);margin-right:8px;vertical-align:1px}
.cites{margin-left:6px;white-space:normal}
.tag{display:inline-flex;align-items:center;gap:5px;font:500 12px/1 "Segoe UI",system-ui,sans-serif;color:var(--ink);background:var(--tag);border:1px solid var(--rule);border-radius:999px;padding:4px 9px;margin:2px 4px 2px 0;text-decoration:none;vertical-align:2px;white-space:nowrap}
a.tag:hover{background:var(--page);border-color:var(--muted)}
.tag .site{width:14px;height:14px;border-radius:50%;display:inline-grid;place-items:center;font:700 8px/1 "Segoe UI",system-ui,sans-serif;color:var(--page);background:var(--muted)}
.tag.case .site{background:var(--judgment)}.tag.statute .site{background:var(--statute)}
span.tag{color:var(--muted);background:transparent;border-style:dashed}
.u mark{cursor:pointer;background:var(--hl);padding:0 1px;box-decoration-break:clone;-webkit-box-decoration-break:clone}
.u.cited{border-left-color:var(--pen)}
.u.flash{animation:flash 1.4s ease-out}
@keyframes flash{0%{background:var(--pen-soft)}100%{background:transparent}}
.notes{display:flex;flex-direction:column;gap:12px;max-height:78vh;overflow:auto;padding-right:4px}
.notes h3{margin:0 0 2px;font-size:15px;color:var(--muted);font-weight:600}
.note{background:var(--note);border:1px solid var(--rule);border-left:4px solid var(--pen);padding:12px 14px;text-align:left;cursor:pointer;width:100%;font:inherit;color:inherit;border-radius:2px}
.note:hover{background:#fff}
.note .t{display:block;font-weight:600;color:var(--pen);margin-bottom:4px}
.note .m{display:block;font:16px/1.5 Cambria,Georgia,serif}
.note .meta{display:block;font-size:13px;color:var(--muted);margin-top:6px}
.note .laws{display:flex;flex-wrap:wrap;margin-top:8px}
.note.flash{animation:flash 1.4s ease-out}
.note .check-me{display:block;font-size:13px;color:var(--caution);margin-top:4px}
.empty{padding:16px;background:var(--note);border:1px solid var(--rule)}
table{border-collapse:collapse;width:100%;background:var(--page);font-size:15px}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--rule);vertical-align:top}
th{font-weight:600;color:var(--muted)}
td.r{color:var(--pen);font-weight:600}td.s{color:var(--fine)}
.about{background:var(--page);padding:28px 32px;max-width:72ch;font:17px/1.65 Cambria,Georgia,serif}
.about p{margin:0 0 14px}.about .fine{font:14px/1.5 "Segoe UI",system-ui,sans-serif;color:var(--muted)}
@media (max-width:900px){.desk,.verdict{grid-template-columns:1fr}.paper,.notes{max-height:none}.paper{padding:28px 22px}.notes{order:-1}}
h1,h2,.num,.paper,.u,.note,.about{font-variant-numeric:lining-nums}
@media (prefers-reduced-motion:reduce){.u.flash{animation:none;background:var(--pen-soft)}html{scroll-behavior:auto}}
</style></head><body><div class="wrap">
<div class="top">
<div class="brand">__LOGO__<span class="name"><b>ContractSentry</b><small>Offer letter check. Research demo, not legal advice.</small></span></div>
<label for="letter" class="check">Letter</label><select id="letter"></select>
<div class="toggle" role="group" aria-label="Read the letter for"><button type="button" data-p="employee" aria-pressed="true">Employee</button><button type="button" data-p="employer" aria-pressed="false">Employer</button></div>
<label class="check"><input type="checkbox" id="weighted" checked> Weight by importance</label>
</div>
<div id="main"></div>
</div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);let party='employee',view='letter';
const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const MODE={ocr:'scanned copy',digital:'digital copy'};
const WHY={quote_not_found:'the quoted words were not found in the letter',evidence_missing:'no quote was given',no_valid_run:'the reply from the model could not be read',low_agreement:'repeated runs disagreed',some_runs_invalid:'some runs could not be read',value_not_in_quote:'a value is not in the quoted words',value_unparseable:'a value could not be read'};
const why=r=>{const k=r.replace('check_failed:','').split(':')[0];return WHY[k]||k.replace(/_/g,' ')};
const sel=$('#letter');for(const [l,v] of Object.entries(D.letters)){const o=document.createElement('option');o.value=l;o.textContent=`${l}, ${v.employer||'unknown employer'} (${MODE[v.read_mode]||v.read_mode||''})`;sel.append(o)}
if(D.letters.OL04)sel.value='OL04';
sel.onchange=render;$('#weighted').onchange=render;
document.querySelectorAll('.toggle button').forEach(b=>b.onclick=()=>{party=b.dataset.p;document.querySelectorAll('.toggle button').forEach(x=>x.setAttribute('aria-pressed',x===b));render()});
const ICON={'India Code':'IC','Supreme Court':'SC','Indian Kanoon':'IK'};
const law=x=>{const k=x.kind==='case'?'case':'statute';
  return x.url?`<a class="tag ${k}" href="${esc(x.url)}" target="_blank" rel="noopener noreferrer" title="${esc(x.label)}. Opens ${esc(x.site||'the source')} in a new tab." aria-label="${esc(x.label)}, opens ${esc(x.site||'the source')}"><span class="site" aria-hidden="true">${ICON[x.site]||'↗'}</span>${esc(x.short)}</a>`
    :`<span class="tag ${k}" title="${esc(x.label)}. No official link recorded.">${esc(x.short)}</span>`};
function letterHTML(L,risky){
  const marks={},cites={},who={};risky.forEach((c,i)=>{for(const e of c.evidence){if(e.parts&&e.parts[1]&&!marks[e.unit]){marks[e.unit]=e.parts;who[e.unit]=i}(cites[e.unit]=cites[e.unit]||new Map());for(const x of c.laws)cites[e.unit].set(x.id,x)}});
  const cited=new Set(risky.flatMap(c=>c.evidence.map(e=>e.unit)));let head=null,o='';
  for(const u of L.units){if(u.heading!==head){head=u.heading;if(head)o+=`<h2>${esc(head)}</h2>`}
    const p=marks[u.id],cs=cites[u.id]&&cites[u.id].size?`<span class="cites">${[...cites[u.id].values()].map(law).join('')}</span>`:'';
    const txt=p?esc(p[0])+`<mark tabindex="0" data-note="${who[u.id]}" title="Show the note for this clause">`+esc(p[1])+'</mark>'+esc(p[2])+cs:esc(u.text)+cs;
    o+=`<p class="u${cited.has(u.id)?' cited':''}" id="u-${u.id}"><span class="id">${u.id}</span>${txt}</p>`}
  return o}
function noteHTML(c,i){const vals=Object.entries(c.values).map(([k,v])=>`${k.replace(/_/g,' ')} ${v}`).join(', ');
  const where=c.evidence.length?`Unit ${c.evidence.map(e=>e.unit).join(', ')}`:'No quote given';
  return `<div role="button" tabindex="0" class="note" data-i="${i}"><span class="t">${esc(c.title)}</span><span class="m">${esc(c.message||c.option_text)}</span>
  <span class="meta">${where}${vals?'; '+esc(vals):''}. ${c.tier===1?'Most serious tier':'Tier '+c.tier}.</span>${c.laws.length?`<span class="laws">${c.laws.map(law).join('')}</span>`:''}${c.review?`<span class="check-me">A person should check this: ${esc([...new Set(c.review_reasons.map(why))].join('; ')||'the checks did not pass')}.</span>`:''}</div>`}
function render(){
  const L=D.letters[sel.value],P=L.parties[party],cs=P.cards,risky=cs.filter(c=>c.risky),score=$('#weighted').checked?P.score_w:P.score_u,rev=cs.filter(c=>c.review).length;
  let h=`<div class="verdict"><h1>For the ${party}, <strong>${risky.length} of ${cs.length}</strong> questions point to a risk in ${esc(sel.value)}${rev?`, and ${rev} ${rev===1?'answer needs':'answers need'} a person to check`:''}.</h1>
  <div class="meter"><span class="num">${score==null?'n/a':score}</span> of 100 risk score<div class="bar" role="img" aria-label="Risk score ${score} of 100"><div class="fill" style="width:${score||0}%"></div></div>Weighted share of risky answers, scaled by how enforceable each clause is.</div></div>`;
  if(D.mock)h+='<p class="flag fake"><strong>Fake model output.</strong> This run used an offline stand-in for the model to show the interface; the answers mean nothing.</p>';
  else if(L.set==='test')h+='<p class="flag">Provisional: these answers were scored against labels made by model agents, not checked by a lawyer.</p>';
  h+='<div class="views" role="tablist">'+[['letter','Marked-up letter'],['all',`All ${cs.length} questions`],['about','How it works']].map(([k,t])=>`<button type="button" role="tab" data-v="${k}" aria-selected="${k===view}">${t}</button>`).join('')+'</div><div id="view"></div>';
  $('#main').innerHTML=h;document.querySelectorAll('.views button').forEach(b=>b.onclick=()=>{view=b.dataset.v;render()});
  const V=$('#view');
  if(view==='letter'){
    V.innerHTML=`<div class="desk"><article class="paper" aria-label="Masked letter">${letterHTML(L,risky)}</article><aside class="notes" aria-label="Risks for the ${party}"><h3>${risky.length?'Risks for the '+party+', most serious first. Select one to find it in the letter.':''}</h3>${risky.length?risky.map(noteHTML).join(''):`<p class="empty">No question points to a risk for the ${party} in this letter.</p>`}</aside></div>`;
    const go=(el)=>{el.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'nearest'});el.classList.remove('flash');void el.offsetWidth;el.classList.add('flash')};
    V.querySelectorAll('mark[data-note]').forEach(m=>{const f=()=>{const n=V.querySelector(`.note[data-i="${m.dataset.note}"]`);if(n){go(n);n.focus({preventScroll:true})}};m.onclick=f;m.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();f()}}});
    V.querySelectorAll('.note').forEach(b=>b.onkeydown=e=>{if((e.key==='Enter'||e.key===' ')&&e.target===b){e.preventDefault();b.click()}});
    V.querySelectorAll('.note').forEach(b=>b.onclick=(ev)=>{if(ev.target.closest('a'))return;const c=risky[+b.dataset.i],e=c.evidence[0];if(!e)return;const u=document.getElementById('u-'+e.unit);if(!u)return;
      const P=u.closest('.paper'),beh=matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth';if(P.scrollHeight>P.clientHeight)P.scrollTo({top:u.offsetTop-P.clientHeight/3,behavior:beh});else u.scrollIntoView({behavior:beh,block:'center'});u.classList.remove('flash');void u.offsetWidth;u.classList.add('flash')});
  }else if(view==='all'){
    V.innerHTML='<table><thead><tr><th>Question</th><th>Answer in this letter</th><th>Risk</th><th>Check</th></tr></thead><tbody>'+cs.map(c=>`<tr><td>${esc(c.title)}</td><td>${esc(c.option_text)}</td><td class="${c.risky?'r':'s'}">${c.risky?'Risky':'Not risky'}</td><td>${c.review?'Needs a person':''}</td></tr>`).join('')+'</tbody></table>';
  }else{
    V.innerHTML=`<div class="about"><p>A language model reads the whole masked letter and answers each of 31 questions about it, quoting the words its answer rests on. Simple checks test those quotes and values, and send doubtful answers to a person.</p>
    <p>Each question has a weight from a written rule: how severe the clause is, and whether it still binds after the job ends. A legal factor scales each clause by how far Indian law is likely to enforce it.</p>
    <p>The small tags after a highlighted clause are the law and past judgments its question relies on. Select one to open the source text: IC is India Code (official statutes), SC the Supreme Court (official judgments), IK Indian Kanoon (a free case-law database with full judgments). A blue badge marks an Act, a purple one a judgment, and a dashed tag a source with no official link recorded.</p>
    <p>This is not legal advice or a verdict. The questions and their legal notes were drafted and checked by model agents; a person reviewed the legal basis of 8 of the 31. The score is a research measure, tested on 12 letter templates.</p>
    <p class="fine">ContractSentry team: Khushi V, Mehak, Akash and Sairaj Bhise (DATA802, Natural Language Processing and Law).</p>
    <p class="fine">Run ${esc(D.run)}, model ${esc(D.model)}, ${D.k} ${D.k===1?'run':'runs'} per letter at temperature ${D.temperature}, question bank ${esc(D.bank)}. Names, addresses and contact details were removed from every letter before any model saw it.</p></div>`}
}
render();
</script></body></html>"""

# Command line: pick which saved M5 run to embed and where to write the HTML.
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--run", default="test_k1_lite"); ap.add_argument("--out", default=str(L.DEMO / "demo.html")); a = ap.parse_args()
    d = build(L.ROOT / "Phase3_M5/runs" / a.run, a.out); print(f"wrote {a.out}: {len(d['letters'])} letters from run {d['run']} ({d['model']})")
