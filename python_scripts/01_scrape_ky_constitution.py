#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Dec  4 08:25:09 2026

@author: linuxlaptop
"""

import os
import re
import time
import urllib.parse
import requests
import random
import pandas as pd
from bs4 import BeautifulSoup

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Constitution"
PDF_DIR = os.path.join(BASE_DIR, "pdfs")
CSV_DIR = os.path.join(BASE_DIR, "output_csv")
HTML_DIR = os.path.join(BASE_DIR, "output_html")
SCRIPTS_DIR = os.path.join(BASE_DIR, "python_scripts")

for d in (PDF_DIR, CSV_DIR, HTML_DIR, SCRIPTS_DIR):
    os.makedirs(d, exist_ok=True)

INDEX_URL = "https://apps.legislature.ky.gov/law/constitution"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
}

print(f"Fetching Kentucky Constitution index from: {INDEX_URL}")
resp = requests.get(INDEX_URL, headers=HEADERS, timeout=30)
resp.raise_for_status()

soup = BeautifulSoup(resp.text, "html.parser")

current_major = "PREAMBLE"
current_sub = ""
records = []
seen_urls = set()

for el in soup.find_all(["h2", "h3", "h4", "h5", "a"]):
    if el.name in ("h2", "h3", "h4", "h5"):
        htxt = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
        if not htxt or "CONSTITUTION OF KENTUCKY" in htxt.upper() or "INCLUDES AMENDMENTS" in htxt.upper():
            continue
        if htxt in ("About", "Calendars", "Miscellaneous"):
            break  # Reached page footer

        clean_heading = re.sub(r"\s*-\s*Section\s+[\w\s]+$", "", htxt, flags=re.IGNORECASE).strip()
        if clean_heading.isupper():
            current_major = clean_heading
            current_sub = ""
        else:
            current_sub = clean_heading

    elif el.name == "a":
        href = el.get("href", "").strip()
        if "viewconstitution?rsn=" not in href.lower():
            continue

        full_url = urllib.parse.urljoin(INDEX_URL, href)
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        link_text = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
        parent_text = re.sub(r"\s+", " ", el.parent.get_text(" ", strip=True)).strip() if el.parent else link_text
        raw_line = parent_text if len(parent_text) >= len(link_text) else link_text

        # Parse 'Section 1 ... Rights of life...' or 'Preamble' / 'Bill of Rights' / 'Schedule and Ordinance'
        m_sec = re.match(r"^(Section\s+[0-9]+[A-Z]?)\s*(?:\.\.\.\s*)?(.*)$", raw_line, flags=re.IGNORECASE)
        if m_sec:
            sec_id = m_sec.group(1).strip()
            sec_title = m_sec.group(2).strip()
        else:
            sec_id = link_text
            sec_title = raw_line

        # Extract rsn integer ID from query string
        parsed_q = urllib.parse.parse_qs(urllib.parse.urlparse(full_url).query)
        rsn_id = parsed_q.get("rsn", [""])[0]

        idx_num = len(records)
        safe_name = re.sub(r"[^A-Za-z0-9]+", "_", sec_id).strip("_")
        pdf_filename = f"{idx_num:03d}_{safe_name}.pdf"

        records.append({
            "index_order": idx_num,
            "rsn_id": rsn_id,
            "major_category": current_major,
            "sub_category": current_sub,
            "section_id": sec_id,
            "section_title": sec_title,
            "pdf_url": full_url,
            "pdf_filename": pdf_filename,
        })

df_idx = pd.DataFrame(records)
idx_csv_path = os.path.join(CSV_DIR, "ky_constitution_index.csv")
df_idx.to_csv(idx_csv_path, index=False)

print(f"Extracted {len(df_idx)} Kentucky Constitution PDF entries into: {idx_csv_path}")
print("\nSample entries:")
print(df_idx[["index_order", "major_category", "sub_category", "section_id", "pdf_filename"]].head(10).to_string(index=False))

# Download all PDFs
print(f"\nDownloading {len(df_idx)} PDFs into {PDF_DIR}...")
downloaded = 0
skipped = 0
failed = []

for _, row in df_idx.iterrows():
    out_pdf = os.path.join(PDF_DIR, row["pdf_filename"])
    if os.path.isfile(out_pdf) and os.path.getsize(out_pdf) > 500:
        skipped += 1
        continue
    try:
        r = requests.get(row["pdf_url"], headers=HEADERS, timeout=30)
        r.raise_for_status()
        with open(out_pdf, "wb") as f:
            f.write(r.content)
        downloaded += 1
        if downloaded % 30 == 0:
            print(f"  Downloaded {downloaded} new PDFs...")
        time.sleep(random.uniform(1.5, 2.5)) # Polite pause between requests
    except Exception as exc:
        failed.append((row["section_id"], row["pdf_url"], str(exc)))

print(f"\nDownload complete: {downloaded} newly downloaded, {skipped} already present, {len(failed)} failed.")
if failed:
    print("Failed downloads:")
    for f in failed[:10]:
        print(" -", f)
