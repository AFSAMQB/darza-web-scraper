"""
scraper.py
-----------
Core Daraz scraping logic, separated from the web app so it's easy to
test on its own and easy to reuse.

Same approach as before: Daraz's search page has a hidden JSON API.
Adding "?ajax=true" to the search URL makes Daraz return clean JSON
instead of a full rendered webpage.
"""

import requests
import json
import time
import random
from typing import Optional

BASE_SEARCH_URL = "https://www.daraz.pk/catalog/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


def fetch_search_page(query: str, page: int = 1) -> Optional[dict]:
    """Calls Daraz's internal search API and returns parsed JSON, or None on failure."""
    params = {"ajax": "true", "q": query, "page": page}
    try:
        resp = requests.get(BASE_SEARCH_URL, params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, json.JSONDecodeError) as e:
        print(f"[!] Failed to fetch page {page}: {e}")
        return None


def extract_fields(item: dict) -> dict:
    """Pulls the fields we care about out of one product entry in the JSON."""
    item_url = item.get("itemUrl", "")
    if item_url.startswith("//"):
        item_url = "https:" + item_url

    image_url = item.get("image", "")
    if image_url.startswith("//"):
        image_url = "https:" + image_url

    return {
        "name": item.get("name", "N/A"),
        "price": item.get("priceShow") or item.get("price", "N/A"),
        "original_price": item.get("originalPriceShow", ""),
        "rating": item.get("ratingScore", "N/A"),
        "review_count": item.get("review", "0"),
        "brand": item.get("brandName", "N/A"),
        "location": item.get("location", "N/A"),
        "image": image_url or "N/A",
        "product_url": item_url or "N/A",
    }


def search_daraz(query: str, max_pages: int = 1) -> list[dict]:
    """Searches Daraz for `query` and returns a list of product dicts."""
    all_products = []

    for page in range(1, max_pages + 1):
        data = fetch_search_page(query, page)
        if not data:
            break

        items = data.get("mods", {}).get("listItems", [])
        if not items:
            print(f"[i] No more results found after page {page - 1}.")
            break

        all_products.extend(extract_fields(item) for item in items)
        print(f"[i] Page {page}: found {len(items)} products.")

        # Small polite delay so we don't hammer the server with rapid requests
        time.sleep(random.uniform(1.0, 2.0))

    return all_products


def get_seller_name(product_url: str) -> str:
    """
    Best-effort: visits a single product page and tries to pull the seller name.
    Fragile by nature (depends on Daraz's page structure) - used only for a
    limited number of products in the web app to keep response times reasonable.
    """
    if not product_url or product_url == "N/A":
        return "N/A"

    try:
        resp = requests.get(product_url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        html = resp.text

        marker = "g_config.pdpData = "
        if marker in html:
            start = html.index(marker) + len(marker)
            end = html.index(";</script>", start)
            page_data = json.loads(html[start:end])
            seller = (
                page_data.get("seller", {}).get("sellerName")
                or page_data.get("seller", {}).get("name")
            )
            if seller:
                return seller
        return "Not listed"
    except Exception:
        return "Not available"