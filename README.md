# Constitution of Kentucky (1891–2026) — Interactive Explorer & Corpus Analysis

The full text of the **Constitution of Kentucky** as of **December 4, 2026**, along with detailed analysis, is available in this repository.

## Live Editions & Repository Links

* **[Interactive Constitution Reader & Amendment Analytics (`kentucky_constitution.html`)](https://joedinoto.github.io/ky-constitution-explorer/output_html/kentucky_constitution.html)** — Features a sidebar TOC, search, and analytics.
* **[Rendered Master Markdown Edition (`kentucky_constitution_md.html`)](https://joedinoto.github.io/ky-constitution-explorer/output_html/kentucky_constitution_md.html)** — Dynamic web view with hierarchical TOC and anchors.
* **[Project Landing Hub](https://joedinoto.github.io/ky-constitution-explorer/)** — Central portal linking to all web tools and reports.
* **[GitHub Repository](https://github.comjoedinoto/ky-constitution-explorer)** — Source code, datasets, and documentation.

## Scraping & Data-Organization Challenges

Compiling the corpus from the Kentucky Legislative Research Commission (`apps.legislature.ky.gov/law/constitution`) involved overcoming several technical hurdles:

1. **Extensionless PDF Endpoints:** Links pointed to dynamic queries (`ViewConstitution?rsn=<id>`) rather than `.pdf` files, requiring direct inspection of HTTP `Content-Type` headers (`application/pdf`).
2. **Container Markup Bleed-Over:** Shared HTML containers (`<div class="col-md-12">`) risked assigning title data from a container's first section to all subsequent sections; parsing internal PDF headers by unique `rsn_id` resolved this.
3. **Reconciling Proposal vs. Ratification Years:** Legislative histories varied between explicit ratification dates and session-only `Ky. Acts` citations, requiring semicolon-splitting and normalization.
4. **Distinguishing Repeals and Reenactments:** Simple text searches for "repealed" misclassified provisions like Section 61 (repealed during Prohibition, then reenacted in 1935), which required tracking chronological event sequences.
5. **Mobile UI and Static Anchors:** Custom close buttons, touch-friendly splitters, and dual anchor tags (`toc-section-X` and `section-X`) were implemented to bridge mobile ergonomics and static Markdown limitations.

---

## Repository Structure

* **`index.html` & `output_html/`** — Web apps, interactive network graphs (`ky_self_reference_network.html`), and rendered HTML files.
* **`kentucky_constitution.md` & Markdown Reports** — Master text and analyses (`KY_CONSTITUTION_SUMMARY.md`, `KY_CONSTITUTION_TEXT_ANALYSIS.md`, `KY_CONSTITUTION_NETWORK_AND_TONE.md`).
* **`output_csv/` & `pdfs/`** — Cleaned CSV/JSON datasets and archived LRC PDFs (`000_Preamble.pdf` through `276_Schedule_and_Ordinance.pdf`).
* **`python_scripts/`** — Full Python scraping and NLP processing pipeline (`01_scrape_ky_constitution.py` through `07_ky_citation_network_and_tone.py`).
