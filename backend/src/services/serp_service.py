"""
serp_service.py
---------------
Fetches live product listings from Pakistani electronics stores using
SerpAPI Google search with site: targeting.
Images are fetched via a secondary Google Images call when organic
results don't include thumbnails (which is common for Pakistani stores).
"""

import httpx
import re
import json
from datetime import datetime, timezone

from backend.src.config.settings import SERP_API_KEY, SUPABASE_URL, SUPABASE_SERVICE_KEY
from backend.src.db.redis_client import r
from supabase import create_client

SERP_BASE_URL = "https://serpapi.com/search.json"
CACHE_TTL     = 60 * 60 * 6
CACHE_PREFIX  = "serp:v6:"
BATCH_SIZE    = 50

supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

STORE_NAME_MAP = {
    "daraz.pk":        "Daraz",
    "priceoye.pk":     "PriceOye",
    "telemart.pk":     "Telemart",
    "shophive.com":    "Shophive",
    "ishopping.pk":    "iShopping",
    "homeshopping.pk": "HomeShopping",
    "symbios.pk":      "Symbios",
    "goto.com.pk":     "Goto",
    "mega.pk":         "Mega",
    "czone.com.pk":    "Czone",
    "alfatah.com.pk":  "Al-Fatah",
    "paklap.com":      "Paklap",
    "hmb.com.pk":      "HMB",
    "audionic.pk":     "Audionic",
}

SITE_TARGETS_PRIMARY = (
    "site:daraz.pk OR site:priceoye.pk OR site:telemart.pk OR "
    "site:shophive.com OR site:ishopping.pk OR site:symbios.pk OR "
    "site:czone.com.pk OR site:mega.pk OR site:goto.com.pk OR "
    "site:homeshopping.pk"
)

SITE_TARGETS_SECONDARY = (
    "site:paklap.com OR site:hmb.com.pk OR site:audionic.pk OR "
    "site:alfatah.com.pk"
)

# ── Image cache: title → stable URL (in-process, resets on restart) ───────────
_image_cache: dict[str, str] = {}


def get_store_from_url(url: str) -> str | None:
    for domain, name in STORE_NAME_MAP.items():
        if domain in url:
            return name
    if ".pk" in url:
        match = re.search(r'https?://(?:www\.)?([^/]+)', url)
        if match:
            domain_part = match.group(1)
            fashion_signals = ["khaadi", "sapphire", "outfitters", "limelight",
                               "bonanza", "gulahmed", "alkaram", "bareeze", "nishat"]
            if any(sig in domain_part for sig in fashion_signals):
                return None
            return domain_part.replace(".pk", "").replace(".com", "").title()
    return None


def is_stable_image_url(url: str) -> bool:
    """Return True only if the URL is a real hosted image, not a temp SerpAPI link."""
    if not url or not url.startswith("http"):
        return False
    if "serpapi.com/searches" in url:
        return False
    return True


def fetch_image_for_title(title: str) -> str:
    """
    Fetch a stable product image URL using Google Images via SerpAPI.
    Uses a clean product title query (brand + model) for best results.
    Skips temporary serpapi.com/searches/* URLs.
    """
    # Strip common Pakistani store noise from title for cleaner image search
    clean = re.sub(
        r'(price in pakistan.*|compare.*|pta approved.*|with official.*|pakistan \d{4}.*)',
        '', title, flags=re.IGNORECASE
    ).strip()

    if len(clean) < 5:
        clean = title

    # Check in-process cache first
    if clean in _image_cache:
        return _image_cache[clean]

    try:
        res = httpx.get(SERP_BASE_URL, params={
            "engine":  "google_images",
            "q":       clean,
            "gl":      "pk",
            "hl":      "en",
            "num":     5,
            "api_key": SERP_API_KEY,
        }, timeout=12)
        data = res.json()
        for img_result in data.get("images_results", []):
            # Prefer original > thumbnail, skip serpapi temp URLs
            for field in ["original", "thumbnail"]:
                url = img_result.get(field, "")
                if is_stable_image_url(url):
                    _image_cache[clean] = url
                    return url
    except Exception as e:
        print(f"[SerpAPI] Image fetch failed for '{clean[:40]}': {e}")

    return ""


def extract_image_from_result(result: dict) -> str:
    """Try to get image from organic result fields first (faster, no extra API call)."""
    # Direct thumbnail
    thumb = result.get("thumbnail", "").strip()
    if is_stable_image_url(thumb):
        return thumb

    # pagemap fields
    pagemap = result.get("pagemap", {})
    for field in ["cse_image", "cse_thumbnail"]:
        items = pagemap.get(field, [])
        if isinstance(items, list) and items:
            src = items[0].get("src", "").strip()
            if is_stable_image_url(src):
                return src

    product_schema = pagemap.get("product", [])
    if isinstance(product_schema, list) and product_schema:
        img = product_schema[0].get("image", "").strip()
        if is_stable_image_url(img):
            return img

    # inline_images
    for img_item in result.get("inline_images", []):
        for field in ["original", "thumbnail"]:
            src = img_item.get(field, "").strip()
            if is_stable_image_url(src):
                return src

    return ""


def extract_price_from_text(text: str) -> int | None:
    if not text:
        return None
    patterns = [
        r'Rs\.?\s*([\d,]+)(?:\.\d{2})?',
        r'PKR\s*([\d,]+)(?:\.\d{2})?',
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


def extract_price_from_structured(result_item: dict) -> int | None:
    if "price" in result_item:
        digits = "".join(c for c in str(result_item["price"]) if c.isdigit())
        if digits:
            val = int(digits)
            if 500 <= val <= 1_000_000:
                return val
    for block in [result_item.get("rich_snippet", {}), result_item.get("detected_extensions", {})]:
        if isinstance(block, dict):
            for key in ["price", "amount", "value"]:
                if key in block:
                    digits = "".join(c for c in str(block[key]) if c.isdigit())
                    if digits:
                        val = int(digits)
                        if 500 <= val <= 1_000_000:
                            return val
    return None


def is_electronics_title(title: str) -> bool:
    title_lower = title.lower()
    electronics_signals = [
        "mobile", "phone", "laptop", "tablet", "ipad", "iphone", "samsung",
        "earbuds", "headphone", "headset", "speaker", "smartwatch", "watch",
        "charger", "powerbank", "power bank", "keyboard", "mouse", "monitor",
        "router", "wifi", "camera", "gaming", "console", "processor", "ram",
        "ssd", "hard drive", "graphics card", "gpu", "cpu", "redmi", "realme",
        "infinix", "tecno", "oppo", "vivo", "xiaomi", "nokia", "lenovo", "hp",
        "dell", "asus", "acer", "jbl", "sony", "audionic", "ronin", "anker",
        "baseus", "logitech", "huawei", "oneplus", "motorola", "pixel",
    ]
    return any(signal in title_lower for signal in electronics_signals)


def fetch_from_serpapi(query: str, site_targets: str) -> list[dict]:
    full_query = f"{query.strip()} price in pakistan ({site_targets})"
    params = {
        "engine":  "google",
        "q":       full_query,
        "gl":      "pk",
        "hl":      "en",
        "num":     30,
        "api_key": SERP_API_KEY,
    }
    print(f"[SerpAPI] Searching: {query}")
    try:
        response = httpx.get(SERP_BASE_URL, params=params, timeout=20)
        data = response.json()
    except Exception as e:
        print(f"[SerpAPI] Request failed: {e}")
        return []
    if "error" in data:
        print(f"[SerpAPI] API error: {data['error']}")
        return []
    results = data.get("organic_results") or []
    print(f"[SerpAPI] Raw results: {len(results)}")
    return results


def parse_results(results: list[dict]) -> list[dict]:
    products = []

    for result in results:
        url     = result.get("link") or ""
        title   = (result.get("title") or "").strip()
        snippet = result.get("snippet") or ""

        if not title or not url:
            continue

        store = get_store_from_url(url)
        if not store:
            continue

        if not is_electronics_title(title):
            continue

        # Try organic result fields first (no extra API call)
        image_url = extract_image_from_result(result)

        # Fallback: Google Images search for a stable URL
        if not image_url:
            image_url = fetch_image_for_title(title)
            if image_url:
                print(f"[SerpAPI] Image via Google Images: {title[:50]}")
            else:
                print(f"[SerpAPI] No image found for: {title[:50]}")

        # Price extraction
        price = extract_price_from_structured(result)

        if not price:
            rich = result.get("rich_snippet") or {}
            for section in [rich.get("top") or {}, rich.get("bottom") or {}]:
                for ext in (section.get("extensions") or []):
                    price = extract_price_from_text(str(ext))
                    if price:
                        break
                if price:
                    break

        if not price:
            price = extract_price_from_text(snippet)

        if not price:
            price = extract_price_from_text(title)

        if not price:
            for sitelink in (result.get("sitelinks") or {}).get("inline") or []:
                price = extract_price_from_text(sitelink.get("snippet") or "")
                if price:
                    break

        products.append({
            "title":           title,
            "price":           price or 0,
            "store":           store,
            "image_url":       image_url,
            "product_url":     url,
            "availability":    "In Stock",
            "last_scraped_at": datetime.now(timezone.utc).isoformat(),
        })

    stores = {p["store"] for p in products}
    print(f"[SerpAPI] Parsed {len(products)} products from {len(stores)} stores: {stores}")
    return products


def save_serp_results(products: list[dict]) -> int:
    if not products:
        return 0
    to_save = [p for p in products if p.get("price") and p["price"] > 0]
    if not to_save:
        return 0
    saved = 0
    for i in range(0, len(to_save), BATCH_SIZE):
        batch = to_save[i: i + BATCH_SIZE]
        try:
            result = supabase.table("products").upsert(batch, on_conflict="product_url").execute()
            saved += len(result.data) if result.data else len(batch)
        except Exception as e:
            print(f"[SerpAPI] Save batch failed: {e}")
    print(f"[SerpAPI] Saved {saved} products to DB")
    return saved


def fetch_serp_products(query: str, parsed: dict) -> list[dict]:
    cache_key = f"{CACHE_PREFIX}{query.lower().strip()}"
    cached = r.get(cache_key)
    if cached:
        print(f"[SerpAPI] Cache HIT: {query}")
        try:
            return json.loads(cached)
        except Exception:
            pass

    print(f"[SerpAPI] Cache MISS: {query}")
    raw_results = fetch_from_serpapi(query, SITE_TARGETS_PRIMARY)
    products = parse_results(raw_results)

    if products:
        save_serp_results(products)
        try:
            r.setex(cache_key, CACHE_TTL, json.dumps(products, default=str))
        except Exception as e:
            print(f"[SerpAPI] Redis write failed: {e}")
    else:
        print(f"[SerpAPI] No products returned for: {query}")

    return products


def serp_gap_fill(query: str, parsed: dict, existing_count: int) -> list[dict]:
    return fetch_serp_products(query, parsed)