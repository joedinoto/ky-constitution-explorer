#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Dec  4 09:03:09 2026

@author: linuxlaptop
"""

import os
import re
import json
import pandas as pd

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Constitution"
CSV_DIR = os.path.join(BASE_DIR, "output_csv")
HTML_DIR = os.path.join(BASE_DIR, "output_html")
os.makedirs(HTML_DIR, exist_ok=True)

SEC_CSV = os.path.join(CSV_DIR, "ky_constitution_sections.csv")
HIST_CSV = os.path.join(CSV_DIR, "ky_amendment_history.csv")

df_sec = pd.read_csv(SEC_CSV).fillna("")
df_hist = pd.read_csv(HIST_CSV).fillna("")

# Normalize proposal-only Ky. Acts years where LRC omits 'ratified YYYY'
ACT_TO_RATIFICATION_YEAR = {
    1918: 1919,  # Prohibition 226A proposed 1918, ratified Nov 1919
    1934: 1935,  # Repeal of 226A proposed 1934, ratified Nov 1935
    1974: 1975,  # Judicial Article overhaul proposed 1974, ratified Nov 1975
}

def normalize_year(yr, clause):
    yr = int(yr)
    if yr in ACT_TO_RATIFICATION_YEAR and "ratified" not in str(clause).lower():
        return ACT_TO_RATIFICATION_YEAR[yr]
    return yr

if not df_hist.empty:
    df_hist["ratification_year"] = df_hist.apply(
        lambda r: normalize_year(r["year"], r["clause_excerpt"]), axis=1
    )
    df_hist.to_csv(HIST_CSV, index=False)

# Group normalized historical actions per section
sec_year_map = {}
sec_events_map = {}
for _, r in df_hist.iterrows():
    idx = int(r["index_order"])
    ry = int(r["ratification_year"])
    sec_year_map.setdefault(idx, set()).add(ry)
    sec_events_map.setdefault(idx, []).append({
        "year": ry,
        "event_type": str(r["event_type"]),
        "clause": str(r["clause_excerpt"]),
    })

sections_payload = []
for _, r in df_sec.iterrows():
    idx = int(r["index_order"])
    yrs = sorted(sec_year_map.get(idx, set()))
    evs = sorted(sec_events_map.get(idx, []), key=lambda x: x["year"])
    title_str = str(r["section_title"])
    has_reenact = any(e["event_type"] == "Reenacted" for e in evs)
    is_rep = bool(re.search(r"\(Repealed\b", title_str, flags=re.IGNORECASE)) or (
        any(e["event_type"] == "Repealed" for e in evs) and not has_reenact
    )
    sections_payload.append({
        "index_order": idx,
        "anchor": re.sub(r"[^a-zA-Z0-9]+", "-", str(r["section_id"]).lower()).strip("-"),
        "major_category": str(r["major_category"]),
        "sub_category": str(r["sub_category"]),
        "section_id": str(r["section_id"]),
        "section_title": title_str,
        "is_repealed": is_rep,
        "is_never_amended": bool(r["is_never_amended"]),
        "amendment_count": len(evs),
        "amendment_years": yrs,
        "events": evs,
        "ratified_on": str(r["ratified_on"]),
        "history_text": str(r["history_text"]),
        "body_text": str(r["body_text"]),
        "pdf_url": str(r["pdf_url"]),
    })

total_count = len(sections_payload)
never_count = sum(1 for s in sections_payload if s["is_never_amended"])
mod_count = total_count - never_count
multi_count = sum(1 for s in sections_payload if s["amendment_count"] >= 2)
rep_count = sum(1 for s in sections_payload if s["is_repealed"])

json_blob = json.dumps(sections_payload, ensure_ascii=False)

html_template = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Constitution of Kentucky (1891–2026) — Interactive Explorer & Amendment Analytics</title>
<style>
  :root {{
    --bg: #f4f6f9;
    --card: #ffffff;
    --sidebar-bg: #162232;
    --sidebar-text: #dce4ee;
    --sidebar-muted: #8fa3bc;
    --accent: #1d5fa7;
    --accent-light: #e8f1fb;
    --border: #dce2ea;
    --text: #1c2530;
    --muted: #5a6878;
    --badge-amend-bg: #e6f4ea;
    --badge-amend-fg: #137333;
    --badge-multi-bg: #fef7e0;
    --badge-multi-fg: #b06000;
    --badge-rep-bg: #fce8e6;
    --badge-rep-fg: #c5221f;
    --badge-add-bg: #e8f0fe;
    --badge-add-fg: #1967d2;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    display: flex;
    height: 100dvh;
    max-width: 100vw;
    overflow: hidden;
  }}
  #sidebar {{
    width: 340px;
    min-width: 220px;
    max-width: 65vw;
    background: var(--sidebar-bg);
    color: var(--sidebar-text);
    display: flex;
    flex-direction: column;
    border-right: 1px solid #0e1722;
    flex-shrink: 0;
    transition: margin-left 0.2s ease;
  }}
  #sidebar.collapsed {{
    margin-left: calc(-1 * var(--sidebar-w, 340px));
  }}
  #resizer {{
    width: 6px;
    cursor: col-resize;
    background: #cfd8e3;
    border-left: 1px solid #b8c4d4;
    border-right: 1px solid #b8c4d4;
    flex-shrink: 0;
    touch-action: none;
    transition: background 0.15s;
  }}
  #resizer:hover, #resizer.dragging {{
    background: var(--accent);
  }}
  #resizer.hidden {{
    display: none;
  }}
  #sidebar-toggle {{
    padding: 7px 11px;
    border-radius: 6px;
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    color: var(--text);
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
    flex-shrink: 0;
  }}
  #sidebar-toggle:hover {{
    background: #e2e8f0;
  }}
    
    .sidebar-header {{
  padding: 16px 18px;
  border-bottom: 1px solid #243449;
  background: #101926;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}}
#sidebar-close {{
  background: rgba(255,255,255,0.1);
  border: 1px solid rgba(255,255,255,0.2);
  color: #ffffff;
  border-radius: 6px;
  padding: 4px 9px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  flex-shrink: 0;
}}
#sidebar-close:hover {{
  background: rgba(255,255,255,0.2);
}}

  .toc-controls {{
    display: flex;
    gap: 8px;
    padding: 8px 16px;
    background: #131d2b;
    border-bottom: 1px solid #243449;
  }}
  .toc-ctrl-btn {{
    flex: 1;
    padding: 5px 8px;
    font-size: 11px;
    font-weight: 600;
    color: #cbd5e1;
    background: rgba(255,255,255,0.07);
    border: 1px solid rgba(255,255,255,0.14);
    border-radius: 5px;
    cursor: pointer;
  }}
  .toc-ctrl-btn:hover {{
    background: rgba(255,255,255,0.15);
    color: #ffffff;
  }}

  .sidebar-header h1 {{
    margin: 0;
    font-size: 16px;
    letter-spacing: 0.3px;
    color: #ffffff;
  }}
  .sidebar-header p {{
    margin: 4px 0 0;
    font-size: 11.5px;
    color: var(--sidebar-muted);
  }}
  #toc-scroll {{
    flex: 1;
    overflow-y: auto;
    padding: 10px 0 30px;
  }}
  .toc-major {{
    margin-top: 8px;
  }}
  .toc-major-btn {{
    width: 100%;
    text-align: left;
    background: transparent;
    border: none;
    color: #9ec5fe;
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.5px;
    padding: 8px 16px;
    cursor: pointer;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .toc-major-btn:hover {{
    background: rgba(255,255,255,0.06);
  }}
  .toc-sub-label {{
    font-size: 11px;
    font-weight: 600;
    color: #cbd5e1;
    padding: 6px 16px 4px 22px;
    background: rgba(255,255,255,0.03);
  }}
  .toc-item {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 6px;
    padding: 5px 14px 5px 22px;
    font-size: 12px;
    color: var(--sidebar-text);
    text-decoration: none;
    border-left: 3px solid transparent;
    cursor: pointer;
  }}
  .toc-item:hover {{
    background: rgba(255,255,255,0.08);
  }}
  .toc-item.active {{
    background: rgba(66, 133, 244, 0.22);
    border-left-color: #6ea8fe;
    color: #ffffff;
    font-weight: 600;
  }}
  .toc-item-title {{
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    flex: 1;
  }}
  .toc-pill {{
    font-size: 9.5px;
    padding: 1px 5px;
    border-radius: 4px;
    font-weight: 700;
    flex-shrink: 0;
  }}
  .pill-rep {{ background: #5c1d1d; color: #f8b4b4; }}
  .pill-multi {{ background: #5c3c08; color: #fde68a; }}
  .pill-amend {{ background: #14452f; color: #a7f3d0; }}

  #main {{
    flex: 1;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }}
  #topbar {{
    background: var(--card);
    border-bottom: 1px solid var(--border);
    padding: 12px 22px;
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    justify-content: space-between;
  }}
  .search-box {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex: 1;
    min-width: 260px;
  }}
  #search-input {{
    width: 100%;
    padding: 8px 12px;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    font-size: 13.5px;
  }}
  #search-input:focus {{
    outline: none;
    border-color: var(--accent);
    box-shadow: 0 0 0 3px rgba(29,95,167,0.12);
  }}
  .filter-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .filter-btn {{
    padding: 6px 11px;
    border-radius: 6px;
    border: 1px solid var(--border);
    background: #f8fafc;
    color: var(--text);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }}
  .filter-btn:hover {{ background: #eef2f6; }}
  .filter-btn.active {{
    background: var(--accent);
    color: #ffffff;
    border-color: var(--accent);
  }}
  select#year-filter {{
    padding: 6px 10px;
    border-radius: 6px;
    border: 1px solid var(--border);
    font-size: 12px;
    font-weight: 600;
    background: #ffffff;
  }}
  .view-tabs {{
    display: flex;
    gap: 6px;
  }}
  .tab-btn {{
    padding: 7px 14px;
    border-radius: 6px;
    border: 1px solid var(--accent);
    background: #ffffff;
    color: var(--accent);
    font-weight: 700;
    font-size: 12.5px;
    cursor: pointer;
  }}
  .tab-btn.active {{
    background: var(--accent);
    color: #ffffff;
  }}

  #content-scroll {{
    flex: 1;
    overflow-y: auto;
    padding: 20px 28px 60px;
  }}
  .status-strip {{
    font-size: 12.5px;
    color: var(--muted);
    margin-bottom: 14px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .sec-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 18px 22px;
    margin-bottom: 14px;
    box-shadow: 0 1px 2px rgba(0,0,0,0.03);
    scroll-margin-top: 16px;
  }}
  .sec-card.highlight-flash {{
    box-shadow: 0 0 0 3px #f59e0b;
  }}
  .sec-card.repealed-card {{
    background: #fdfafa;
    border-left: 4px solid #c5221f;
  }}
  .sec-breadcrumb {{
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    color: var(--muted);
    margin-bottom: 4px;
    font-weight: 600;
  }}
  .sec-header {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
    margin-bottom: 10px;
  }}
  .sec-title {{
    margin: 0;
    font-size: 16px;
    color: #0f172a;
  }}
  .sec-title span.sec-num {{
    color: var(--accent);
    font-weight: 800;
    margin-right: 6px;
  }}
  .badges {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .badge {{
    font-size: 11px;
    font-weight: 700;
    padding: 3px 8px;
    border-radius: 999px;
  }}
  .b-orig {{ background: #f1f5f9; color: #475569; }}
  .b-amend {{ background: var(--badge-amend-bg); color: var(--badge-amend-fg); }}
  .b-multi {{ background: var(--badge-multi-bg); color: var(--badge-multi-fg); }}
  .b-rep {{ background: var(--badge-rep-bg); color: var(--badge-rep-fg); }}
  .b-add {{ background: var(--badge-add-bg); color: var(--badge-add-fg); }}

  .sec-body {{
    font-family: Georgia, "Times New Roman", serif;
    font-size: 15px;
    line-height: 1.65;
    color: #1e293b;
    white-space: pre-line;
    margin: 10px 0 12px;
  }}
  .xref-link {{
    color: var(--accent);
    text-decoration: underline;
    font-weight: 600;
    cursor: pointer;
  }}
  .xref-link:hover {{
    background: var(--accent-light);
  }}
  mark {{
    background: #fef08a;
    padding: 0 2px;
    border-radius: 2px;
  }}
  .sec-footer {{
    border-top: 1px dashed var(--border);
    padding-top: 9px;
    font-size: 12px;
    color: var(--muted);
    display: flex;
    flex-direction: column;
    gap: 3px;
  }}
  .sec-footer a {{
    color: var(--accent);
    text-decoration: none;
    font-weight: 600;
  }}

  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 14px;
    margin-bottom: 22px;
  }}
  .kpi-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px 18px;
  }}
  .kpi-val {{
    font-size: 28px;
    font-weight: 800;
    color: var(--accent);
  }}
  .kpi-lbl {{
    font-size: 12.5px;
    color: var(--muted);
    margin-top: 4px;
    font-weight: 600;
  }}
  .analytics-box {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 20px 22px;
    margin-bottom: 20px;
  }}
  .analytics-box h2 {{
    margin: 0 0 6px;
    font-size: 16px;
  }}
  .analytics-box p.sub {{
    margin: 0 0 16px;
    font-size: 12.5px;
    color: var(--muted);
  }}
  .bar-chart {{
    display: flex;
    align-items: flex-end;
    gap: 6px;
    height: 210px;
    padding: 22px 8px 6px;
    border-bottom: 1px solid var(--border);
    overflow-x: auto;
  }}
  .bar-col {{
    display: flex;
    flex-direction: column;
    align-items: center;
    min-width: 34px;
    cursor: pointer;
  }}
  .bar-col:hover .bar-fill {{
    filter: brightness(0.88);
  }}
  .bar-val {{
    font-size: 10.5px;
    font-weight: 700;
    color: var(--text);
    margin-bottom: 3px;
  }}
  .bar-fill {{
    width: 24px;
    background: var(--accent);
    border-radius: 4px 4px 0 0;
    transition: height 0.2s;
  }}
  .bar-yr {{
    font-size: 10.5px;
    color: var(--muted);
    margin-top: 6px;
    transform: rotate(-45deg);
    white-space: nowrap;
  }}
  table.data-tbl {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }}
  table.data-tbl th, table.data-tbl td {{
    text-align: left;
    padding: 9px 10px;
    border-bottom: 1px solid var(--border);
  }}
  table.data-tbl th {{
    background: #f8fafc;
    font-weight: 700;
    color: #334155;
  }}
  table.data-tbl tr:hover td {{
    background: #f8fafc;
  }}

  @media (max-width: 900px) {{
    #sidebar {{
      position: fixed;
      top: 0;
      left: 0;
      bottom: 0;
      width: 85vw !important;
      max-width: 340px !important;
      min-width: 0 !important;
      height: 100dvh;
      z-index: 1000;
      margin-left: 0 !important;
      transform: translateX(0);
      transition: transform 0.22s ease;
      box-shadow: 4px 0 20px rgba(0,0,0,0.35);
    }}
    #sidebar.collapsed {{
      transform: translateX(-105%);
    }}
    #resizer {{
      display: none !important;
    }}
  }}
</style>
</head>
<body>

<aside id="sidebar">
  <div class="sidebar-header">
    <div>
      <h1>Constitution of Kentucky</h1>
      <p>1891 Constitution (Through Nov. 2026) &bull; {total_count} Sections</p>
    </div>
    <button id="sidebar-close" title="Hide Table of Contents">&times;</button>
  </div>
  <div class="toc-controls">
    <button class="toc-ctrl-btn" id="expand-all-btn">Expand All</button>
    <button class="toc-ctrl-btn" id="collapse-all-btn">Collapse All</button>
  </div>
  <div id="toc-scroll"></div>
</aside>


<div id="resizer" title="Drag to resize sidebar"></div>

<main id="main">
  <div id="topbar">
    <button id="sidebar-toggle" title="Show/Hide Table of Contents">&#9776;</button>
    <div class="search-box">
      <input type="text" id="search-input" placeholder="Search sections, keywords, or history (e.g., 'taxation', 'Governor', '1992', 'lottery')..." />
    </div>
    <div class="filter-bar" id="reader-filters">
      <button class="filter-btn active" data-filter="all">All ({total_count})</button>
      <button class="filter-btn" data-filter="never">Unamended ({never_count})</button>
      <button class="filter-btn" data-filter="modified">Modified ({mod_count})</button>
      <button class="filter-btn" data-filter="multi">2+ Changes ({multi_count})</button>
      <button class="filter-btn" data-filter="repealed">Repealed ({rep_count})</button>
      <select id="year-filter">
        <option value="">Filter by Year...</option>
      </select>
    </div>
    <div class="view-tabs">
      <button class="tab-btn active" id="tab-reader">Constitution Text</button>
      <button class="tab-btn" id="tab-analytics">Amendment Analytics</button>
    </div>
  </div>

  <div id="content-scroll">
    <div id="reader-view">
      <div class="status-strip">
        <span id="result-count">Showing all {total_count} sections</span>
        <button class="filter-btn" id="reset-btn" style="display:none;">Clear Filters</button>
      </div>
      <div id="sections-container"></div>
    </div>

    <div id="analytics-view" style="display:none;"></div>
  </div>
</main>

<script>
const SECTIONS = {json_blob};

const SECTION_ANCHOR_MAP = {{}};
SECTIONS.forEach(s => {{
  const m = s.section_id.match(/^Section\\s+([0-9]+[A-Z]?)$/i);
  if (m) {{
    SECTION_ANCHOR_MAP[m[1].toUpperCase()] = s.anchor;
  }}
}});

let currentFilter = "all";
let currentYear = "";
let currentQuery = "";

function escapeHtml(str) {{
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}}

function linkifyAndHighlight(rawText, query) {{
  let safe = escapeHtml(rawText);
  if (query && query.length >= 2) {{
    const escQ = query.replace(/[.*+?^${{}}()|[\\]\\\\]/g, "\\\\$&");
    safe = safe.replace(new RegExp(`(${{escQ}})`, "gi"), "<mark>$1</mark>");
  }}
  safe = safe.replace(/\\b(Section|Sec\\.)\\s+([0-9]+[A-Z]?)\\b/gi, (match, prefix, num) => {{
    const anchor = SECTION_ANCHOR_MAP[num.toUpperCase()];
    if (anchor) {{
      return `<a class="xref-link" onclick="jumpToSection('${{anchor}}')">${{match}}</a>`;
    }}
    return match;
  }});
  return safe;
}}

function jumpToSection(anchor) {{
  if (window.innerWidth <= 900 && typeof setSidebarCollapsed === "function") {{
    setSidebarCollapsed(true);
  }}
  switchTab("reader");
  let target = document.getElementById(anchor);
  if (!target) {{
    resetFilters();
    target = document.getElementById(anchor);
  }}
  if (target) {{
    target.scrollIntoView({{ behavior: "smooth", block: "start" }});
    target.classList.add("highlight-flash");
    setTimeout(() => target.classList.remove("highlight-flash"), 1800);
    document.querySelectorAll(".toc-item").forEach(el => el.classList.remove("active"));
    const tocEl = document.querySelector(`.toc-item[data-anchor="${{anchor}}"]`);
    if (tocEl) tocEl.classList.add("active");
  }}
}}

// Collapsible & Resizable Sidebar (Desktop Mouse + Mobile Touch)
const sidebarEl = document.getElementById("sidebar");
const resizerEl = document.getElementById("resizer");
const toggleBtn = document.getElementById("sidebar-toggle");

function setSidebarCollapsed(collapse) {{
  if (collapse) {{
    sidebarEl.style.setProperty("--sidebar-w", `${{sidebarEl.offsetWidth}}px`);
    sidebarEl.classList.add("collapsed");
    resizerEl.classList.add("hidden");
  }} else {{
    sidebarEl.classList.remove("collapsed");
    resizerEl.classList.remove("hidden");
  }}
}}

// Start collapsed on narrow mobile screens (< 768px) so reader text is immediately visible
if (window.innerWidth <= 768) {{
  setSidebarCollapsed(true);
}}

toggleBtn.addEventListener("click", () => {{
  setSidebarCollapsed(!sidebarEl.classList.contains("collapsed"));
}});
document.getElementById("sidebar-close").addEventListener("click", () => {{
  setSidebarCollapsed(true);
}});


let isResizing = false;
function startResize(e) {{
  isResizing = true;
  resizerEl.classList.add("dragging");
  document.body.style.userSelect = "none";
}}
function doResize(clientX) {{
  if (!isResizing) return;
  const maxW = Math.floor(window.innerWidth * 0.75);
  const newW = Math.min(Math.max(clientX, 200), maxW);
  sidebarEl.style.width = `${{newW}}px`;
  sidebarEl.style.setProperty("--sidebar-w", `${{newW}}px`);
}}
function stopResize() {{
  if (!isResizing) return;
  isResizing = false;
  resizerEl.classList.remove("dragging");
  document.body.style.userSelect = "";
}}

resizerEl.addEventListener("mousedown", startResize);
window.addEventListener("mousemove", e => doResize(e.clientX));
window.addEventListener("mouseup", stopResize);

resizerEl.addEventListener("touchstart", startResize, {{ passive: true }});
window.addEventListener("touchmove", e => {{
  if (e.touches && e.touches.length > 0) doResize(e.touches[0].clientX);
}}, {{ passive: true }});
window.addEventListener("touchend", stopResize);

function setAllTocSections(expand) {{
  document.querySelectorAll("#toc-scroll .toc-major-btn").forEach(btn => {{
    const body = btn.nextElementSibling;
    const arrow = btn.querySelector("span:last-child");
    if (body) body.style.display = expand ? "block" : "none";
    if (arrow) arrow.innerHTML = expand ? "&#9662;" : "&#9656;";
  }});
}}

document.getElementById("expand-all-btn").addEventListener("click", () => setAllTocSections(true));
document.getElementById("collapse-all-btn").addEventListener("click", () => setAllTocSections(false));


function buildSidebar() {{
  const toc = document.getElementById("toc-scroll");
  let htmlOut = "";
  let lastMajor = null;
  let lastSub = null;

  SECTIONS.forEach(s => {{
    if (s.major_category !== lastMajor) {{
      if (lastMajor !== null) htmlOut += `</div></div>`;
      lastMajor = s.major_category;
      lastSub = null;
      htmlOut += `<div class="toc-major">
        <button class="toc-major-btn" onclick="this.nextElementSibling.style.display = this.nextElementSibling.style.display === 'none' ? 'block' : 'none'">
          <span>${{escapeHtml(s.major_category)}}</span><span>&#9662;</span>
        </button>
        <div>`;
    }}
    if (s.sub_category && s.sub_category !== lastSub) {{
      lastSub = s.sub_category;
      htmlOut += `<div class="toc-sub-label">${{escapeHtml(s.sub_category)}}</div>`;
    }}
    let pill = "";
    if (s.is_repealed) {{
      pill = `<span class="toc-pill pill-rep">Rep.</span>`;
    }} else if (s.amendment_count >= 2) {{
      pill = `<span class="toc-pill pill-multi">${{s.amendment_count}}&times;</span>`;
    }} else if (!s.is_never_amended) {{
      pill = `<span class="toc-pill pill-amend">${{s.amendment_years[0] || "Mod"}}</span>`;
    }}
    const shortTitle = s.section_title && s.section_title !== s.section_id ? ` &mdash; ${{escapeHtml(s.section_title)}}` : "";
    htmlOut += `<a class="toc-item" data-anchor="${{s.anchor}}" onclick="jumpToSection('${{s.anchor}}')">
      <span class="toc-item-title"><strong>${{escapeHtml(s.section_id)}}</strong>${{shortTitle}}</span>
      ${{pill}}
    </a>`;
  }});
  if (lastMajor !== null) htmlOut += `</div></div>`;
  toc.innerHTML = htmlOut;
}}

function populateYearDropdown() {{
  const yearCounts = {{}};
  SECTIONS.forEach(s => {{
    s.amendment_years.forEach(y => {{
      yearCounts[y] = (yearCounts[y] || 0) + 1;
    }});
  }});
  const sel = document.getElementById("year-filter");
  Object.keys(yearCounts).sort((a, b) => b - a).forEach(yr => {{
    const opt = document.createElement("option");
    opt.value = yr;
    opt.textContent = `${{yr}} (${{yearCounts[yr]}} sections)`;
    sel.appendChild(opt);
  }});
}}

function renderSections() {{
  const container = document.getElementById("sections-container");
  const q = currentQuery.trim().toLowerCase();

  const filtered = SECTIONS.filter(s => {{
    if (currentFilter === "never" && !s.is_never_amended) return false;
    if (currentFilter === "modified" && s.is_never_amended) return false;
    if (currentFilter === "multi" && s.amendment_count < 2) return false;
    if (currentFilter === "repealed" && !s.is_repealed) return false;
    if (currentYear && !s.amendment_years.includes(Number(currentYear))) return false;
    if (q) {{
      const hay = `${{s.section_id}} ${{s.section_title}} ${{s.major_category}} ${{s.sub_category}} ${{s.body_text}} ${{s.history_text}}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }}
    return true;
  }});

  document.getElementById("result-count").textContent = `Showing ${{filtered.length}} of ${{SECTIONS.length}} sections`;
  document.getElementById("reset-btn").style.display = (currentFilter !== "all" || currentYear || q) ? "inline-block" : "none";

  if (filtered.length === 0) {{
    container.innerHTML = `<div class="sec-card"><p>No sections match your current search or filter criteria.</p></div>`;
    return;
  }}

  const cardsHtml = filtered.map(s => {{
    let badgesHtml = "";
    if (s.is_repealed) {{
      badgesHtml += `<span class="badge b-rep">Repealed (${{s.amendment_years.join(", ")}})</span>`;
    }} else if (s.is_never_amended) {{
      badgesHtml += `<span class="badge b-orig">Original 1891 Text</span>`;
    }} else {{
      if (s.amendment_count >= 2) {{
        badgesHtml += `<span class="badge b-multi">Modified ${{s.amendment_count}} Times</span>`;
      }}
      s.events.forEach(ev => {{
        const cls = ev.event_type === "Added/Created" ? "b-add" : "b-amend";
        badgesHtml += `<span class="badge ${{cls}}">${{ev.event_type}} ${{ev.year}}</span>`;
      }});
    }}

    const crumb = s.sub_category ? `${{s.major_category}} &rsaquo; ${{s.sub_category}}` : s.major_category;
    const titleDisplay = (s.section_title && s.section_title !== s.section_id) ? escapeHtml(s.section_title) : "";

    return `<article class="sec-card ${{s.is_repealed ? "repealed-card" : ""}}" id="${{s.anchor}}">
      <div class="sec-breadcrumb">${{escapeHtml(crumb)}}</div>
      <div class="sec-header">
        <h2 class="sec-title"><span class="sec-num">${{escapeHtml(s.section_id)}}</span>${{titleDisplay}}</h2>
        <div class="badges">${{badgesHtml}}</div>
      </div>
      <div class="sec-body">${{linkifyAndHighlight(s.body_text || "(Section text repealed)", currentQuery.trim())}}</div>
      <div class="sec-footer">
        <div><strong>Ratified:</strong> ${{escapeHtml(s.ratified_on || "1891")}} &bull; <a href="${{s.pdf_url}}" target="_blank" rel="noopener">Official LRC PDF &nearr;</a></div>
        <div><strong>History:</strong> ${{linkifyAndHighlight(s.history_text || "Not yet amended.", currentQuery.trim())}}</div>
      </div>
    </article>`;
  }}).join("");

  container.innerHTML = cardsHtml;
}}

function renderAnalytics() {{
  const view = document.getElementById("analytics-view");
  const totalSec = SECTIONS.length;
  const neverCount = SECTIONS.filter(s => s.is_never_amended).length;
  const modCount = totalSec - neverCount;
  const repCount = SECTIONS.filter(s => s.is_repealed).length;
  const multiSecs = SECTIONS.filter(s => s.amendment_count >= 2).sort((a, b) => b.amendment_count - a.amendment_count);

  const yrMap = {{}};
  let totalEvents = 0;
  SECTIONS.forEach(s => {{
    s.events.forEach(ev => {{
      totalEvents += 1;
      if (!yrMap[ev.year]) yrMap[ev.year] = {{ year: ev.year, total: 0, amended: 0, repealed: 0, added: 0 }};
      yrMap[ev.year].total += 1;
      if (ev.event_type === "Repealed") yrMap[ev.year].repealed += 1;
      else if (ev.event_type === "Added/Created") yrMap[ev.year].added += 1;
      else yrMap[ev.year].amended += 1;
    }});
  }});

  const yrsSorted = Object.values(yrMap).sort((a, b) => a.year - b.year);
  const maxYrTotal = Math.max(...yrsSorted.map(d => d.total), 1);
  const topYearObj = [...yrsSorted].sort((a, b) => b.total - a.total)[0];

  const barsHtml = yrsSorted.map(d => {{
    const h = Math.max(8, Math.round((d.total / maxYrTotal) * 155));
    return `<div class="bar-col" title="${{d.year}}: ${{d.total}} total (${{d.amended}} amended, ${{d.repealed}} repealed, ${{d.added}} added)" onclick="filterByYearFromChart(${{d.year}})">
      <div class="bar-val">${{d.total}}</div>
      <div class="bar-fill" style="height:${{h}}px;"></div>
      <div class="bar-yr">${{d.year}}</div>
    </div>`;
  }}).join("");

  const deptMap = {{}};
  SECTIONS.forEach(s => {{
    const d = s.major_category;
    if (!deptMap[d]) deptMap[d] = {{ dept: d, total: 0, modified: 0, repealed: 0 }};
    deptMap[d].total += 1;
    if (!s.is_never_amended) deptMap[d].modified += 1;
    if (s.is_repealed) deptMap[d].repealed += 1;
  }});
  const deptRows = Object.values(deptMap).sort((a, b) => b.modified - a.modified).map(d => {{
    const pct = ((d.modified / d.total) * 100).toFixed(1);
    return `<tr>
      <td><strong>${{escapeHtml(d.dept)}}</strong></td>
      <td>${{d.total}}</td>
      <td>${{d.modified}} (${{pct}}%)</td>
      <td>${{d.repealed}}</td>
    </tr>`;
  }}).join("");

  const multiRows = multiSecs.map(s => `<tr>
    <td><a class="xref-link" onclick="jumpToSection('${{s.anchor}}')">${{escapeHtml(s.section_id)}}</a></td>
    <td>${{escapeHtml(s.section_title)}}</td>
    <td><strong>${{s.amendment_count}}</strong></td>
    <td>${{s.amendment_years.join(", ")}}</td>
  </tr>`).join("");

  const repSections = SECTIONS.filter(s => s.is_repealed);
  const repRows = repSections.map(s => `<tr>
    <td><a class="xref-link" onclick="jumpToSection('${{s.anchor}}')">${{escapeHtml(s.section_id)}}</a></td>
    <td>${{escapeHtml(s.major_category)}}</td>
    <td>${{s.amendment_years.join(", ")}}</td>
    <td>${{escapeHtml(s.history_text)}}</td>
  </tr>`).join("");

  view.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-val">${{totalSec}}</div><div class="kpi-lbl">Total Sections & Articles</div></div>
      <div class="kpi-card"><div class="kpi-val">${{neverCount}} <span style="font-size:15px;color:#64748b;">(${{(neverCount/totalSec*100).toFixed(1)}}%)</span></div><div class="kpi-lbl">Unchanged Since 1891</div></div>
      <div class="kpi-card"><div class="kpi-val">${{modCount}} <span style="font-size:15px;color:#64748b;">(${{(modCount/totalSec*100).toFixed(1)}}%)</span></div><div class="kpi-lbl">Amended, Added, or Repealed</div></div>
      <div class="kpi-card"><div class="kpi-val">${{topYearObj.year}} <span style="font-size:15px;color:#64748b;">(${{topYearObj.total}} actions)</span></div><div class="kpi-lbl">Most Active Revision Year</div></div>
      <div class="kpi-card"><div class="kpi-val">${{repCount}}</div><div class="kpi-lbl">Repealed Sections</div></div>
    </div>

    <div class="analytics-box">
      <h2>Constitutional Amendments, Repeals & Additions by Ratification Year (1891–2026)</h2>
      <p class="sub">Click any year bar to filter the Constitution text to sections modified in that year (${{totalEvents}} total historical actions across ${{yrsSorted.length}} revision years).</p>
      <div class="bar-chart">${{barsHtml}}</div>
    </div>

    <div class="analytics-box">
      <h2>Most Frequently Modified Sections (Amended or Reversed 2+ Times)</h2>
      <p class="sub">Sections that underwent multiple constitutional revisions—including Section 170 (tax exemptions, 6 times) and Section 226A (Prohibition enacted 1919 and repealed 1935).</p>
      <table class="data-tbl">
        <thead><tr><th>Section</th><th>Subject</th><th>Total Changes</th><th>Ratification Years</th></tr></thead>
        <tbody>${{multiRows}}</tbody>
      </table>
    </div>

    <div class="analytics-box">
      <h2>Constitutional Revision Rate by Article / Department</h2>
      <p class="sub">Share of sections modified or repealed within each major division of the 1891 Constitution.</p>
      <table class="data-tbl">
        <thead><tr><th>Department / Article</th><th>Total Sections</th><th>Modified / Repealed</th><th>Repealed</th></tr></thead>
        <tbody>${{deptRows}}</tbody>
      </table>
    </div>

    <div class="analytics-box">
      <h2>All Repealed Sections (${{repCount}})</h2>
      <p class="sub">Sections removed via constitutional amendment—driven largely by the 1975 Judicial Article overhaul, 1992 Executive branch reforms, and 2002 corporate repeals.</p>
      <table class="data-tbl">
        <thead><tr><th>Section</th><th>Department</th><th>Year Repealed</th><th>Official LRC History Note</th></tr></thead>
        <tbody>${{repRows}}</tbody>
      </table>
    </div>
  `;
}}

function filterByYearFromChart(yr) {{
  currentFilter = "all";
  currentYear = String(yr);
  document.querySelectorAll("#reader-filters .filter-btn").forEach(b => b.classList.toggle("active", b.dataset.filter === "all"));
  document.getElementById("year-filter").value = currentYear;
  switchTab("reader");
  renderSections();
}}

function switchTab(tabName) {{
  const isReader = tabName === "reader";
  document.getElementById("reader-view").style.display = isReader ? "block" : "none";
  document.getElementById("analytics-view").style.display = isReader ? "none" : "block";
  document.getElementById("reader-filters").style.display = isReader ? "flex" : "none";
  document.getElementById("tab-reader").classList.toggle("active", isReader);
  document.getElementById("tab-analytics").classList.toggle("active", !isReader);
  if (!isReader) renderAnalytics();
}}

function resetFilters() {{
  currentFilter = "all";
  currentYear = "";
  currentQuery = "";
  document.getElementById("search-input").value = "";
  document.getElementById("year-filter").value = "";
  document.querySelectorAll("#reader-filters .filter-btn").forEach(b => b.classList.toggle("active", b.dataset.filter === "all"));
  renderSections();
}}

document.querySelectorAll("#reader-filters .filter-btn[data-filter]").forEach(btn => {{
  btn.addEventListener("click", () => {{
    currentFilter = btn.dataset.filter;
    document.querySelectorAll("#reader-filters .filter-btn[data-filter]").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    renderSections();
  }});
}});

document.getElementById("year-filter").addEventListener("change", e => {{
  currentYear = e.target.value;
  renderSections();
}});

document.getElementById("search-input").addEventListener("input", e => {{
  currentQuery = e.target.value;
  if (document.getElementById("reader-view").style.display === "none") {{
    switchTab("reader");
  }}
  renderSections();
}});

document.getElementById("reset-btn").addEventListener("click", resetFilters);
document.getElementById("tab-reader").addEventListener("click", () => switchTab("reader"));
document.getElementById("tab-analytics").addEventListener("click", () => switchTab("analytics"));

buildSidebar();
populateYearDropdown();
renderSections();
</script>
</body>
</html>
"""

out_html_path = os.path.join(HTML_DIR, "kentucky_constitution.html")
with open(out_html_path, "w", encoding="utf-8") as f:
    f.write(html_template)
    
print("Successfully built standalone interactive Kentucky Constitution HTML app:")
print(f"  {out_html_path}")
print(f"File size: {os.path.getsize(out_html_path) / 1024:.1f} KB")
