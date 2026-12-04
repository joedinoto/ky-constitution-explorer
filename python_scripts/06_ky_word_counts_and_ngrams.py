#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Dec  4 16:35:14 2026

@author: linuxlaptop
"""

import os
import re
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Constitution"
CSV_DIR = os.path.join(BASE_DIR, "output_csv")
SEC_CSV = os.path.join(CSV_DIR, "ky_constitution_sections.csv")

df = pd.read_csv(SEC_CSV).fillna("")

# Exclude repealed placeholder rows with empty body text when computing active text length
df["word_count"] = df["body_text"].apply(lambda t: len(re.findall(r"\b[a-zA-Z0-9'-]+\b", str(t))))
df["char_count"] = df["body_text"].apply(lambda t: len(str(t)))

active_df = df[df["word_count"] > 0].copy()

total_words = int(active_df["word_count"].sum())
mean_words = active_df["word_count"].mean()
median_words = active_df["word_count"].median()

print("=== Kentucky Constitution Word Count Summary ===")
print(f"Active non-empty sections:      {len(active_df)} (plus {len(df) - len(active_df)} repealed empty sections)")
print(f"Total words in Constitution:    {total_words:,}")
print(f"Average words per section:      {mean_words:.1f}")
print(f"Median words per section:       {median_words:.1f}")

print("\n=== Top 10 Longest Sections by Word Count ===")
longest = active_df.sort_values("word_count", ascending=False).head(10)
for _, r in longest.iterrows():
    title_short = str(r["section_title"])[:55]
    print(f"  {r['section_id']:<12} | {int(r['word_count']):>5,} words | {title_short}")

print("\n=== Word Volume by Department / Article ===")
dept_stats = (
    active_df.groupby("major_category", sort=False)
    .agg(sections=("section_id", "count"), total_words=("word_count", "sum"), avg_words=("word_count", "mean"))
    .sort_values("total_words", ascending=False)
)
for dept, r in dept_stats.iterrows():
    share = r["total_words"] / total_words * 100.0
    print(f"  {dept:<38} | {int(r['sections']):>3} secs | {int(r['total_words']):>6,} words ({share:>4.1f}%) | avg {r['avg_words']:>5.1f}")

# Helper to extract top n-grams using scikit-learn CountVectorizer
def get_top_ngrams(texts, ngram_range, stop_words=None, top_n=20):
    vec = CountVectorizer(
        ngram_range=ngram_range,
        stop_words=stop_words,
        token_pattern=r"\b[a-zA-Z]{2,}\b",
        lowercase=True,
    )
    X = vec.fit_transform(texts)
    counts = X.sum(axis=0).A1
    vocab = vec.get_feature_names_out()
    res = pd.DataFrame({"phrase": vocab, "count": counts}).sort_values("count", ascending=False).head(top_n)
    return res.reset_index(drop=True)

corpus = active_df["body_text"].tolist()

# 1. Content-only Bigrams & Trigrams (stopwords removed)
bi_content = get_top_ngrams(corpus, (2, 2), stop_words="english", top_n=20)
tri_content = get_top_ngrams(corpus, (3, 3), stop_words="english", top_n=20)

# 2. All-word Bigrams & Trigrams (including legal auxiliaries like 'shall be', 'general assembly')
bi_all = get_top_ngrams(corpus, (2, 2), stop_words=None, top_n=20)
tri_all = get_top_ngrams(corpus, (3, 3), stop_words=None, top_n=20)

print("\n=== Top 15 Content Bigrams (Stopwords Removed) ===")
print(bi_content.head(15).to_string(index=False))

print("\n=== Top 15 Content Trigrams (Stopwords Removed) ===")
print(tri_content.head(15).to_string(index=False))

print("\n=== Top 15 All-Word Trigrams (Exact Legal Phrases) ===")
print(tri_all.head(15).to_string(index=False))

# Export structured CSV outputs
df[["index_order", "major_category", "sub_category", "section_id", "section_title", "word_count", "char_count", "is_repealed", "amendment_count"]].to_csv(
    os.path.join(CSV_DIR, "ky_section_word_counts.csv"), index=False
)

phrases_export = pd.concat([
    bi_content.assign(type="bigram_content"),
    tri_content.assign(type="trigram_content"),
    bi_all.assign(type="bigram_all"),
    tri_all.assign(type="trigram_all"),
], ignore_index=True)
phrases_export.to_csv(os.path.join(CSV_DIR, "ky_top_phrases.csv"), index=False)

print(f"\nSaved word counts to: {os.path.join(CSV_DIR, 'ky_section_word_counts.csv')}")
print(f"Saved top phrases to: {os.path.join(CSV_DIR, 'ky_top_phrases.csv')}")
