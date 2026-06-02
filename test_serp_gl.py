"""
test_serp_query_format.py
--------------------------
Tests different query formats to find which gets the most prices
extracted from SerpAPI snippets.

Run with:
    python3 test_serp_query_format.py

Change TEST_PRODUCT to test different products.
"""

import httpx
import re
import os
from dotenv import load_dotenv

load_dotenv()

SERP_API_KEY  = os.getenv("SERP_API_KEY")
SERP_BASE_URL = "https://serpapi.com/search.json"

SITE_TARGETS = (
    "site:daraz.pk OR site:priceoye.pk OR site:telemart.pk OR "
    "site:shophive.com OR site:ishopping.pk OR site:symbios.pk OR "
    "site:czone.com.pk OR site:mega.pk OR site:goto.com.pk OR "
    "site:homeshopping.pk"
)

TEST_PRODUCT = "samsung galaxy s25"

# All the query formats we want to compare
QUERY_FORMATS = [
    ("{product} ({sites})",                          "bare query"),
    ("{product} price ({sites})",                    "+ price"),
    ("{product} price in pakistan ({sites})",        "+ price in pakistan"),
    ("{product} buy online pakistan ({sites})",      "+ buy online pakistan"),
    ("{product} Rs ({sites})",                       "+ Rs"),
    ("{product} PKR ({sites})",                      "+ PKR"),
]


def extract_price(text: str) -> int | None:
    if not text:
        return None
    patterns = [
        r'Rs\.?\s*([\d,]+)',
        r'PKR\s*([\d,]+)',
        r'([\d,]+)\s*PKR',
        r'Price[:\s]+([\d,]+)',
        r'[\u20a8]\s*([\d,]+)',
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            try:
                val = int(m.group(1).replace(",", ""))
                if 500 <= val <= 1_000_000:
                    return val
            except ValueError:
                continue
    return None


def fetch(full_query: str) -> list[dict]:
    params = {
        "engine":  "google",
        "q":       full_query,
        "gl":      "pk",
        "hl":      "en",
        "num":     10,
        "api_key": SERP_API_KEY,
    }
    try:
        response = httpx.get(SERP_BASE_URL, params=params, timeout=20)
        data = response.json()
        if "error" in data:
            print(f"  API Error: {data['error']}")
            return []
        return data.get("organic_results") or []
    except Exception as e:
        print(f"  Request failed: {e}")
        return []


def score(results: list[dict]) -> tuple[int, int]:
    """Returns (with_price, total)"""
    with_price = 0
    for r in results:
        snippet = r.get("snippet") or ""
        title   = r.get("title") or ""
        if extract_price(snippet) or extract_price(title):
            with_price += 1
    return with_price, len(results)


def main():
    if not SERP_API_KEY:
        print("ERROR: SERP_API_KEY not set.")
        return

    print(f"\nProduct: \"{TEST_PRODUCT}\"")
    print(f"{'='*65}")
    print(f"  {'Format':<40} {'Hits':>5}  {'Total':>5}  {'Rate':>6}")
    print(f"  {'-'*40} {'-'*5}  {'-'*5}  {'-'*6}")

    results_by_format = []

    for fmt, label in QUERY_FORMATS:
        full_query = fmt.format(product=TEST_PRODUCT, sites=SITE_TARGETS)
        results    = fetch(full_query)
        hits, total = score(results)
        rate       = int(hits / total * 100) if total else 0
        results_by_format.append((label, hits, total, rate, results))
        print(f"  {label:<40} {hits:>5}  {total:>5}  {rate:>5}%")

    # Winner
    best = max(results_by_format, key=lambda x: (x[1], x[3]))
    print(f"\n{'='*65}")
    print(f"  WINNER: \"{best[0]}\"  —  {best[1]}/{best[2]} prices ({best[3]}%)")
    print(f"{'='*65}")

    # Show snippets for the winner so you can verify quality
    print(f"\n  Sample results for winning format:")
    for r in best[4][:5]:
        title   = (r.get("title") or "")[:55]
        snippet = (r.get("snippet") or "")[:90]
        price   = extract_price(r.get("snippet","")) or extract_price(r.get("title",""))
        print(f"\n    Title  : {title}")
        print(f"    Price  : Rs. {price:,}" if price else "    Price  : NO PRICE")
        print(f"    Snippet: {snippet}")

    print()


if __name__ == "__main__":
    main()