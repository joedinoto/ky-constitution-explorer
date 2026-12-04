#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Dec  4 16:41:58 2026

@author: linuxlaptop
"""

import os
import re
import json
import pandas as pd
import matplotlib.pyplot as plt

try:
    import networkx as nx
    HAS_NX = True
except ImportError:
    HAS_NX = False

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Constitution"
CSV_DIR = os.path.join(BASE_DIR, "output_csv")
PNG_DIR = os.path.join(BASE_DIR, "output_png")
HTML_DIR = os.path.join(BASE_DIR, "output_html")
for d in (PNG_DIR, HTML_DIR):
    os.makedirs(d, exist_ok=True)

SEC_CSV = os.path.join(CSV_DIR, "ky_constitution_sections.csv")
df = pd.read_csv(SEC_CSV).fillna("")

# Map canonical section number ('1', '26A', '170') -> row info
num_to_sec = {}
for _, r in df.iterrows():
    m = re.match(r"^Section\s+([0-9]+[A-Z]?)$", str(r["section_id"]).strip(), flags=re.IGNORECASE)
    if m:
        num_to_sec[m.group(1).upper()] = {
            "section_id": str(r["section_id"]).strip(),
            "section_title": str(r["section_title"]).strip(),
            "major_category": str(r["major_category"]).strip(),
            "is_repealed": bool(r["is_repealed"]),
            "anchor": re.sub(r"[^a-zA-Z0-9]+", "-", str(r["section_id"]).lower()).strip("-"),
        }

# 1. Extract all internal cross-references (including 'Sections 213, 214, 215, or 216' and 'Sections 109 to 124')
edges = []
for _, r in df.iterrows():
    src_id = str(r["section_id"]).strip()
    m_src = re.match(r"^Section\s+([0-9]+[A-Z]?)$", src_id, flags=re.IGNORECASE)
    if not m_src or bool(r["is_repealed"]):
        continue
    src_num = m_src.group(1).upper()
    text = str(r["body_text"])

    cited_nums = set()

    # Match 'Section(s) 213, 214, 215, or 216'
    for m_grp in re.finditer(r"\bSections?\s+([0-9]+[A-Z]?(?:\s*(?:,|and|or|to|through|-)\s*[0-9]+[A-Z]?)*)", text, flags=re.IGNORECASE):
        span = m_grp.group(1)
        # Check for numeric ranges like '125 to 139' or '109 through 124'
        for m_rng in re.finditer(r"\b(\d+)\s*(?:to|through|-)\s*(\d+)\b", span, flags=re.IGNORECASE):
            a, b = int(m_rng.group(1)), int(m_rng.group(2))
            if 1 <= a <= b <= 263 and (b - a) <= 30:
                for k in range(a, b + 1):
                    if str(k) in num_to_sec:
                        cited_nums.add(str(k))
        # Individual section numbers inside the matched list
        for tok in re.findall(r"\b([0-9]+[A-Z]?)\b", span, flags=re.IGNORECASE):
            t_up = tok.upper()
            if t_up in num_to_sec:
                cited_nums.add(t_up)

    # Exclude self-loops
    cited_nums.discard(src_num)

    for tgt_num in sorted(cited_nums, key=lambda x: (int(re.match(r"\d+", x).group(0)), x)):
        edges.append({
            "source_num": src_num,
            "source_id": src_id,
            "source_dept": num_to_sec[src_num]["major_category"],
            "target_num": tgt_num,
            "target_id": num_to_sec[tgt_num]["section_id"],
            "target_dept": num_to_sec[tgt_num]["major_category"],
            "target_repealed": num_to_sec[tgt_num]["is_repealed"],
        })

df_edges = pd.DataFrame(edges)
edges_csv = os.path.join(CSV_DIR, "ky_citation_edges.csv")
df_edges.to_csv(edges_csv, index=False)

# 2. Measure Legal Mandate / Prohibition / Rights Tone per active section
PROHIBITIVE_RE = re.compile(
    r"\b(?:shall not|shall never|no [a-z]+ shall|prohibited|forbidden|void|forfeiture|impeachment|guilty|felony|penalt(?:y|ies)|restricted|denied)\b",
    flags=re.IGNORECASE,
)
MANDATE_RE = re.compile(r"\b(?:shall|must|required)\b", flags=re.IGNORECASE)
RIGHTS_PERM_RE = re.compile(r"\b(?:may|right|rights|entitled|free|freedom|liberty|equal|privilege)\b", flags=re.IGNORECASE)

nlp_rows = []
for _, r in df.iterrows():
    txt = str(r["body_text"])
    words = re.findall(r"\b[a-zA-Z0-9'-]+\b", txt)
    wc = len(words)
    prohib_cnt = len(PROHIBITIVE_RE.findall(txt))
    mand_cnt = len(MANDATE_RE.findall(txt))
    rights_cnt = len(RIGHTS_PERM_RE.findall(txt))
    # Net directive balance: positive = rights/permissive framing, negative = prohibitive/restrictive framing
    tone_score = round(((rights_cnt - prohib_cnt) / wc * 100.0), 2) if wc > 0 else 0.0

    sec_id = str(r["section_id"]).strip()
    in_deg = int((df_edges["target_id"] == sec_id).sum()) if not df_edges.empty else 0
    out_deg = int((df_edges["source_id"] == sec_id).sum()) if not df_edges.empty else 0

    nlp_rows.append({
        "index_order": int(r["index_order"]),
        "major_category": str(r["major_category"]),
        "section_id": sec_id,
        "section_title": str(r["section_title"]),
        "is_repealed": bool(r["is_repealed"]),
        "word_count": wc,
        "cited_by_count": in_deg,
        "cites_others_count": out_deg,
        "mandate_terms": mand_cnt,
        "prohibitive_terms": prohib_cnt,
        "rights_permissive_terms": rights_cnt,
        "net_tone_per_100w": tone_score,
    })

df_nlp = pd.DataFrame(nlp_rows)
nlp_csv = os.path.join(CSV_DIR, "ky_section_nlp_profile.csv")
df_nlp.to_csv(nlp_csv, index=False)

print("=== Kentucky Constitution Self-Reference Citation Network ===")
print(f"Total directed cross-references: {len(df_edges)}")
print(f"Citing sections (out-degree > 0): {df_edges['source_id'].nunique()}")
print(f"Cited sections  (in-degree > 0):  {df_edges['target_id'].nunique()}")

print("\n=== Top 10 Most-Cited Hub Sections (Highest In-Degree) ===")
top_cited = df_nlp[df_nlp["cited_by_count"] > 0].sort_values(["cited_by_count", "index_order"], ascending=[False, True]).head(10)
for _, r in top_cited.iterrows():
    print(f"  {r['section_id']:<12} | cited by {int(r['cited_by_count']):>2} sections | {str(r['section_title'])[:52]}")

print("\n=== Top 10 Sections Citing the Most Other Sections (Highest Out-Degree) ===")
top_citing = df_nlp[df_nlp["cites_others_count"] > 0].sort_values(["cites_others_count", "index_order"], ascending=[False, True]).head(10)
for _, r in top_citing.iterrows():
    print(f"  {r['section_id']:<12} | cites {int(r['cites_others_count']):>2} sections    | {str(r['section_title'])[:52]}")

print("\n=== Legal Tone & Mandate Intensity by Department (Active Sections) ===")
active_nlp = df_nlp[~df_nlp["is_repealed"]]
dept_tone = (
    active_nlp.groupby("major_category", sort=False)
    .agg(
        secs=("section_id", "count"),
        words=("word_count", "sum"),
        mandates=("mandate_terms", "sum"),
        prohibitions=("prohibitive_terms", "sum"),
        rights_perm=("rights_permissive_terms", "sum"),
    )
)
dept_tone["net_tone_100w"] = ((dept_tone["rights_perm"] - dept_tone["prohibitions"]) / dept_tone["words"] * 100.0).round(2)
print(dept_tone.sort_values("net_tone_100w", ascending=False).to_string())

# 3. Render High-Res Static Network Diagram (PNG) if networkx is available
if HAS_NX and not df_edges.empty:
    G = nx.DiGraph()
    for _, e in df_edges.iterrows():
        G.add_edge(e["source_id"], e["target_id"])

    plt.figure(figsize=(15, 11), dpi=180)
    pos = nx.spring_layout(G, k=0.58, iterations=80, seed=42)

    in_degs = dict(G.in_degree())
    node_sizes = [140 + in_degs[n] * 160 for n in G.nodes()]

    # Color nodes by top departments
    depts = sorted({num_to_sec[re.sub(r"^Section\s+", "", n)]["major_category"] for n in G.nodes()})
    cmap = plt.get_cmap("tab20")
    dept_color = {d: cmap(i % 20) for i, d in enumerate(depts)}
    node_colors = [dept_color[num_to_sec[re.sub(r"^Section\s+", "", n)]["major_category"]] for n in G.nodes()]

    nx.draw_networkx_edges(G, pos, alpha=0.35, edge_color="#64748b", arrows=True, arrowsize=11, width=1.1)
    nx.draw_networkx_nodes(G, pos, node_size=node_sizes, node_color=node_colors, edgecolors="#1e293b", linewidths=0.8, alpha=0.92)

    labels = {n: n.replace("Section ", "§") for n in G.nodes()}
    nx.draw_networkx_labels(G, pos, labels=labels, font_size=7.5, font_weight="bold", font_color="#0f172a")

    plt.title("Constitution of Kentucky — Internal Cross-Reference Network (Node Size = Times Cited)", fontsize=13, fontweight="bold", pad=14)
    plt.axis("off")
    png_path = os.path.join(PNG_DIR, "ky_self_reference_network.png")
    plt.tight_layout()
    plt.savefig(png_path, bbox_inches="tight")
    plt.close()
    print(f"\nSaved static cross-reference network chart to: {png_path}")
else:
    print("\nNote: 'networkx' not installed; skipping PNG plot (run 'pip install networkx' if desired).")

# 4. Build Standalone Interactive HTML Network Diagram (zero external dependencies)
connected_ids = sorted(set(df_edges["source_id"]).union(set(df_edges["target_id"])))
nodes_js = []
for sid in connected_ids:
    snum = re.sub(r"^Section\s+", "", sid)
    info = num_to_sec[snum]
    in_c = int((df_edges["target_id"] == sid).sum())
    out_c = int((df_edges["source_id"] == sid).sum())
    nodes_js.append({
        "id": sid,
        "short": f"§{snum}",
        "title": info["section_title"],
        "dept": info["major_category"],
        "anchor": info["anchor"],
        "in_deg": in_c,
        "out_deg": out_c,
    })

edges_js = [{"source": r["source_id"], "target": r["target_id"]} for _, r in df_edges.iterrows()]

net_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Kentucky Constitution — Self-Reference Citation Network</title>
<style>
  body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f8fafc; overflow: hidden; }}
  #hud {{ position: fixed; top: 14px; left: 14px; z-index: 10; background: rgba(15,23,42,0.92); border: 1px solid #334155; border-radius: 8px; padding: 14px 16px; max-width: 340px; }}
  #hud h1 {{ margin: 0 0 6px; font-size: 15px; color: #93c5fd; }}
  #hud p {{ margin: 0 0 8px; font-size: 12px; color: #cbd5e1; line-height: 1.45; }}
  #info-box {{ font-size: 12px; border-top: 1px solid #334155; padding-top: 8px; color: #e2e8f0; }}
  a {{ color: #60a5fa; }}
  canvas {{ display: block; width: 100vw; height: 100vh; cursor: grab; }}
</style>
</head>
<body>

  <h1>KY Constitution Cross-Reference Map</h1>
  <p>{len(nodes_js)} connected sections &bull; {len(edges_js)} directed citations.<br/>Drag nodes to rearrange; hover or click a node to inspect citations.</p>
  <div id="info-box">Hover over any section node to inspect its incoming &amp; outgoing citations.</div>
</div>
<canvas id="net"></canvas>
<script>
const NODES = {json.dumps(nodes_js)};
const EDGES = {json.dumps(edges_js)};
const canvas = document.getElementById("net");
const ctx = canvas.getContext("2d");
let W = canvas.width = window.innerWidth;
let H = canvas.height = window.innerHeight;
window.addEventListener("resize", () => {{ W = canvas.width = window.innerWidth; H = canvas.height = window.innerHeight; }});

const DEPT_COLORS = {{}};
const PALETTE = ["#38bdf8","#fbbf24","#34d399","#f87171","#a78bfa","#fb923c","#f472b6","#2dd4bf","#a3e635","#60a5fa","#e879f9","#facc15"];
let cIdx = 0;
NODES.forEach((n, i) => {{
  if (!DEPT_COLORS[n.dept]) DEPT_COLORS[n.dept] = PALETTE[cIdx++ % PALETTE.length];
  const angle = (i / NODES.length) * Math.PI * 2;
  const rad = Math.min(W, H) * 0.34;
  n.x = W / 2 + Math.cos(angle) * rad + (Math.random() - 0.5) * 40;
  n.y = H / 2 + Math.sin(angle) * rad + (Math.random() - 0.5) * 40;
  n.vx = 0; n.vy = 0;
  n.r = 7 + Math.min(18, n.in_deg * 2.5);
}});

const nodeMap = Object.fromEntries(NODES.map(n => [n.id, n]));
let dragNode = null, hoverNode = null;

function step() {{
  for (let i = 0; i < NODES.length; i++) {{
    const a = NODES[i];
    a.vx += (W / 2 - a.x) * 0.0012;
    a.vy += (H / 2 - a.y) * 0.0012;
    for (let j = i + 1; j < NODES.length; j++) {{
      const b = NODES[j];
      let dx = a.x - b.x, dy = a.y - b.y;
      let d2 = dx * dx + dy * dy + 1;
      let f = 1400 / d2;
      let d = Math.sqrt(d2);
      a.vx += (dx / d) * f; a.vy += (dy / d) * f;
      b.vx -= (dx / d) * f; b.vy -= (dy / d) * f;
    }}
  }}
  EDGES.forEach(e => {{
    const s = nodeMap[e.source], t = nodeMap[e.target];
    if (!s || !t) return;
    let dx = t.x - s.x, dy = t.y - s.y;
    let d = Math.sqrt(dx * dx + dy * dy) || 1;
    let f = (d - 115) * 0.008;
    s.vx += (dx / d) * f; s.vy += (dy / d) * f;
    t.vx -= (dx / d) * f; t.vy -= (dy / d) * f;
  }});
  NODES.forEach(n => {{
    if (n === dragNode) return;
    n.vx *= 0.85; n.vy *= 0.85;
    n.x = Math.max(30, Math.min(W - 30, n.x + n.vx));
    n.y = Math.max(30, Math.min(H - 30, n.y + n.vy));
  }});
}}

function draw() {{
  ctx.clearRect(0, 0, W, H);
  EDGES.forEach(e => {{
    const s = nodeMap[e.source], t = nodeMap[e.target];
    if (!s || !t) return;
    const isHi = hoverNode && (hoverNode.id === s.id || hoverNode.id === t.id);
    ctx.strokeStyle = isHi ? "#fbbf24" : "rgba(148,163,184,0.25)";
    ctx.lineWidth = isHi ? 2 : 1;
    ctx.beginPath(); ctx.moveTo(s.x, s.y); ctx.lineTo(t.x, t.y); ctx.stroke();
    const ang = Math.atan2(t.y - s.y, t.x - s.x);
    const ax = t.x - Math.cos(ang) * (t.r + 4), ay = t.y - Math.sin(ang) * (t.r + 4);
    ctx.fillStyle = isHi ? "#fbbf24" : "rgba(148,163,184,0.45)";
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(ax - 7 * Math.cos(ang - 0.35), ay - 7 * Math.sin(ang - 0.35));
    ctx.lineTo(ax - 7 * Math.cos(ang + 0.35), ay - 7 * Math.sin(ang + 0.35));
    ctx.closePath(); ctx.fill();
  }});
  NODES.forEach(n => {{
    ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
    ctx.fillStyle = DEPT_COLORS[n.dept]; ctx.fill();
    ctx.lineWidth = (hoverNode && hoverNode.id === n.id) ? 2.5 : 1;
    ctx.strokeStyle = "#ffffff"; ctx.stroke();
    ctx.fillStyle = "#f8fafc"; ctx.font = "bold 10.5px sans-serif"; ctx.textAlign = "center";
    ctx.fillText(n.short, n.x, n.y - n.r - 4);
  }});
}}

function loop() {{ step(); draw(); requestAnimationFrame(loop); }}
loop();

canvas.addEventListener("mousemove", e => {{
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  if (dragNode) {{ dragNode.x = mx; dragNode.y = my; return; }}
  hoverNode = NODES.find(n => Math.hypot(n.x - mx, n.y - my) <= n.r + 4) || null;
  canvas.style.cursor = hoverNode ? "pointer" : "grab";
  if (hoverNode) {{
    const cites = EDGES.filter(x => x.source === hoverNode.id).map(x => x.target).join(", ") || "None";
    const citedBy = EDGES.filter(x => x.target === hoverNode.id).map(x => x.source).join(", ") || "None";
    document.getElementById("info-box").innerHTML =
      `<strong>${{hoverNode.id}}</strong> (${{hoverNode.dept}})<br/><em>${{hoverNode.title}}</em><br/><br/>` +
      `<strong>Cites (${{hoverNode.out_deg}}):</strong> ${{cites}}<br/>` +
      `<strong>Cited by (${{hoverNode.in_deg}}):</strong> ${{citedBy}}<br/>` +
      `<a href="kentucky_constitution.html#${{hoverNode.anchor}}" target="_blank">Open in Constitution Reader &nearr;</a>`;
  }}
}});
canvas.addEventListener("mousedown", () => {{ if (hoverNode) dragNode = hoverNode; }});
window.addEventListener("mouseup", () => {{ dragNode = null; }});
</script>
</body>
</html>
"""

net_html_path = os.path.join(HTML_DIR, "ky_self_reference_network.html")
with open(net_html_path, "w", encoding="utf-8") as f:
    f.write(net_html)

print(f"Saved interactive self-reference network HTML to: {net_html_path}")
