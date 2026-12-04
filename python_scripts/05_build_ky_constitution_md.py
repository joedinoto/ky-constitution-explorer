#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Dec  4 13:01:18 2026

@author: linuxlaptop
"""

import os
import re
import pandas as pd

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Constitution"
CSV_DIR = os.path.join(BASE_DIR, "output_csv")
OUT_MD = os.path.join(BASE_DIR, "kentucky_constitution.md")

SEC_CSV = os.path.join(CSV_DIR, "ky_constitution_sections.csv")
HIST_CSV = os.path.join(CSV_DIR, "ky_amendment_history.csv")

df_sec = pd.read_csv(SEC_CSV).fillna("")
df_hist = pd.read_csv(HIST_CSV).fillna("")

# Map normalized ratification years per section
sec_years_map = {}
sec_events_map = {}
if not df_hist.empty:
    yr_col = "ratification_year" if "ratification_year" in df_hist.columns else "year"
    for _, r in df_hist.iterrows():
        idx = int(r["index_order"])
        ry = int(r[yr_col])
        sec_years_map.setdefault(idx, set()).add(ry)
        sec_events_map.setdefault(idx, []).append((ry, str(r["event_type"])))

# Build lookup of valid section anchors ('1' -> 'section-1', '26A' -> 'section-26a')
valid_anchors = {}
records = []

for _, r in df_sec.iterrows():
    idx = int(r["index_order"])
    sec_id = str(r["section_id"]).strip()
    title_str = str(r["section_title"]).strip()
    anchor = "section-preamble" if sec_id.lower() == "preamble" else re.sub(r"[^a-zA-Z0-9]+", "-", sec_id.lower()).strip("-")

    m_num = re.match(r"^Section\s+([0-9]+[A-Z]?)$", sec_id, flags=re.IGNORECASE)
    if m_num:
        valid_anchors[m_num.group(1).upper()] = anchor

    evs = sec_events_map.get(idx, [])
    yrs = sorted(sec_years_map.get(idx, set()))
    has_reenact = any(ev == "Reenacted" for _, ev in evs)
    is_rep = bool(re.search(r"\(Repealed\b", title_str, flags=re.IGNORECASE)) or (
        any(ev == "Repealed" for _, ev in evs) and not has_reenact
    )

    records.append({
        "index_order": idx,
        "anchor": anchor,
        "major_category": str(r["major_category"]).strip(),
        "sub_category": str(r["sub_category"]).strip(),
        "section_id": sec_id,
        "section_title": title_str,
        "is_repealed": is_rep,
        "is_never_amended": bool(r["is_never_amended"]),
        "amendment_count": len(evs),
        "amendment_years": yrs,
        "ratified_on": str(r["ratified_on"]).strip(),
        "history_text": str(r["history_text"]).strip(),
        "body_text": str(r["body_text"]).strip(),
        "pdf_url": str(r["pdf_url"]).strip(),
    })

def linkify_sections(text):
    def _repl(match):
        num = match.group(2).upper()
        if num in valid_anchors:
            return f"[{match.group(0)}](#{valid_anchors[num]})"
        return match.group(0)
    return re.sub(r"\b(Section|Sec\.)\s+([0-9]+[A-Z]?)\b", _repl, text, flags=re.IGNORECASE)

# 1. Build Hierarchical Table of Contents
toc_lines = [
    "# Constitution of Kentucky (1891–2026)",
    "",
    "**Ratified:** August 3, 1891 (revised September 28, 1891) &bull; **Includes amendments ratified on or before November 3, 2026**  ",
    "**Companion Files:** [Executive Summary & Amendment Analysis](KY_CONSTITUTION_SUMMARY.md) &bull; [Word Count & Phrase Analysis](KY_CONSTITUTION_TEXT_ANALYSIS.md) &bull; [Citation Network & Tone Analysis](KY_CONSTITUTION_NETWORK_AND_TONE.md) &bull; [Interactive Constitution Reader](output_html/kentucky_constitution.html)",
    "",
    "---",
    "",
    "## Table of Contents",
    "",
]

last_major = None
last_sub = None

for rec in records:
    if rec["major_category"] != last_major:
        last_major = rec["major_category"]
        last_sub = None
        toc_lines.append(f"### {rec['major_category']}")
    if rec["sub_category"] and rec["sub_category"] != last_sub:
        last_sub = rec["sub_category"]
        toc_lines.append(f"#### {rec['sub_category']}")

    status_tag = ""
    if rec["is_repealed"]:
        yrs_s = ", ".join(str(y) for y in rec["amendment_years"])
        status_tag = f" *(Repealed {yrs_s})*" if yrs_s else " *(Repealed)*"
    elif rec["amendment_count"] >= 2:
        yrs_s = ", ".join(str(y) for y in rec["amendment_years"])
        status_tag = f" *(Modified {rec['amendment_count']}×: {yrs_s})*"
    elif not rec["is_never_amended"] and rec["amendment_years"]:
        yrs_s = ", ".join(str(y) for y in rec["amendment_years"])
        status_tag = f" *(Amended {yrs_s})*"

    toc_anchor = f'<a id="toc-{rec["anchor"]}"></a>'
    if rec["section_title"] and rec["section_title"] != rec["section_id"]:
        toc_lines.append(f"- {toc_anchor}[**{rec['section_id']}**](#{rec['anchor']}) — {rec['section_title']}{status_tag}")
    else:
        toc_lines.append(f"- {toc_anchor}[**{rec['section_id']}**](#{rec['anchor']}){status_tag}")


    # if rec["section_title"] and rec["section_title"] != rec["section_id"]:
    #     toc_lines.append(f"- [**{rec['section_id']}**](#{rec['anchor']}) — {rec['section_title']}{status_tag}")
    # else:
    #     toc_lines.append(f"- [**{rec['section_id']}**](#{rec['anchor']}){status_tag}")

# 2. Build Full Constitutional Text Body
body_lines = [
    "",
    "---",
    "",
    "## Full Text of the Constitution",
    "",
]

last_major = None
last_sub = None

for rec in records:
    if rec["major_category"] != last_major:
        last_major = rec["major_category"]
        last_sub = None
        body_lines.extend([
            "---",
            "",
            f"## {rec['major_category']}",
            "",
        ])
    if rec["sub_category"] and rec["sub_category"] != last_sub:
        last_sub = rec["sub_category"]
        body_lines.extend([
            f"### {rec['sub_category']}",
            "",
        ])

    # Explicit HTML anchor tag guarantees exact jump targets across all Markdown viewers
    heading_text = (
        f"{rec['section_id']} — {rec['section_title']}"
        if rec["section_title"] and rec["section_title"] != rec["section_id"]
        else rec["section_id"]
    )
    body_lines.append(f'<a id="{rec["anchor"]}"></a>')
    body_lines.append(f"#### {heading_text}")
    body_lines.append("")

    # Status badge line
    if rec["is_repealed"]:
        yrs_s = ", ".join(str(y) for y in rec["amendment_years"])
        body_lines.append(f"> **Status:** Repealed ({yrs_s})")
    elif rec["is_never_amended"]:
        body_lines.append("> **Status:** Original 1891 Text (Unamended)")
    else:
        yrs_s = ", ".join(str(y) for y in rec["amendment_years"])
        body_lines.append(f"> **Status:** Modified ({rec['amendment_count']}× — {yrs_s})")
    body_lines.append("")

    # Legal text with clickable internal cross-references
    if rec["body_text"]:
        for para in rec["body_text"].splitlines():
            p_clean = para.strip()
            if p_clean:
                body_lines.append(linkify_sections(p_clean))
                body_lines.append("")
    else:
        body_lines.append("*(Section text repealed.)*")
        body_lines.append("")

    # Ratification & LRC History metadata
    rat_str = rec["ratified_on"] if rec["ratified_on"] else "August 3, 1891, and revised September 28, 1891."
    hist_str = linkify_sections(rec["history_text"]) if rec["history_text"] else "Not yet amended."
    body_lines.append(f"- **Ratified On:** {rat_str}")
    body_lines.append(f"- **History:** {hist_str}")
    body_lines.append(
    f"- **Source PDF:** [Official LRC PDF]({rec['pdf_url']}) &bull; "
    f"[↑ Back to TOC Entry](#toc-{rec['anchor']}) &bull; "
    f"[⤒ Top of TOC](#table-of-contents)"
)

    #body_lines.append(f"- **Source PDF:** [Official LRC PDF]({rec['pdf_url']}) &bull; [↑ Back to Table of Contents](#table-of-contents)")
    body_lines.append("")

full_md = "\n".join(toc_lines + body_lines).strip() + "\n"
with open(OUT_MD, "w", encoding="utf-8") as f:
    f.write(full_md)

print("Successfully generated master Kentucky Constitution Markdown edition:")
print(f"  {OUT_MD}")
print(f"File size: {os.path.getsize(OUT_MD) / 1024:.1f} KB")
