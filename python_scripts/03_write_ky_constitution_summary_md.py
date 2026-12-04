#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Dec  4 09:01:34 2026

@author: linuxlaptop
"""

import os
import re
import pandas as pd

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Constitution"
CSV_DIR = os.path.join(BASE_DIR, "output_csv")
MD_PATH = os.path.join(BASE_DIR, "KY_CONSTITUTION_SUMMARY.md")

SEC_CSV = os.path.join(CSV_DIR, "ky_constitution_sections.csv")
HIST_CSV = os.path.join(CSV_DIR, "ky_amendment_history.csv")

df_sec = pd.read_csv(SEC_CSV).fillna("")
df_hist = pd.read_csv(HIST_CSV).fillna("")

# Normalize proposal-only Ky. Acts years to voter ratification years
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

# Compute exact counts
total_sec = len(df_sec)
never_amended = int(df_sec["is_never_amended"].sum())
modified_sec = total_sec - never_amended
total_actions = len(df_hist)

# Identify true repealed sections (excluding Section 61 which was repealed in 1919 and reenacted in 1935)
sec_events_map = {}
for _, r in df_hist.iterrows():
    sec_events_map.setdefault(int(r["index_order"]), []).append(str(r["event_type"]))

true_repealed_mask = []
for _, r in df_sec.iterrows():
    idx = int(r["index_order"])
    evs = sec_events_map.get(idx, [])
    has_reenact = "Reenacted" in evs
    is_rep = bool(re.search(r"\(Repealed\b", str(r["section_title"]), flags=re.IGNORECASE)) or (
        ("Repealed" in evs) and not has_reenact
    )
    true_repealed_mask.append(is_rep)

df_sec["true_repealed"] = true_repealed_mask
repealed_count = int(df_sec["true_repealed"].sum())
multi_count = int((df_sec["amendment_count"] >= 2).sum())

# Department breakdown table
dept_rows = []
for dept, grp in df_sec.groupby("major_category", sort=False):
    tot_d = len(grp)
    mod_d = int((~grp["is_never_amended"]).sum())
    rep_d = int(grp["true_repealed"].sum())
    pct_d = (mod_d / tot_d * 100.0) if tot_d else 0.0
    dept_rows.append(f"| **{dept}** | {tot_d} | {mod_d} ({pct_d:.1f}%) | {rep_d} |")
dept_table_md = "\n".join(dept_rows)

# Top revision years table
yr_grp = df_hist.groupby(["ratification_year", "event_type"]).size().unstack(fill_value=0)
for col in ("Amended", "Repealed", "Added/Created", "Reenacted"):
    if col not in yr_grp.columns:
        yr_grp[col] = 0
yr_grp["Total_Actions"] = yr_grp[["Amended", "Repealed", "Added/Created", "Reenacted"]].sum(axis=1)
top_yrs = yr_grp.sort_values(["Total_Actions", "ratification_year"], ascending=[False, False]).head(12)

yr_rows = []
for yr, r in top_yrs.iterrows():
    yr_rows.append(
        f"| **{int(yr)}** | {int(r['Amended'])} | {int(r['Repealed'])} | {int(r['Added/Created'])} | {int(r['Reenacted'])} | **{int(r['Total_Actions'])}** |"
    )
yr_table_md = "\n".join(yr_rows)

# Multi-modified sections table
multi_df = df_sec[df_sec["amendment_count"] >= 2].sort_values(["amendment_count", "index_order"], ascending=[False, True])
multi_rows = []
for _, r in multi_df.iterrows():
    idx = int(r["index_order"])
    yrs_norm = sorted(df_hist[df_hist["index_order"] == idx]["ratification_year"].unique().tolist())
    yrs_str = ", ".join(str(y) for y in yrs_norm)
    title_clean = str(r["section_title"]).rstrip(".")
    multi_rows.append(f"| **{r['section_id']}** | {title_clean} | **{int(r['amendment_count'])}** | {yrs_str} |")
multi_table_md = "\n".join(multi_rows)

md_content = f"""# Constitution of Kentucky (1891–2026): Structure & Amendment History

**As of:** December 4, 2026  
**Source:** Kentucky Legislative Research Commission (`apps.legislature.ky.gov/law/constitution`, including amendments ratified on or before November 3, 2026)

---

## 1. Executive Overview

Kentucky has operated under **four state constitutions** since statehood in 1792—adopted in **1792**, **1799**, **1850**, and the current Constitution ratified on **August 3, 1891** (and revised **September 28, 1891**).

Extracting and auditing all **277 individual documents** published by the Legislative Research Commission (`Preamble`, `Bill of Rights`, `Section 1` through `Section 263`, and `Schedule and Ordinance`) reveals the following baseline metrics:

| Constitutional Metric | Count | Share / Notes |
| :--- | ---: | :--- |
| **Total Sections & Articles** | **{total_sec}** | `Preamble`, `Bill of Rights`, 274 numbered sections (`§ 1`–`§ 263`), and `Schedule and Ordinance` |
| **Unchanged Since 1891** | **{never_amended}** | **{never_amended / total_sec * 100:.1f}%** of the Constitution retains its original 1891 text |
| **Amended, Added, or Repealed** | **{modified_sec}** | **{modified_sec / total_sec * 100:.1f}%** of sections have been altered since 1891 |
| **Total Historical Actions** | **{total_actions}** | Individual amendments, repeals, additions, and reenactments recorded in LRC `History` notes |
| **Currently Repealed Sections** | **{repealed_count}** | Sections removed via constitutional amendment (`1975`, `1992`, `1994`, `2000`, `2002`, and `§ 226A` in `1935`) |
| **Sections Modified 2+ Times** | **{multi_count}** | Sections amended, reversed, or reenacted multiple times since 1891 |

---

## 2. Structural Breakdown by Department & Subject Area

The Kentucky Constitution is organized into **16 major topical divisions** (including the Preamble and Schedule). Modification rates vary sharply across departments—from the **Bill of Rights** (where 24 of 27 entries remain untouched since 1891) to **The Judicial Department** (completely restructured in 1975) and **Corporations** (where 10 of 19 sections were repealed in 2002):

| Department / Subject Division | Total Entries | Modified / Repealed | Currently Repealed |
| :--- | ---: | ---: | ---: |
{dept_table_md}

---

## 3. Most Active Revision Years (1891–2026)

Rather than changing evenly year by year, Kentucky's constitutional history is shaped by **major structural overhaul packages** approved by voters:

| Ratification Year | Amended | Repealed | Added / Created | Reenacted | Total Actions | Major Historical Focus |
| :---: | ---: | ---: | ---: | ---: | ---: | :--- |
{yr_table_md}

### Key Constitutional Reform Milestones
1. **1975 Judicial Article Overhaul (`33` actions):** Established Kentucky's unified Court of Justice (`Supreme Court`, `Court of Appeals`, `Circuit Court`, and `District Court`), replacing Sections 109–124 and repealing 17 obsolete court and justice-of-the-peace sections (`§§ 125–139, 141, 143`).
2. **1992 Executive Branch Reform (`20` actions):** Allowed the Governor, Lieutenant Governor, and statewide constitutional officers to run for **two consecutive four-year terms** (previously limited to one term), paired the Governor and Lieutenant Governor on a single slate, abolished the Railroad Commission/Superintendent of Public Instruction constitutional offices (`§§ 83, 94` repealed), and updated 18 executive sections.
3. **2002 Corporate Modernization (`12` actions):** Repealed 10 obsolete 19th-century corporate restrictions (`§§ 191–194, 198, 200, 202–203, 207–208`) and updated corporate governance provisions.
4. **1994 Municipal Home Rule (`6` actions):** Repealed the rigid six-class city classification system (`§ 156`) and enacted `§§ 156A` and `156B` authorizing municipal home rule.
5. **2000 Annual Legislative Sessions (`5` actions):** Amended `§§ 36` and `42` (along with related provisions) to establish annual General Assembly sessions (30 legislative days in odd years, 60 legislative days in even years) instead of biennial sessions.

---

## 4. Sections Amended or Reversed Multiple Times (`2+` Changes)

Only **{multi_count} sections** have been modified more than once since 1891. **Section 170** (property tax exemptions—including homestead exemptions for seniors and veterans) leads all sections with **6 separate amendments**:

| Section | Subject | Total Changes | Ratification Years |
| :--- | :--- | ---: | :--- |
{multi_table_md}

### Notable Reversals & Repeals
* **Prohibition Enacted & Repealed (`Section 226A` & `Section 61`):** Kentucky voters ratified statewide Prohibition (`Section 226A`, repealing local-option `Section 61` by implication) in **1919**, then reversed course in **1935** by repealing `Section 226A` and reenacting `Section 61`.
* **Lotteries & Charitable Gaming (`Section 226`):** Originally banned all lotteries in 1891; amended in **1988** to authorize the Kentucky Lottery and again in **1992** to permit charitable lotteries and gift enterprises.
* **Voter Qualifications (`Section 145`):** Amended in **1955** (lowering the voting age to 18) and amended again in **2024** (explicitly specifying U.S. citizenship as a requirement to vote in Kentucky elections).

---

## 5. Project Files & Deliverables

* **`pdfs/`** — All **277 official LRC section PDFs** (`000_Preamble.pdf` through `276_Schedule_and_Ordinance.pdf`).
* **`output_csv/ky_constitution_sections.csv`** & **`ky_constitution_sections.json`** — Complete structured text, ratification dates, repeal flags, and history notes for all 277 entries.
* **`output_csv/ky_amendment_history.csv`** — Normalized event-level log of all **120 historical constitutional actions** (`1891–2026`).
* **`python_scripts/01_scrape_ky_constitution.py`** — LRC index scraper and PDF downloader.
* **`python_scripts/02_parse_ky_constitution_pdfs.py`** — Offline PDF text and historical clause parser.
* **`python_scripts/03_write_ky_constitution_summary_md.py`** — Generator for this summary report (`KY_CONSTITUTION_SUMMARY.md`).
"""

with open(MD_PATH, "w", encoding="utf-8") as f:
    f.write(md_content.strip() + "\n")
print(f"Successfully generated Kentucky Constitution summary Markdown at:\n  {MD_PATH}")
