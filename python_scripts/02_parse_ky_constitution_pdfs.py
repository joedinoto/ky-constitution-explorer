#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Dec  4 08:45:55 2026

@author: linuxlaptop
"""

import os
import re
import pdfplumber
import pandas as pd

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Constitution"
PDF_DIR = os.path.join(BASE_DIR, "pdfs")
CSV_DIR = os.path.join(BASE_DIR, "output_csv")

IDX_CSV = os.path.join(CSV_DIR, "ky_constitution_index.csv")
df_idx = pd.read_csv(IDX_CSV)

sections_out = []
history_events = []

for _, row in df_idx.iterrows():
    pdf_path = os.path.join(PDF_DIR, row["pdf_filename"])
    rsn_num = int(row["rsn_id"])

    # Extract full text across all pages of the local PDF
    full_pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for p in pdf.pages:
            txt = p.extract_text() or ""
            if txt.strip():
                full_pages.append(txt)

    raw_text = "\n".join(full_pages)

    # Separate body text from 'Text as Ratified on:' and 'History:' metadata footers
    ratified_on = ""
    history_text = ""

    m_hist = re.search(r"\bHistory:\s*(.+)$", raw_text, flags=re.DOTALL | re.IGNORECASE)
    if m_hist:
        history_text = re.sub(r"\s+", " ", m_hist.group(1)).strip()
        body_part = raw_text[: m_hist.start()].strip()
    else:
        body_part = raw_text.strip()

    m_rat = re.search(r"\bText as Ratified on:\s*(.+)$", body_part, flags=re.DOTALL | re.IGNORECASE)
    if m_rat:
        ratified_on = re.sub(r"\s+", " ", m_rat.group(1)).strip()
        body_part = body_part[: m_rat.start()].strip()

    lines = [l.strip() for l in body_part.splitlines() if l.strip()]

    # Extract exact section_id and title directly from the PDF's own header line(s)
    first_line = lines[0] if lines else str(row["section_id"]).strip()
    m_pdf_sec = re.match(r"^(Section\s+[0-9]+[A-Z]?)\b\.?\s*(.*)$", first_line, flags=re.IGNORECASE)

    if m_pdf_sec:
        clean_sec_id = f"Section {m_pdf_sec.group(1).split()[1].upper()}"
        rem_first = m_pdf_sec.group(2).strip()
        lines = lines[1:]
        # In LRC section PDFs, the descriptive title appears immediately after 'Section X' (either on the same line or line 2)
        if rem_first:
            clean_title = rem_first
        elif lines:
            clean_title = lines[0]
            lines = lines[1:]
        else:
            clean_title = clean_sec_id
    else:
        # Preamble, Bill of Rights, Schedule and Ordinance
        raw_id_fallback = str(row["section_id"]).strip()
        if "schedule" in raw_id_fallback.lower() or "schedule" in first_line.lower():
            clean_sec_id = "Schedule and Ordinance"
            clean_title = "Schedule and Ordinance"
        elif "bill of rights" in raw_id_fallback.lower() or "bill of rights" in first_line.lower():
            clean_sec_id = "Bill of Rights"
            clean_title = "Bill of Rights"
        else:
            clean_sec_id = "Preamble"
            clean_title = "Preamble"
        if lines and lines[0].upper() in ("PREAMBLE", "BILL OF RIGHTS", "SCHEDULE"):
            lines = lines[1:]

    clean_body = "\n".join(lines).strip()

    is_repealed = bool(re.search(r"\brepealed\b", f"{clean_title} {history_text} {clean_body[:120]}", flags=re.IGNORECASE))
    is_never_amended = "not yet amended" in history_text.lower()

    # Parse semicolon-delimited clauses inside History:
    sec_events = []
    if not is_never_amended and history_text:
        clauses = [c.strip() for c in history_text.split(";") if c.strip()]
        for cl in clauses:
            cl_low = cl.lower()
            if "original version ratified" in cl_low:
                continue

            if "repeal" in cl_low:
                ev_type = "Repealed"
            elif "reenact" in cl_low:
                ev_type = "Reenacted"
            elif any(w in cl_low for w in ("creation", "adopted", "created", "enacted", "added")):
                ev_type = "Added/Created"
            else:
                ev_type = "Amended"

            m_rat_yr = re.search(
                r"\b(?:ratified|approved|effective)\b[^0-9]{0,25}\b(189[2-9]|19[0-9]{2}|20[0-2][0-9])\b",
                cl,
                flags=re.IGNORECASE,
            )
            m_lead_yr = re.match(r"^(?:The\s+)?(189[2-9]|19[0-9]{2}|20[0-2][0-9])\b", cl, flags=re.IGNORECASE)
            m_any_yr = re.search(r"\b(189[2-9]|19[0-9]{2}|20[0-2][0-9])\b", cl)

            yr = None
            if m_rat_yr:
                yr = int(m_rat_yr.group(1))
            elif m_lead_yr:
                yr = int(m_lead_yr.group(1))
            elif m_any_yr:
                yr = int(m_any_yr.group(1))

            if yr is not None:
                sec_events.append((yr, ev_type, cl))

    # Fallback if repealed year appears in title or body
    if is_repealed and not sec_events:
        m_rep_yr = re.search(r"\b(189[2-9]|19[0-9]{2}|20[0-2][0-9])\b", f"{clean_title} {history_text} {clean_body[:120]}")
        if m_rep_yr:
            yr = int(m_rep_yr.group(1))
            sec_events.append((yr, "Repealed", clean_title))

    for yr, ev_type, cl in sec_events:
        history_events.append({
            "index_order": int(row["index_order"]),
            "section_id": clean_sec_id,
            "section_title": clean_title,
            "major_category": str(row["major_category"]),
            "sub_category": str(row["sub_category"]) if pd.notna(row["sub_category"]) else "",
            "event_type": ev_type,
            "year": yr,
            "clause_excerpt": cl,
            "full_history": history_text,
        })

    unique_years = sorted({yr for yr, _, _ in sec_events})

    sections_out.append({
        "index_order": int(row["index_order"]),
        "rsn_id": rsn_num,
        "major_category": str(row["major_category"]),
        "sub_category": str(row["sub_category"]) if pd.notna(row["sub_category"]) else "",
        "section_id": clean_sec_id,
        "section_title": clean_title,
        "is_repealed": is_repealed,
        "is_never_amended": is_never_amended,
        "amendment_count": len(sec_events),
        "amendment_years": ", ".join(str(y) for y in unique_years),
        "ratified_on": ratified_on,
        "history_text": history_text,
        "body_text": clean_body,
        "pdf_url": row["pdf_url"],
    })

df_sec = pd.DataFrame(sections_out)
df_hist = pd.DataFrame(history_events)

sec_csv = os.path.join(CSV_DIR, "ky_constitution_sections.csv")
hist_csv = os.path.join(CSV_DIR, "ky_amendment_history.csv")
sec_json = os.path.join(CSV_DIR, "ky_constitution_sections.json")

df_sec.to_csv(sec_csv, index=False)
df_hist.to_csv(hist_csv, index=False)
df_sec.to_json(sec_json, orient="records", indent=2)

print("=== Kentucky Constitution Reconciled Parsing Summary ===")
print(f"Total sections parsed:          {len(df_sec)}")
print(f"Never amended since 1891:       {int(df_sec['is_never_amended'].sum())}")
print(f"Amended, Added, or Repealed:    {int((~df_sec['is_never_amended']).sum())}")
print(f"Total historical actions found: {len(df_hist)}")
print(f"Repealed sections:              {int(df_sec['is_repealed'].sum())}")
print(f"Sections modified 2+ times:     {int((df_sec['amendment_count'] >= 2).sum())}")

if not df_hist.empty:
    print("\n=== Top 12 Years by Constitutional Amendments / Repeals / Additions ===")
    top_yrs = df_hist.groupby(["year", "event_type"]).size().unstack(fill_value=0)
    top_yrs["Total_Actions"] = top_yrs.sum(axis=1)
    print(top_yrs.sort_values("Total_Actions", ascending=False).head(12).to_string())

    print("\n=== Most Frequently Modified Sections (2+ Actions) ===")
    multi = df_sec[df_sec["amendment_count"] >= 2].sort_values(["amendment_count", "index_order"], ascending=[False, True])
    print(multi[["section_id", "section_title", "amendment_count", "amendment_years"]].to_string(index=False))

unparsed_mod = df_sec[(~df_sec["is_never_amended"]) & (df_sec["amendment_count"] == 0)]
print(f"\nModified sections with 0 parsed years: {len(unparsed_mod)}")
if not unparsed_mod.empty:
    print(unparsed_mod[["section_id", "history_text"]].to_string(index=False))
