"""
Fetch author metadata (keywords, citations, h-index) from OpenAlex for authors in author_keywords.tsv.
Requires: requests, pandas. Network access must be available when you run this locally.
Set OPENALEX_MAILTO env var to your email for polite access.
"""

import os
import time
import csv
import requests
import pandas as pd

MAILTO = os.getenv("OPENALEX_MAILTO", "ydmiao@cmu.edu")
BASE = "https://api.openalex.org/authors"

# input file with an 'author' column
AUTHOR_FILE = "author_keywords.tsv"
OUT_FILE = "author_metadata_openalex.tsv"

# rate limit: ~1–2 QPS to be polite
SLEEP = 0.6

def best_match(results, name):
    if not results:
        return None
    # simple heuristic: exact (case-insensitive) first, else top cited_by_count
    exact = [r for r in results if r.get("display_name", "").lower() == name.lower()]
    if exact:
        return max(exact, key=lambda r: r.get("cited_by_count", 0))
    return max(results, key=lambda r: r.get("cited_by_count", 0))

def fetch_author(name):
    params = {"search": name, "mailto": MAILTO}
    try:
        r = requests.get(BASE, params=params, timeout=15)
        r.raise_for_status()
    except Exception as e:
        print(f"[error] {name}: {e}")
        return None
    data = r.json()
    res = data.get("results", [])
    match = best_match(res, name)
    if not match:
        return None
    concepts = sorted(match.get("x_concepts", []), key=lambda c: c.get("score", 0), reverse=True)
    top_concepts = [c.get("display_name", "") for c in concepts[:10]]
    insts = [a.get("institution", {}).get("display_name", "") for a in match.get("last_known_institution", [])] if isinstance(match.get("last_known_institution"), list) else [match.get("last_known_institution", {}).get("display_name", "")] if isinstance(match.get("last_known_institution"), dict) else []
    return {
        "query_name": name,
        "openalex_id": match.get("id", ""),
        "display_name": match.get("display_name", ""),
        "works_count": match.get("works_count", ""),
        "cited_by_count": match.get("cited_by_count", ""),
        "h_index": match.get("h_index", ""),
        "affiliations": "; ".join([i for i in insts if i]),
        "concepts": "; ".join(top_concepts),
    }

def main():
    df = pd.read_csv(AUTHOR_FILE, sep="\t")
    names = df["author"].dropna().unique().tolist()
    rows = []
    for i, name in enumerate(names, 1):
        res = fetch_author(name)
        if res:
            rows.append(res)
        else:
            rows.append({
                "query_name": name,
                "openalex_id": "",
                "display_name": "",
                "works_count": "",
                "cited_by_count": "",
                "h_index": "",
                "affiliations": "",
                "concepts": "",
            })
        if i % 20 == 0:
            print(f"Processed {i}/{len(names)}")
        time.sleep(SLEEP)

    cols = ["query_name", "openalex_id", "display_name", "works_count", "cited_by_count", "h_index", "affiliations", "concepts"]
    with open(OUT_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(f"Wrote {len(rows)} rows to {OUT_FILE}")

if __name__ == "__main__":
    main()
