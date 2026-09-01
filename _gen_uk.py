#!/usr/bin/env python3
"""
Generates /uk/ DVSA theory practice page (single country mode).
Does NOT touch existing dmv/ state pages or any other file.
Reuses the same COMMON_CSS and ad-free quiz pattern as _gen_states.py.
"""
import os, json, html


def prerender_question(question, bilingual=False):
    stem_key = "q_en" if bilingual else "q"
    options_key = "options_en" if bilingual else "options"
    stem = html.escape(str(question[stem_key]))
    options = "".join(
        f'<button class="opt" type="button" disabled>{html.escape(str(option))}</button>'
        for option in question[options_key]
    )
    return f'<div class="q-text" id="q1">1. {stem}</div>', options

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "uk")
os.makedirs(OUT, exist_ok=True)

COUNTRY_GUIDE = r'''<!-- COUNTRY_GUIDE_START -->
<div class="card" style="margin-top:24px;">
    <h2>About the UK Theory Test</h2>
    <p>The UK driving theory test is set by the DVSA and has two parts: multiple-choice questions and a hazard-perception section. Our practice focuses on the multiple-choice portion, covering alertnes, attitude, safety, road signs, and the Highway Code. Practising the question styles builds the habits the real test checks.</p>
    <h2>What the Real Test Covers</h2>
    <ul>
      <li>Alertness and attitude</li>
      <li>Traffic signs and signals</li>
      <li>Rules of the road and road positioning</li>
      <li>Safety margins, hazards, and vulnerable road users</li>
      <li>Vehicle handling, weather, and motorway rules</li>
    </ul>
    <h2>How to Prepare</h2>
    <p>Read the official Highway Code, then drill our questions and review every explanation. The hazard-perception part needs a separate practice tool, but strong theory knowledge is the foundation of both. This site is independent study material and not affiliated with the DVSA.</p>
  </div>


  <div class="card" style="margin-top:18px;">
    <h2>Study Plan That Works</h2>
    <p>Read the Highway Code once end to end, then switch to question drills. After each wrong answer, re-read the relevant rule rather than guessing again. Most learners pass once they can explain why each correct answer is right, not just recognise it.</p>
    <h2>Common Mistakes</h2>
    <ul>
      <li>Confusing a warning sign shape with a regulatory one</li>
      <li>Forgetting stopping distances in the rain</li>
      <li>Misreading "must" versus "should" in a rule</li>
    </ul>
    <p>This site is independent and for practice only. Book the official test through the DVSA or an authorised centre.</p>
  </div>


  <div class="card" style="margin-top:18px;">
    <h2>On Test Day</h2>
    <p>Bring your provisional licence and booking confirmation. Arrive early, read each question fully, and flag any you are unsure of to return later. The multiple-choice section is timed, but most candidates finish with time to spare if they have practised.</p>
  </div>


  <div class="card" style="margin-top:18px;">
    <h2>Keep Practising</h2>
    <p>Consistency beats cramming. Ten minutes of questions a day for a week teaches more than one long night before the exam. Return to this page any time — the practice is free and your progress stays with you.</p>
  </div>


  <div class="card" style="margin-top:18px;">
    <h2>Why Practise With Us</h2>
    <p>Our questions mirror the style and topics of the official exam without copying it. That keeps practice fair and useful, and it means you learn the rule, not a single phrasing. Use it alongside the Highway Code for the best result.</p>
  </div>
<!-- COUNTRY_GUIDE_END -->'''

COMMON_CSS = """
  :root{
    --bg:#f7f9fc; --card:#ffffff; --ink:#1f2933; --muted:#6b7280;
    --accent:#2563eb; --accent-soft:#eff4ff; --good:#16a34a; --good-soft:#ecfdf3;
    --bad:#dc2626; --bad-soft:#fef2f2; --line:#e5e7eb; --explain:#f8fafc;
  }
  html[data-theme="dark"]{
    --bg:#0f1419; --card:#1a2027; --ink:#e6e9ee; --muted:#9aa4b2;
    --accent:#3b82f6; --accent-soft:#16223b; --good:#22c55e; --good-soft:#0f2a1c;
    --bad:#ef4444; --bad-soft:#2a1518; --line:#2a323c; --explain:#141a21;
  }
  *{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;}
  body{background:var(--bg);color:var(--ink);min-height:100vh;line-height:1.5;transition:background .2s,color .2s;}
  body{background-image:radial-gradient(1200px 600px at 50% -10%, var(--accent-soft) 0%, transparent 60%);}
  .wrap{max-width:1100px;margin:0 auto;padding:28px 20px 80px;}
  .topbar{display:flex;justify-content:flex-end;align-items:center;gap:10px;margin-bottom:14px;flex-wrap:wrap;}
  .theme-btn{background:var(--card);border:1px solid var(--line);color:var(--ink);padding:8px 14px;border-radius:10px;cursor:pointer;font-size:.85rem;font-weight:600;transition:.15s;}
  .theme-btn:hover{border-color:var(--accent);}
  header{text-align:center;margin:18px 0 26px;}
  h1{font-size:2.2rem;font-weight:900;letter-spacing:-.03em;}
  h1 .em{color:var(--accent);}
  .sub{color:var(--muted);margin-top:10px;font-size:1.05rem;max-width:780px;margin-left:auto;margin-right:auto;}
  a{color:var(--accent);}
  .breadcrumb{color:var(--muted);font-size:.85rem;margin-bottom:12px;}
  .breadcrumb a{text-decoration:none;}
  .card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:26px;box-shadow:0 8px 30px rgba(0,0,0,.08);margin-bottom:16px;}
  .hidden{display:none!important;}
  .meta{display:flex;justify-content:space-between;align-items:center;color:var(--muted);font-size:.85rem;margin-bottom:16px;}
  .badge{display:inline-block;background:var(--accent-soft);color:var(--accent);padding:5px 12px;border-radius:999px;font-size:.78rem;font-weight:700;}
  .q-text{font-size:1.18rem;font-weight:700;line-height:1.45;margin-bottom:18px;scroll-margin-top:20px;}
  .opt{display:block;width:100%;text-align:left;background:var(--card);border:1.5px solid var(--line);color:var(--ink);padding:15px 18px;border-radius:12px;margin-bottom:12px;cursor:pointer;font-size:1.02rem;transition:.12s;}
  .opt:hover{border-color:var(--accent);background:var(--accent-soft);}
  .opt.sel{border-color:var(--accent);background:var(--accent-soft);font-weight:700;}
  .opt.correct{border-color:var(--good);background:var(--good-soft);color:var(--good);font-weight:700;}
  .opt.wrong{border-color:var(--bad);background:var(--bad-soft);color:var(--bad);font-weight:700;}
  .opt:disabled{cursor:default;}
  .explain{background:var(--explain);border:1px solid var(--line);border-left:3px solid var(--accent);border-radius:8px;padding:12px 14px;margin-top:14px;font-size:.9rem;color:var(--muted);line-height:1.5;}
  .nav{display:flex;justify-content:space-between;gap:12px;margin-top:20px;}
  .act{background:var(--accent);color:#fff;border:none;padding:13px 24px;border-radius:12px;font-size:1rem;font-weight:700;cursor:pointer;transition:.12s;}
  .act:hover{filter:brightness(.92);}
  .act.ghost{background:var(--card);color:var(--ink);border:1.5px solid var(--line);}
  .act:disabled{opacity:.4;cursor:not-allowed;}
  .result{text-align:center;padding:8px 0;}
  .score{font-size:3.4rem;font-weight:900;letter-spacing:-.04em;margin:10px 0;}
  .verdict{color:var(--muted);font-size:1.02rem;margin-bottom:20px;}
  .foot{color:var(--muted);font-size:.78rem;margin-top:10px;line-height:1.6;text-align:center;}
  .src{font-size:.76rem;color:var(--muted);margin-top:22px;text-align:center;line-height:1.6;border-top:1px solid var(--line);padding-top:16px;}
"""

def page_html(data):
    st = data
    first_question_html, first_options_html = prerender_question(st["questions"][0])
    full = "United Kingdom (DVSA Theory)"
    nq = len(st["questions"])
    title = f"UK Driving Theory Practice Test — Free DVSA Style Prep | DriveReady Hub"
    desc = f"Free UK (DVSA) driving theory practice test with {nq} questions covering road signs, safety, and the Highway Code. Study and check answers — 100% free."
    canonical = "https://drivereadyhub.com/uk/"
    ld = {"@context":"https://schema.org","@type":"WebPage","name":title,"url":canonical,
          "about":{"@type":"Thing","name":"UK driving theory test"},
          "publisher":{"@type":"Organization","name":"DriveReady Hub","url":"https://drivereadyhub.com"}}

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex,follow">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canonical}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/favicon.svg">
<meta property="og:type" content="website">
<meta property="og:site_name" content="DriveReady Hub">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="https://drivereadyhub.com/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:url" content="{canonical}">
<meta name="twitter:image" content="https://drivereadyhub.com/og-image.png">
<script type="application/ld+json">{json.dumps(ld,ensure_ascii=False)}</script>
<style>{COMMON_CSS}</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <button class="theme-btn" id="themeBtn">🌙 Dark</button>
  </div>

  <div class="breadcrumb"><a href="/">Home</a> &middot; <strong>UK Driving Theory</strong></div>
  <header>
    <h1>UK <span class="em">Theory Practice</span></h1>
    <p class="sub">Free DVSA-style driving theory test — {nq} questions covering road signs, safety margins, and the Highway Code.</p>
  </header>

  <div id="quiz">
    <div class="card">
      <div class="meta">
        <span class="badge" id="stateBadge">{full}</span>
        <span id="qProg">1 / {nq}</span>
      </div>
      <div id="qHolder">{first_question_html}</div>
      <div id="opts">{first_options_html}</div>
      <div class="nav">
        <button class="act ghost" id="prevBtn">← Back</button>
        <button class="act" id="nextBtn">Next →</button>
      </div>
    </div>
    <p class="foot" id="qCount"></p>
  </div>

  <div id="done" class="hidden" hidden>
    <div class="card result">
      <span class="badge" id="doneBadge"></span>
      <h2 style="margin-top:10px;">Exam Complete</h2>
      <div class="score" id="score"></div>
      <p class="verdict" id="verdict"></p>
      <button class="act" id="retryBtn">Restart This Test</button>
      <button class="act ghost" id="homeBtn" style="margin-left:8px;">← All Tests</button>
    </div>
  </div>

  <p class="foot src">Questions are DVSA-theory-style practice material (public domain style). Informational only, not affiliated with DVSA or any government agency.</p>

{COUNTRY_GUIDE}

  <div style="text-align:center;color:var(--muted);font-size:.76rem;margin-top:30px;padding-top:18px;border-top:1px solid var(--line);line-height:1.7;">
    <a href="/" style="color:var(--muted);text-decoration:none;">Home</a>
    <span style="margin:0 8px;">·</span>
    <a href="/pages/question-methodology" style="color:var(--muted);text-decoration:none;">FAQ</a>
    <span style="margin:0 8px;">·</span>
    <a href="/pages/about" style="color:var(--muted);text-decoration:none;">About</a>
    <span style="margin:0 8px;">·</span>
    <a href="/pages/privacy-policy" style="color:var(--muted);text-decoration:none;">Privacy Policy</a>
    <span style="margin:0 8px;">·</span>
    <a href="/pages/contact" style="color:var(--muted);text-decoration:none;">Contact</a>
    <br>
    DriveReady Hub — Informational only. Not affiliated with any DMV or government agency.
  </div>
</div>

<script>
const STATE_KEY = "uk";
const STATE_DATA = {json.dumps(st)};
</script>
<script>
/* Quiz logic (scoped to UK) */
const QS = STATE_DATA.questions;
let idx=0, picks=new Array(QS.length).fill(-1), answered=new Array(QS.length).fill(false);
const quiz=document.getElementById('quiz');
const done=document.getElementById('done');
function render(){{
  const q=QS[idx];
  document.getElementById('qProg').textContent=`${{idx+1}} / ${{QS.length}}`;
  document.getElementById('qCount').textContent=`Question ${{idx+1}} of ${{QS.length}}`;
  let holder=document.getElementById('qHolder');
  holder.innerHTML=`<div class="q-text" id="q${{idx+1}}">${{idx+1}}. ${{q.q}}</div>`;
  const opts=document.getElementById('opts');
  opts.innerHTML='';
  q.options.forEach((opt,i)=>{{
    const b=document.createElement('button');
    b.className='opt'; b.textContent=opt;
    if(picks[idx]===i) b.classList.add('sel');
    if(answered[idx]){{
      if(i===q.answer) b.classList.add('correct');
      else if(i===picks[idx]) b.classList.add('wrong');
      b.disabled=true;
    }}
    b.onclick=()=>choose(i);
    opts.appendChild(b);
  }});
  if(answered[idx] && q.explanation){{
    const ex=document.createElement('div'); ex.className='explain'; ex.innerHTML='💡 '+q.explanation; opts.appendChild(ex);
  }}
  document.getElementById('prevBtn').disabled = idx===0;
  document.getElementById('nextBtn').textContent = (idx===QS.length-1)?'Finish ✓':'Next →';
}}
function choose(i){{ if(answered[idx]) return; picks[idx]=i; answered[idx]=true; render(); }}
document.getElementById('nextBtn').onclick=()=>{{
  if(!answered[idx]){{alert('Please select an answer.');return;}}
  if(idx<QS.length-1){{idx++;render();}} else finish();
}};
document.getElementById('prevBtn').onclick=()=>{{ if(idx>0){{idx--;render();}} }};
function finish(){{
  let correct=0; QS.forEach((q,i)=>{{ if(picks[i]===q.answer) correct++; }});
  const total=QS.length; const pct=Math.round(correct/total*100);
  quiz.classList.add('hidden'); done.hidden=false; done.classList.remove('hidden');
  document.getElementById('doneBadge').textContent=STATE_DATA.name;
  document.getElementById('score').textContent=`${{correct}} / ${{total}}`;
  document.getElementById('verdict').textContent = pct>=80 ? `${{pct}}% correct. You're in the passing range — nice work!` : `${{pct}}% correct. Keep studying the Highway Code and try again.`;
}}
document.getElementById('retryBtn').onclick=()=>{{ idx=0; picks=new Array(QS.length).fill(-1); answered=new Array(QS.length).fill(false); done.hidden=true; done.classList.add('hidden'); quiz.classList.remove('hidden'); render(); }};
document.getElementById('homeBtn').onclick=()=>{{ window.location.href='/'; }};
render();
</script>
<script>
/* Theme toggle */
const themeBtn=document.getElementById('themeBtn');
function applyTheme(t){{document.documentElement.setAttribute('data-theme',t); themeBtn.textContent = t==='dark' ? '☀️ Light' : '🌙 Dark'; try{{localStorage.setItem('dmvTheme',t);}}catch(e){{}} }}
let savedTheme='light'; try{{savedTheme=localStorage.getItem('dmvTheme')||'light';}}catch(e){{}} applyTheme(savedTheme);
themeBtn.onclick=()=>applyTheme(document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark');
</script>
</body>
</html>'''

if __name__ == "__main__":
    import importlib.util
    spec = importlib.util.spec_from_file_location("ukdata", os.path.join(ROOT, "_uk_data.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with open(os.path.join(OUT, "index.html"), "w") as f:
        f.write(page_html(mod.UK))
    print("wrote uk/index.html with", len(mod.UK["questions"]), "questions")
