"""
STEP 8: the user interface.  Run:  streamlit run app.py
"""
import re
import streamlit as st
from rag import check_gift, llm_configured

st.set_page_config(page_title="SafeSleigh – Gift Safety Checker", page_icon="🎅", layout="wide")

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* base */
.stApp {
    background: radial-gradient(ellipse at 25% 0%, #0e2b16 0%, #060d07 55%, #040b05 100%) !important;
    color: #f0e8d0;
}
html, body, [class*="css"] { font-family: 'Georgia', 'Times New Roman', serif; }

/* sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #020c04 0%, #061008 100%) !important;
    border-right: 1px solid rgba(255,209,102,.1) !important;
}
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label { color: #c8ba98 !important; }

/* headings */
h1,h2,h3 { color: #ffd166 !important; }

/* inputs */
.stTextInput input, .stTextArea textarea {
    background: rgba(255,255,255,.055) !important;
    color: #f0e8d0 !important;
    border: 1px solid rgba(255,209,102,.22) !important;
    border-radius: 10px !important;
}
.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: rgba(255,209,102,.55) !important;
    box-shadow: 0 0 0 2px rgba(255,209,102,.12) !important;
}
div[data-testid="stTextInputRootElement"] label,
div[data-testid="stTextAreaRootElement"] label { color: #b0a888 !important; font-size:.88rem !important; }

/* tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 6px; border-bottom: 1px solid rgba(255,209,102,.18);
}
.stTabs [data-baseweb="tab"] {
    color: #b0a080 !important; background: rgba(255,255,255,.04) !important;
    border-radius: 10px 10px 0 0 !important; padding: 10px 26px !important;
    font-size: .97rem; font-weight: 600;
}
.stTabs [aria-selected="true"] {
    color: #ffd166 !important; background: rgba(255,209,102,.09) !important;
    border-bottom: 2px solid #ffd166 !important;
}

/* buttons */
.stButton > button {
    background: linear-gradient(135deg,#8b1010 0%,#6e0808 100%) !important;
    color: #fff !important; border: 1px solid rgba(255,100,100,.3) !important;
    border-radius: 10px !important; font-weight: 700 !important;
    padding: 11px 34px !important; font-size: .97rem !important;
    letter-spacing: .05em !important;
    box-shadow: 0 4px 18px rgba(130,10,10,.45) !important;
    transition: transform .15s, box-shadow .15s !important;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 7px 24px rgba(160,15,15,.55) !important;
}

/* expanders */
.stExpander {
    background: rgba(255,255,255,.03) !important;
    border: 1px solid rgba(255,209,102,.13) !important;
    border-radius: 13px !important;
}

/* progress */
.stProgress > div > div > div { background: #b31c1c !important; }

/* lights bar (fixed top) */
.lights-bar {
    position:fixed; top:0; left:0; right:0; z-index:9999;
    height:36px; pointer-events:none;
}
.lw {
    position:absolute; top:8px; left:0; right:0; height:2px;
    background: linear-gradient(90deg,transparent,rgba(55,55,55,.8) 4%,rgba(55,55,55,.8) 96%,transparent);
}
.lb {
    position:absolute; top:7px;
    width:11px; height:16px; border-radius:50% 50% 42% 42%;
    background: var(--c);
    box-shadow: 0 0 7px 3px var(--c), 0 0 16px 5px var(--g);
    animation: twkl var(--spd,1.5s) var(--d,0s) infinite alternate ease-in-out;
}
.lb::after {
    content:''; position:absolute; top:-5px; left:3px;
    width:5px; height:5px; background:#484848; border-radius:2px 2px 0 0;
}
@keyframes twkl {
    0%   { opacity:1;   filter:brightness(1.3); }
    40%  { opacity:.2;  filter:brightness(.5); }
    100% { opacity:1;   filter:brightness(1.6); }
}

/* verdict cards */
.vcard {
    border-radius:16px; padding:22px 26px; margin-bottom:20px;
    position:relative; overflow:hidden;
}
.vcard::after {
    content:''; position:absolute; top:-30px; right:-30px;
    width:120px; height:120px; border-radius:50%;
    background:rgba(255,255,255,.04); pointer-events:none;
}
.vc-red    { background:linear-gradient(140deg,#3d0a0a,#5e1212); border:1px solid rgba(192,57,43,.7); box-shadow:0 8px 32px rgba(180,30,30,.35); }
.vc-yellow { background:linear-gradient(140deg,#2e1e00,#4a3200); border:1px solid rgba(212,160,23,.6); box-shadow:0 8px 32px rgba(200,140,10,.25); }
.vc-green  { background:linear-gradient(140deg,#071e0a,#0d3214); border:1px solid rgba(39,174,96,.55); box-shadow:0 8px 32px rgba(30,150,70,.2); }
.vc-icon   { font-size:2.8rem; line-height:1; margin-bottom:6px; }
.vc-label  { font-size:1.25rem; font-weight:900; letter-spacing:.1em; text-transform:uppercase; margin-bottom:14px; }
.vc-red    .vc-label { color:#ff7070; }
.vc-yellow .vc-label { color:#ffd166; }
.vc-green  .vc-label { color:#55d68a; }
.vc-body   { font-size:.94rem; line-height:1.8; color:#e8dfc8; }
.vc-body strong { color:#ffd166; }

/* recall cards */
.rc {
    background:rgba(255,255,255,.042); border:1px solid rgba(255,255,255,.07);
    border-radius:14px; padding:16px 18px; margin-bottom:10px;
    transition: border-color .2s, background .2s;
}
.rc:hover { border-color:rgba(255,209,102,.3); background:rgba(255,255,255,.068); }
.rc-num   { display:inline-block; background:rgba(255,209,102,.13); color:#ffd166; font-weight:800; border-radius:6px; padding:1px 9px; font-size:.8rem; margin-bottom:8px; }
.rc-title { font-size:.93rem; font-weight:700; color:#fdf6e3; margin-bottom:5px; line-height:1.45; }
.rc-meta  { font-size:.79rem; color:#8a8070; margin-bottom:8px; }
.rc-haz   { font-size:.86rem; color:#f0cba0; margin-bottom:5px; line-height:1.6; }
.rc-rem   { font-size:.86rem; color:#9ed4a2; margin-bottom:10px; line-height:1.6; }
.rc a     { color:#ff9eb5; font-size:.85rem; text-decoration:none; }
.rc a:hover { text-decoration:underline; }

/* sidebar tree */
.tree-star { text-align:center; font-size:2rem; color:#ffd700; line-height:1;
    text-shadow:0 0 10px #ffd700,0 0 24px #ffaa00,0 0 40px #ff8800;
    animation:starPulse 2.5s infinite alternate; }
@keyframes starPulse{0%{text-shadow:0 0 10px #ffd700,0 0 20px #ffaa00;}100%{text-shadow:0 0 16px #ffd700,0 0 36px #ffaa00,0 0 55px #ff6600;}}
.tlayer { margin:0 auto 2px; border-radius:3px; position:relative; }
.orn {
    position:absolute; border-radius:50%;
    background:var(--c); box-shadow:0 0 5px 2px var(--c);
    animation:ornT var(--s,2s) var(--d,0s) infinite alternate;
}
@keyframes ornT { 0%{opacity:1;transform:scale(1)} 55%{opacity:.25;transform:scale(.75)} 100%{opacity:1;transform:scale(1)} }
.tree-trunk { width:16px; height:24px; background:linear-gradient(135deg,#7a4030,#4a2015); margin:2px auto 6px; border-radius:3px; }
.tree-gifts { text-align:center; font-size:1.2rem; letter-spacing:5px; }

/* garland header dots */
.gdot {
    display:inline-block; width:8px; height:8px; border-radius:50%;
    margin:0 3px; vertical-align:middle;
    animation:gd var(--s,2s) var(--d,0s) infinite alternate;
}
@keyframes gd{0%{opacity:1}55%{opacity:.2}100%{opacity:1}}

/* snow */
.snow {
    position:fixed; top:-20px; pointer-events:none; z-index:9997;
    animation:sf linear infinite; opacity:0; user-select:none;
}
@keyframes sf {
    0%  { transform:translateY(0) rotate(0deg);   opacity:0; }
    6%  { opacity:.85; }
    93% { opacity:.55; }
    100%{ transform:translateY(110vh) rotate(420deg); opacity:0; }
}
</style>
""", unsafe_allow_html=True)

# ── LIGHTS (fixed top) ────────────────────────────────────────────────────────
_LC = [
    ("#ff3030","#ff7070"), ("#22dd44","#66ff88"), ("#ffee22","#ffff88"),
    ("#2299ff","#66ccff"), ("#ff8800","#ffcc66"), ("#cc33ff","#ee99ff"),
]
_bulbs = "".join(
    f'<span class="lb" style="left:{1.8+i*3.1:.1f}%;'
    f'--c:{_LC[i%6][0]};--g:{_LC[i%6][1]};'
    f'--spd:{1.1+(i%5)*.25:.2f}s;--d:{(i*.21):.2f}s"></span>'
    for i in range(31)
)
st.markdown(f'<div class="lights-bar"><div class="lw"></div>{_bulbs}</div>',
            unsafe_allow_html=True)

# ── SNOW ──────────────────────────────────────────────────────────────────────
st.markdown("".join(
    f'<span class="snow" style="left:{(i*41+7)%100}%;font-size:{8+i%9}px;'
    f'animation-duration:{9+i%10}s;animation-delay:{-(i%13)}s">{"❄✦❅✧❋"[i%5]}</span>'
    for i in range(38)
), unsafe_allow_html=True)

# ── HEADER ────────────────────────────────────────────────────────────────────
_gdots = "".join(
    f'<span class="gdot" style="background:{_LC[i%6][0]};--s:{1.3+(i*.28):.2f}s;--d:{i*.18:.2f}s"></span>'
    for i in range(14)
)
st.markdown(f"""
<div style="text-align:center;padding:28px 0 10px">
  <div style="margin-bottom:8px">{_gdots}</div>
  <div style="font-size:3.4rem;line-height:1;filter:drop-shadow(0 0 18px rgba(255,80,80,.5))">🎅</div>
  <h1 style="font-size:2.8rem;margin:6px 0 4px;letter-spacing:.04em;
      text-shadow:0 0 20px rgba(255,209,102,.4)">SafeSleigh</h1>
  <p style="color:#9a8f70;font-size:1rem;margin:0;font-style:italic">
    Check holiday gifts against official U.S. CPSC recall records —
    before they go under the tree.
  </p>
  <div style="margin-top:10px">{_gdots}</div>
</div>
<hr style="border:none;border-top:1px solid rgba(255,209,102,.15);margin:8px 0 20px">
""", unsafe_allow_html=True)

if not llm_configured():
    st.warning("No LLM configured. Add GROQ_API_KEY to .env to enable AI verdicts.")

# ── SIDEBAR ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
<div style="display:flex;justify-content:center;padding:14px 0 8px">
<svg viewBox="0 0 160 200" width="150" height="188" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <style>
      .orn{animation:og var(--s,1.8s) var(--d,0s) infinite alternate ease-in-out;}
      @keyframes og{0%{opacity:1;transform:scale(1)}50%{opacity:.2;transform:scale(.75)}100%{opacity:1;transform:scale(1.1)}}
      .star{animation:sg 2.5s infinite alternate;}
      @keyframes sg{0%{filter:drop-shadow(0 0 5px #ffd700) drop-shadow(0 0 10px #ff8800);}
                   100%{filter:drop-shadow(0 0 10px #ffd700) drop-shadow(0 0 22px #ffaa00);}}
    </style>
  </defs>
  <!-- star -->
  <text class="star" x="80" y="22" text-anchor="middle" font-size="24" fill="#ffd700">★</text>
  <!-- tree layers (triangles) -->
  <polygon points="80,18 57,56 103,56"   fill="#1d8c33"/>
  <polygon points="80,42 48,84 112,84"   fill="#14742a"/>
  <polygon points="80,66 38,114 122,114" fill="#1d8c33"/>
  <polygon points="80,90 26,146 134,146" fill="#14742a"/>
  <!-- trunk -->
  <rect x="68" y="146" width="24" height="28" fill="#7a4028" rx="4"/>
  <!-- ornaments layer 1 -->
  <circle class="orn" cx="66" cy="47" r="5.5" fill="#ff3333" style="--s:1.4s;--d:0s"/>
  <circle class="orn" cx="94" cy="47" r="5.5" fill="#3399ff" style="--s:1.8s;--d:.55s"/>
  <!-- ornaments layer 2 -->
  <circle class="orn" cx="57" cy="72" r="5.5" fill="#ffee22" style="--s:1.6s;--d:.3s"/>
  <circle class="orn" cx="80" cy="74" r="5.5" fill="#ff9922" style="--s:2s;--d:.85s"/>
  <circle class="orn" cx="103" cy="72" r="5.5" fill="#cc33ff" style="--s:1.5s;--d:1.1s"/>
  <!-- ornaments layer 3 -->
  <circle class="orn" cx="49" cy="100" r="5.5" fill="#ff3333" style="--s:1.9s;--d:.2s"/>
  <circle class="orn" cx="80" cy="103" r="5.5" fill="#22dd55" style="--s:1.7s;--d:.65s"/>
  <circle class="orn" cx="111" cy="100" r="5.5" fill="#3399ff" style="--s:2.1s;--d:1s"/>
  <!-- ornaments layer 4 -->
  <circle class="orn" cx="43" cy="128" r="5.5" fill="#ffee22" style="--s:1.5s;--d:.4s"/>
  <circle class="orn" cx="68" cy="132" r="5.5" fill="#ff3333" style="--s:1.8s;--d:.9s"/>
  <circle class="orn" cx="92" cy="132" r="5.5" fill="#cc33ff" style="--s:2.2s;--d:.15s"/>
  <circle class="orn" cx="117" cy="128" r="5.5" fill="#ff9922" style="--s:1.6s;--d:1.3s"/>
  <!-- gifts -->
  <text x="80" y="192" text-anchor="middle" font-size="16">🎁🎁🎁</text>
</svg>
</div>
<hr style="border:none;border-top:1px solid rgba(255,209,102,.1);margin:4px 0 12px">
""", unsafe_allow_html=True)

    st.markdown("### ⚙️ Settings")
    k = st.slider("Recalls to retrieve", 3, 10, 6)
    recent = st.checkbox("Only recalls from 2020 onward", value=False)
    min_year = 2020 if recent else None

    st.markdown("""
---
**🎄 Verdict key**

🔴 Confirmed recalled product
🟡 Similar — check carefully
🟢 No matching recall found

---
**How it works**
1. Gift → hybrid search
2. CPSC records → LLM prompt
3. Cited safety verdict
""")
    st.caption("Data: U.S. CPSC · saferproducts.gov")


# ── HELPERS ───────────────────────────────────────────────────────────────────
_VLABELS = {"🔴": ("RECALLED PRODUCT MATCH", "vc-red"),
            "🟡": ("CHECK CAREFULLY",         "vc-yellow"),
            "🟢": ("NO RECALL FOUND",          "vc-green")}

def render_verdict(answer: str):
    emoji = next((e for e in ("🔴","🟡","🟢") if e in answer), "🟡")
    label, cls = _VLABELS[emoji]
    body = re.sub(r"\*\*Verdict:\*\*.*?\n", "", answer, count=1).strip()
    body_html = (
        body.replace("**Why:**",         "<strong>Why:</strong>")
            .replace("**What to do:**",  "<strong>What to do:</strong>")
            .replace("**General tip:**", "<strong>🎁 General tip:</strong>")
            .replace("\n- ", "<br>• ")
            .replace("\n1.", "<br>1.")
            .replace("\n2.", "<br>2.")
            .replace("\n3.", "<br>3.")
            .replace("\n4.", "<br>4.")
            .replace("\n",   "<br>")
    )
    st.markdown(
        f'<div class="vcard {cls}">'
        f'  <div class="vc-icon">{emoji}</div>'
        f'  <div class="vc-label">{label}</div>'
        f'  <div class="vc-body">{body_html}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def show_sources(sources):
    st.markdown('<p style="color:#ffd166;font-weight:700;margin:18px 0 10px;font-size:1rem">'
                '📚 Recall records used as evidence</p>', unsafe_allow_html=True)
    for i, h in enumerate(sources, 1):
        m = h["meta"]
        img_html = (
            f'<img src="{m["image"]}" width="82" '
            f'style="float:right;border-radius:9px;margin:0 0 8px 14px;opacity:.9">'
            if m.get("image") else ""
        )
        hazard = (m.get("hazard") or "")[:260]
        remedy = m.get("remedy") or ""
        st.markdown(
            f'<div class="rc">{img_html}'
            f'<span class="rc-num">[{i}]</span>'
            f'<div class="rc-title">{m["title"]}</div>'
            f'<div class="rc-meta">📅 {m["date"]} &nbsp;·&nbsp; Recall # {m["recall_number"]}</div>'
            + (f'<div class="rc-haz">⚠️ {hazard}</div>' if hazard else "")
            + (f'<div class="rc-rem">🛠 {remedy}</div>'  if remedy else "")
            + f'<a href="{m["url"]}" target="_blank">Official CPSC notice →</a>'
            f'<div style="clear:both"></div></div>',
            unsafe_allow_html=True,
        )


# ── TABS ──────────────────────────────────────────────────────────────────────
tab1, tab2 = st.tabs(["🎁  Check one gift", "📜  Scan my whole list"])

with tab1:
    c1, c2 = st.columns([3, 1])
    gift = c1.text_input("Describe the gift",
        placeholder="e.g. Goody King magnetic building cubes, or HALO weighted sleepsack")
    age  = c2.text_input("Recipient age", placeholder="e.g. 3 years")

    if st.button("🔍  Check it twice", type="primary") and gift.strip():
        with st.spinner("🎄 Santa's elves are checking the recall list…"):
            result = check_gift(gift, age, k=k, min_year=min_year)
        if result["answer"]:
            render_verdict(result["answer"])
        show_sources(result["sources"])

with tab2:
    st.markdown('<p style="color:#a09070;font-size:.9rem">One gift per line. '
                'Optionally append the age after a <code>|</code>.</p>',
                unsafe_allow_html=True)
    lst = st.text_area("Gift list", height=160,
        placeholder="Weighted baby sleep sack | 6 months\nLED string lights\nKids electric scooter | 9")
    if st.button("🛷  Scan the whole list", type="primary") and lst.strip():
        lines = [l for l in lst.splitlines() if l.strip()]
        bar = st.progress(0.0)
        for n, line in enumerate(lines, 1):
            g, _, a = line.partition("|")
            result = check_gift(g.strip(), a.strip(), k=4, min_year=min_year)
            emoji  = next((e for e in ("🔴","🟡","🟢") if e in (result["answer"] or "")), "🟡")
            with st.expander(
                f"{emoji}  {g.strip()}" + (f"  (age {a.strip()})" if a.strip() else ""),
                expanded=True,
            ):
                if result["answer"]:
                    render_verdict(result["answer"])
                show_sources(result["sources"][:3])
            bar.progress(n / len(lines))

# ── FOOTER ────────────────────────────────────────────────────────────────────
st.markdown("""
<hr style="border:none;border-top:1px solid rgba(255,209,102,.1);margin-top:40px">
<p style="text-align:center;color:#6a6050;font-size:.82rem;padding-bottom:10px">
  Data: U.S. Consumer Product Safety Commission (saferproducts.gov) ·
  SafeSleigh is an information tool, not an official safety authority —
  always confirm on <a href="https://www.cpsc.gov" target="_blank"
  style="color:#ff9eb5">cpsc.gov</a>
</p>""", unsafe_allow_html=True)
