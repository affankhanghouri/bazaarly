"""
search_service.py
-----------------
Bazaarly search pipeline — electronics gadgets only.

Pipeline:
  parse → enrich → DB candidates (title + attributes) → intent filter → score
  → if quality low, SerpAPI fallback → merge → intent filter + score
  → group → interleave by store → recommendations → cache

FIXES APPLIED:
  - [HIGH] ID type mismatch: fetch_attributes_for_products() now uses str keys
    throughout. Previously cast to int, which broke all UUID-based lookups and
    caused every product to get empty attributes (no spec bonuses, no attr_match).
  - [LOW]  Removed dead serp_gap_fill import — it was an alias in serp_service.py
    that just called fetch_serp_products anyway; the fallback could never work
    if the primary import had already failed.
  - [DESIGN] Removed redundant merge_results() call at the top of run_pipeline().
    all_products is already merged before being passed in from search_products().
"""

import json
import re
from typing import Any

from backend.src.db.supabase_client import supabase
from backend.src.db.redis_client import r
from backend.src.services.query_parser import parse_query
from backend.src.services.product_grouping_service import group_similar_products
from backend.src.services.recommendation_service import add_recommendations
from backend.src.services.trust_service import add_trust_label

try:
    from backend.src.services.serp_service import fetch_serp_products  # type: ignore
except Exception:
    fetch_serp_products = None  # type: ignore


CACHE_TTL             = 60 * 60 * 4   # 4 hours
CACHE_VERSION         = "v15"         # bump when ranking/filtering logic changes
MIN_MATCH_SCORE       = 30
MAX_RESULTS           = 40


# ── Electronics category knowledge ────────────────────────────────────────────
# Only electronics. No fashion, no home, no beauty, no grocery.

ELECTRONICS_CATEGORIES = {
    "mobile", "laptop", "tablet", "earbuds", "headphones", "smartwatch",
    "charger", "powerbank", "speaker", "keyboard", "mouse", "monitor",
    "router", "camera", "gaming",
}

# Category synonyms — what the user might say vs what the category is called
CATEGORY_SYNONYMS: dict[str, list[str]] = {
    "earbuds":    ["earbuds", "earbud", "earphones", "handsfree", "tws", "airbuds", "airpods", "buds"],
    "headphones": ["headphones", "headphone", "headset", "earphones", "handsfree", "over-ear", "on-ear"],
    "mobile":     ["mobile", "mobiles", "phone", "phones", "smartphone", "smartphones", "handset"],
    "smartwatch": ["smartwatch", "smart watch", "watch", "watches", "band", "wearable", "fitness band"],
    "charger":    ["charger", "chargers", "adapter", "adapters", "charging", "gan charger", "wall charger"],
    "powerbank":  ["powerbank", "power bank", "power-bank", "portable charger", "portable battery"],
    "laptop":     ["laptop", "laptops", "notebook", "notebooks", "macbook", "ultrabook"],
    "tablet":     ["tablet", "tablets", "ipad", "tab", "android tablet"],
    "speaker":    ["speaker", "speakers", "bluetooth speaker", "soundbar", "woofer", "portable speaker"],
    "keyboard":   ["keyboard", "keyboards", "mechanical keyboard", "wireless keyboard"],
    "mouse":      ["mouse", "mice", "computer mouse", "gaming mouse", "wireless mouse"],
    "monitor":    ["monitor", "monitors", "display", "screen", "led monitor", "gaming monitor"],
    "router":     ["router", "routers", "wifi router", "wi-fi router", "modem router"],
    "camera":     ["camera", "cameras", "dslr", "webcam", "mirrorless", "action camera"],
    "gaming":     ["gaming", "console", "playstation", "xbox", "gaming mouse", "gaming keyboard",
                   "gaming headset", "gaming monitor", "controller"],
}

# Title terms that confirm a category when DB category is missing
CATEGORY_TITLE_TERMS: dict[str, list[str]] = {
    "earbuds":    ["earbud", "earbuds", "buds", "tws", "airpod", "airpods", "airbuds",
                   "earphone", "earphones", "handsfree", "in-ear"],
    "headphones": ["headphone", "headphones", "headset", "over-ear", "on-ear"],
    "mobile":     ["mobile", "phone", "smartphone", "iphone", "galaxy", "redmi", "infinix",
                   "tecno", "oppo", "vivo", "realme", "pixel", "oneplus", "motorola", "nokia"],
    "smartwatch": ["smartwatch", "smart watch", "band", "wearable", "fitness band", "fitness tracker"],
    "charger":    ["charger", "adapter", "charging", "gan", "wall charger", "fast charger",
                   "wireless charger", "pd charger"],
    "powerbank":  ["powerbank", "power bank", "portable charger", "portable battery"],
    "laptop":     ["laptop", "notebook", "macbook", "thinkpad", "elitebook", "inspiron",
                   "vivobook", "zenbook", "ideapad", "chromebook", "ultrabook"],
    "tablet":     ["tablet", "ipad", "tab", "android tablet"],
    "speaker":    ["speaker", "soundbar", "woofer", "subwoofer", "bluetooth speaker"],
    "keyboard":   ["keyboard", "mechanical keyboard"],
    "mouse":      ["mouse", "gaming mouse"],
    "monitor":    ["monitor", "display", "led monitor", "gaming monitor"],
    "router":     ["router", "wifi router", "wi-fi router"],
    "camera":     ["camera", "dslr", "webcam", "mirrorless", "action camera", "dashcam"],
    "gaming":     ["gaming mouse", "gaming keyboard", "gaming headset", "gaming monitor",
                   "gaming chair", "controller", "gamepad", "playstation", "xbox", "ps4", "ps5"],
}

STOPWORDS = {
    "best", "cheap", "cheapest", "price", "prices", "pakistan", "pk", "online", "original",
    "official", "new", "latest", "good", "under", "below", "less", "than", "above", "over",
    "with", "for", "and", "the", "in", "on", "buy", "show", "find", "me", "rs", "pkr",
    "trusted", "genuine", "deal", "deals", "sale", "discount", "review", "compare",
}

# Brand aliases — covers common misspellings and sub-brands
BRAND_ALIASES: dict[str, list[str]] = {
    "apple":    ["apple", "iphone", "ipad", "macbook", "airpods", "airpod"],
    "iphone":   ["iphone", "apple"],
    "samsung":  ["samsung", "galaxy"],
    "xiaomi":   ["xiaomi", "redmi", "mi"],
    "redmi":    ["redmi", "xiaomi"],
    "realme":   ["realme"],
    "infinix":  ["infinix"],
    "tecno":    ["tecno"],
    "oppo":     ["oppo"],
    "vivo":     ["vivo"],
    "itel":     ["itel"],
    "nokia":    ["nokia", "hmd"],
    "oneplus":  ["oneplus", "1+"],
    "hp":       ["hp", "hewlett"],
    "dell":     ["dell"],
    "asus":     ["asus"],
    "acer":     ["acer"],
    "lenovo":   ["lenovo", "thinkpad", "ideapad"],
    "audionic": ["audionic"],
    "ronin":    ["ronin"],
    "jbl":      ["jbl"],
    "sony":     ["sony"],
    "anker":    ["anker"],
    "baseus":   ["baseus"],
    "logitech": ["logitech"],
    "redragon": ["redragon"],
}


# ── Utilities ──────────────────────────────────────────────────────────────────

def get_price(product: dict) -> int:
    try:
        price = int(product.get("price") or 0)
        return price if price > 0 else 999_999_999
    except Exception:
        return 999_999_999


def normalise_text(text: Any) -> str:
    text = str(text or "").lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9+\s\-.]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_word(word: Any) -> str:
    return normalise_text(word).replace(",", "").strip()


def safe_str_id(val) -> str | None:
    """
    Return the product ID as a string, or None if not present.
    Supabase stores IDs as UUID strings — never cast to int.
    Previously this was safe_int_id() which caused all attribute
    lookups to silently miss because UUIDs can't be cast to int.
    """
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def contains_any(text: str, terms: list[str]) -> bool:
    text = normalise_text(text)
    return any(normalise_text(term) in text for term in terms if term)


def query_tokens(query: str) -> list[str]:
    return [t for t in normalise_text(query).split() if t and len(t) > 1]


def infer_category_from_query(query: str) -> str | None:
    q = normalise_text(query)
    # Longer/more specific categories first to avoid false matches
    ordered = sorted(CATEGORY_TITLE_TERMS.keys(), key=len, reverse=True)
    for category in ordered:
        if contains_any(q, CATEGORY_TITLE_TERMS[category]):
            return category
    return None


def enrich_parsed(parsed: dict, original_query: str) -> dict:
    """Fill gaps in parsed output using direct query analysis."""
    data = dict(parsed or {})
    q = normalise_text(original_query)

    # Infer missing category from query text
    if not data.get("category"):
        inferred = infer_category_from_query(original_query)
        if inferred:
            data["category"] = inferred

    # Hard overrides for common Apple products
    if "iphone" in q:
        data["brand"]    = data.get("brand") or "apple"
        data["category"] = "mobile"

    if "airpod" in q or "airpods" in q:
        data["brand"]    = data.get("brand") or "apple"
        data["category"] = "earbuds"

    if "macbook" in q:
        data["brand"]    = data.get("brand") or "apple"
        data["category"] = "laptop"

    if "ipad" in q:
        data["brand"]    = data.get("brand") or "apple"
        data["category"] = "tablet"

    # Redmi is a Xiaomi sub-brand — both names appear in titles
    if data.get("brand") == "redmi":
        data["brand"] = "xiaomi"

    # Pull RAM/storage/battery out of features list if parser put them there
    # and the dedicated fields are empty — keeps attribute matching working
    for feature in list(data.get("features") or []):
        f = clean_word(feature)
        if not data.get("ram") and re.search(r"\d+\s?gb\s?ram", f):
            data["ram"] = re.sub(r"\s", "", re.search(r"\d+gb", f).group(0))
        if not data.get("storage") and re.search(r"\d+\s?(gb|tb)\s?storage", f):
            m = re.search(r"\d+\s?(gb|tb)", f)
            if m:
                data["storage"] = re.sub(r"\s", "", m.group(0))
        if not data.get("battery") and re.search(r"\d+\s?mah", f):
            m = re.search(r"\d+mah|\d+\s?mah", f)
            if m:
                data["battery"] = re.sub(r"\s", "", m.group(0))

    return data


def is_specific_query(parsed: dict, original_query: str) -> bool:
    """
    True when the user gave enough constraints that weak matches should be dropped.
    Examples:
      ronin               → not specific — show all Ronin products
      earbuds             → category intent only — filtered but still broad
      ronin earbuds       → specific (brand + category)
      iphone 15 pro       → specific (brand + model)
      laptop 8gb under 80k → specific (category + spec + price)
    """
    q_tokens = [t for t in query_tokens(original_query) if t not in STOPWORDS]
    has_brand    = bool(parsed.get("brand"))
    has_category = bool(parsed.get("category"))
    has_spec     = bool(parsed.get("ram") or parsed.get("storage") or
                        parsed.get("battery") or parsed.get("screen_size"))
    has_price    = bool(parsed.get("max_price") or parsed.get("min_price"))
    has_model    = bool(extract_model_terms(parsed, original_query))

    components = sum([has_brand, has_category, has_spec, has_price, has_model])
    return components >= 2 or len(q_tokens) >= 2


# ── Attribute helpers ──────────────────────────────────────────────────────────

def has_attribute_query(parsed: dict) -> bool:
    """True when the user specified tech specs we can match against product_attributes."""
    return bool(
        parsed.get("ram")
        or parsed.get("storage")
        or parsed.get("battery")
        or parsed.get("screen_size")
        or parsed.get("connectivity")
        or any(
            any(spec in clean_word(f) for spec in ["gb", "tb", "mah", "inch", "mp"])
            for f in (parsed.get("features") or [])
        )
    )


def build_attribute_filters(parsed: dict) -> list[tuple[str, str]]:
    """Build (key, value) pairs to query product_attributes table."""
    filters: list[tuple[str, str]] = []

    if parsed.get("ram"):
        filters.append(("ram", clean_word(parsed["ram"])))

    if parsed.get("storage"):
        filters.append(("storage", clean_word(parsed["storage"])))

    if parsed.get("battery"):
        filters.append(("battery", clean_word(parsed["battery"])))

    if parsed.get("screen_size"):
        filters.append(("screen_size", clean_word(parsed["screen_size"])))

    for conn in (parsed.get("connectivity") or []):
        filters.append(("connectivity", clean_word(conn)))

    for feature in (parsed.get("features") or []):
        f = clean_word(feature)
        if re.search(r"\d+gb\s?ram", f):
            val = re.sub(r"\s", "", re.search(r"\d+gb", f).group(0))
            filters.append(("ram", val))
        elif re.search(r"\d+(gb|tb)\s?storage", f):
            m = re.search(r"\d+(gb|tb)", f)
            if m:
                filters.append(("storage", re.sub(r"\s", "", m.group(0))))
        elif "mah" in f:
            filters.append(("battery", f.replace(" ", "")))
        elif "inch" in f:
            filters.append(("screen_size", f.replace(" ", "")))

    # De-duplicate
    seen = set()
    unique = []
    for item in filters:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    return unique


# ── DB search ──────────────────────────────────────────────────────────────────

def build_candidate_terms(parsed: dict, original_query: str) -> list[str]:
    terms: list[str] = []

    for key in ["brand", "category", "model"]:
        value = parsed.get(key)
        if value:
            terms.append(str(value))

    terms.extend(str(x) for x in (parsed.get("keywords") or []))
    terms.extend(str(x) for x in (parsed.get("features") or []))
    terms.extend(query_tokens(original_query))

    # Also add brand aliases so "iphone" finds "apple" products and vice versa
    brand = clean_word(parsed.get("brand") or "")
    if brand and brand in BRAND_ALIASES:
        terms.extend(BRAND_ALIASES[brand])

    cleaned = []
    for term in terms:
        term = clean_word(term)
        if not term or len(term) < 2 or term in STOPWORDS:
            continue
        if term not in cleaned:
            cleaned.append(term)

    return cleaned[:15]


def search_by_title(parsed: dict, original_query: str) -> list[dict]:
    """
    Broad title-based DB search. Intentionally collects wider candidates;
    strict filtering happens later in passes_required_intent().
    """
    terms = build_candidate_terms(parsed, original_query)
    if not terms:
        return []

    max_price = parsed.get("max_price")
    min_price = parsed.get("min_price")

    try:
        db_query   = supabase.table("products").select("*")
        or_filters = [f"title.ilike.%{term}%" for term in terms]
        if or_filters:
            db_query = db_query.or_(",".join(or_filters))

        if max_price:
            db_query = db_query.lte("price", int(max_price))
        if min_price:
            db_query = db_query.gte("price", int(min_price))

        result   = db_query.limit(150).execute()
        products = result.data or []
        print(f"[Search] Title candidates ({terms}): {len(products)}")
        return products

    except Exception as e:
        print(f"[Search] Title search failed: {e}")
        return []


def search_by_attributes(parsed: dict) -> list[dict]:
    """Find products matching specific tech specs (RAM, storage, battery, etc.)"""
    filters = build_attribute_filters(parsed)
    if not filters:
        return []

    # FIX: use str sets — product_ids in product_attributes are UUID strings
    matching_sets: list[set[str]] = []

    for key, value in filters:
        try:
            result = (
                supabase
                .table("product_attributes")
                .select("product_id")
                .eq("key", key)
                .eq("value", value)
                .execute()
            )
            ids = {str(row["product_id"]) for row in (result.data or [])}
            if ids:
                matching_sets.append(ids)
        except Exception as e:
            print(f"[Search] Attribute filter failed key={key} value={value}: {e}")

    if not matching_sets:
        return []

    matched_ids = matching_sets[0].intersection(*matching_sets[1:]) if len(matching_sets) > 1 else matching_sets[0]
    if not matched_ids:
        return []

    try:
        db_query = supabase.table("products").select("*").in_("id", list(matched_ids))

        max_price = parsed.get("max_price")
        min_price = parsed.get("min_price")
        if max_price:
            db_query = db_query.lte("price", int(max_price))
        if min_price:
            db_query = db_query.gte("price", int(min_price))

        result   = db_query.limit(150).execute()
        products = result.data or []
        for product in products:
            product["attr_match"] = True

        print(f"[Search] Attribute candidates ({filters}): {len(products)}")
        return products

    except Exception as e:
        print(f"[Search] Attribute product fetch failed: {e}")
        return []


def fetch_products_by_urls(urls: list[str]) -> list[dict]:
    clean_urls = [url for url in urls if url]
    if not clean_urls:
        return []

    try:
        result = (
            supabase
            .table("products")
            .select("*")
            .in_("product_url", clean_urls)
            .execute()
        )
        return result.data or []
    except Exception as e:
        print(f"[Search] Fetch by URLs failed: {e}")
        return []


def merge_results(*result_lists: list[dict]) -> list[dict]:
    seen_urls = set()
    seen_ids  = set()
    merged    = []

    for result_list in result_lists:
        for product in result_list or []:
            url = product.get("product_url") or ""
            # FIX: use str IDs — UUIDs cannot be cast to int
            pid = safe_str_id(product.get("id"))

            if url and url in seen_urls:
                continue
            if pid is not None and pid in seen_ids:
                continue

            if url:
                seen_urls.add(url)
            if pid is not None:
                seen_ids.add(pid)
            merged.append(product)

    return merged


def fetch_attributes_for_products(product_ids: list[str]) -> dict[str, dict[str, list[str]]]:
    """
    Batch-fetch all attributes for a list of product IDs.

    FIX: Signature changed from list[int] → list[str], and the returned map
    is now keyed by str instead of int. Previously every lookup missed because
    Supabase product_id is a UUID string but we were casting to int.
    SERP products with no DB ID are simply excluded (no ID → no attributes,
    which is correct — they haven't been backfilled).
    """
    # Only query for products that actually have a DB ID (SERP-only products don't)
    valid_ids = [pid for pid in product_ids if pid]
    if not valid_ids:
        return {}

    try:
        result = (
            supabase
            .table("product_attributes")
            .select("product_id, key, value")
            .in_("product_id", valid_ids)
            .execute()
        )

        # FIX: key the map by str, matching how products store their IDs
        attrs_map: dict[str, dict[str, list[str]]] = {}
        for row in (result.data or []):
            pid   = str(row["product_id"])
            key   = row["key"]
            value = row["value"]
            attrs_map.setdefault(pid, {}).setdefault(key, []).append(value)

        return attrs_map

    except Exception as e:
        print(f"[Search] Batch attribute fetch failed: {e}")
        return {}


# ── Intent matching ────────────────────────────────────────────────────────────

def build_search_terms(parsed: dict, original_query: str) -> list[str]:
    terms = []

    for key in ["brand", "category", "model"]:
        value = parsed.get(key)
        if value:
            terms.append(str(value))

    terms.extend(str(x) for x in (parsed.get("keywords") or []))
    terms.extend(str(x) for x in (parsed.get("features") or []))
    terms.extend(query_tokens(original_query))

    cleaned = []
    for term in terms:
        term = clean_word(term)
        if term and len(term) > 1 and term not in STOPWORDS and term not in cleaned:
            cleaned.append(term)
    return cleaned


def extract_model_terms(parsed: dict, original_query: str) -> list[str]:
    """
    Extract model-like terms that must appear in the product title.
    e.g. "iphone 15" → ["15"], "redmi note 14" → ["note14"], "ronin r640" → ["r640"]
    """
    max_price = str(parsed.get("max_price") or "")
    min_price = str(parsed.get("min_price") or "")
    category  = clean_word(parsed.get("category") or "")

    # Use model field from parser first
    if parsed.get("model"):
        raw_model = clean_word(parsed["model"])
        # Split into tokens so "16 pro max" → ["16", "pro", "max"]
        model_tokens = [t for t in raw_model.split() if t and t not in STOPWORDS]
        return model_tokens if model_tokens else []

    tokens      = query_tokens(original_query)
    model_terms: list[str] = []

    for token in tokens:
        t = clean_word(token)
        if not t or t in STOPWORDS:
            continue
        if t == max_price or t == min_price:
            continue

        # Pattern: letter(s) + digits (r640, s25, a15, note14, etc.)
        if re.match(r"^[a-z]{1,5}[- ]?\d{1,5}[a-z]*$", t):
            model_terms.append(t.replace("-", ""))
            continue

        # Plain number as model (iphone 15, galaxy 24, etc.)
        if t.isdigit() and category in ["mobile", "tablet", "laptop", "smartwatch"]:
            if t not in [max_price, min_price]:
                model_terms.append(t)

    # Catch "iphone 15 pro max" pattern
    q = normalise_text(original_query)
    iphone_model = re.search(r"\biphone\s+(\d{1,2})(?:\s*(pro|max|plus|mini|ultra))?\b", q)
    if iphone_model:
        model_terms.append(iphone_model.group(1))
        if iphone_model.group(2):
            model_terms.append(iphone_model.group(2))

    unique = []
    for term in model_terms:
        if term and term not in unique:
            unique.append(term)
    return unique


def category_matches(product: dict, category: str, product_attrs: dict) -> bool:
    if not category:
        return True

    category  = clean_word(category)
    title     = normalise_text(product.get("title") or "")
    db_cat    = normalise_text(product.get("category") or "")
    cat_values = [normalise_text(x) for x in CATEGORY_SYNONYMS.get(category, [category])]

    # DB category is strongest signal
    if db_cat and any(cat == db_cat or cat in db_cat or db_cat in cat for cat in cat_values):
        return True

    # Title fallback
    title_terms = CATEGORY_TITLE_TERMS.get(category, [])
    if title_terms and contains_any(title, title_terms):
        return True

    return False


def brand_matches(product: dict, parsed: dict, original_query: str) -> bool:
    brand = clean_word(parsed.get("brand") or "")
    if not brand:
        return True

    title = normalise_text(product.get("title") or "")
    q     = normalise_text(original_query)

    # Apple product-family handling — be strict about which product line
    if brand in ["apple", "iphone"]:
        if "iphone" in q:
            return "iphone" in title
        if "ipad" in q:
            return "ipad" in title
        if "macbook" in q:
            return "macbook" in title
        if "airpod" in q or "airpods" in q:
            return contains_any(title, ["airpod", "airpods", "earbud", "earbuds", "tws"])
        return contains_any(title, BRAND_ALIASES.get("apple", ["apple"]))

    # Xiaomi/Redmi — titles can say either
    if brand in ["xiaomi", "redmi"]:
        return contains_any(title, ["xiaomi", "redmi", "mi "])

    aliases = BRAND_ALIASES.get(brand, [brand])
    return contains_any(title, aliases)


def model_matches(product: dict, parsed: dict, original_query: str) -> bool:
    model_terms = extract_model_terms(parsed, original_query)
    if not model_terms:
        return True

    title = normalise_text(product.get("title") or "").replace("-", "")
    for model in model_terms:
        m = clean_word(model).replace("-", "")
        if m and m not in title:
            return False
    return True


def spec_value_matches(product_attrs: dict[str, list[str]], keys: list[str],
                       expected: str, title: str = "") -> bool:
    """Check if a specific tech spec matches product attributes or title."""
    expected = clean_word(expected)
    if not expected:
        return True

    values: list[str] = []
    for key in keys:
        values.extend(product_attrs.get(key, []))

    if any(clean_word(v) == expected for v in values):
        return True

    if title and expected in normalise_text(title):
        return True

    return False


def passes_required_intent(
    product: dict,
    parsed: dict,
    search_terms: list[str],
    original_query: str,
    product_attrs: dict[str, list[str]],
) -> bool:
    """
    Hard filter — removes products that clearly don't match user intent.
    Prevents:
      - "ronin earbuds" → Ronin chargers
      - "iphone 15" → Apple watches / MagSafe
      - "samsung s25" → Samsung earbuds
    """
    category = clean_word(parsed.get("category") or "")

    # Drop unpriced products
    if get_price(product) >= 999_999_999:
        return False

    if not brand_matches(product, parsed, original_query):
        return False

    if not model_matches(product, parsed, original_query):
        return False

    # Category must match when user specified one
    if category and not category_matches(product, category, product_attrs):
        return False

    # Tech spec hard filters — only apply when product has attribute data
    # (avoids over-filtering products that haven't been backfilled yet)
    if parsed.get("ram") and product_attrs.get("ram"):
        if not spec_value_matches(product_attrs, ["ram"], parsed["ram"]):
            return False

    if parsed.get("storage") and product_attrs.get("storage"):
        if not spec_value_matches(product_attrs, ["storage"], parsed["storage"]):
            return False

    return True


# ── Scoring ────────────────────────────────────────────────────────────────────

def calculate_match_score(
    product: dict,
    parsed: dict,
    search_terms: list[str],
    product_attrs: dict[str, list[str]],
    original_query: str,
) -> int:
    title        = normalise_text(product.get("title") or "")
    store        = normalise_text(product.get("store") or "")
    availability = normalise_text(product.get("availability") or "")
    db_category  = normalise_text(product.get("category") or "")

    score = 0

    brand    = parsed.get("brand")
    category = parsed.get("category")
    max_price = parsed.get("max_price")
    min_price = parsed.get("min_price")
    priority  = parsed.get("priority")
    sort_by   = parsed.get("sort_by")

    # Brand match — high weight
    if brand and brand_matches(product, parsed, original_query):
        score += 40

    # Category match — high weight
    if category:
        cat_values = [normalise_text(x) for x in CATEGORY_SYNONYMS.get(clean_word(category), [category])]
        if db_category and any(cat == db_category or cat in db_category or db_category in cat for cat in cat_values):
            score += 35
        elif category_matches(product, clean_word(category), product_attrs):
            score += 25

    # Model terms — very important
    for model in extract_model_terms(parsed, original_query):
        m = clean_word(model).replace("-", "")
        if m and m in title.replace("-", ""):
            score += 30

    # Title term matches
    for term in search_terms:
        t = clean_word(term)
        if not t or len(t) < 2:
            continue
        if t in title:
            # Model-like terms (r640, s25, 15) score higher
            if re.match(r"^[a-z]?\d{1,5}[a-z]*$", t):
                score += 25
            elif len(t) >= 4:
                score += 12
            else:
                score += 6

    # Tech spec attribute bonuses
    attr_ram         = product_attrs.get("ram", [])
    attr_storage     = product_attrs.get("storage", [])
    attr_battery     = product_attrs.get("battery", [])
    attr_screen      = product_attrs.get("screen_size", [])
    attr_connectivity = product_attrs.get("connectivity", [])

    if parsed.get("ram") and any(clean_word(v) == clean_word(parsed["ram"]) for v in attr_ram):
        score += 25

    if parsed.get("storage") and any(clean_word(v) == clean_word(parsed["storage"]) for v in attr_storage):
        score += 20

    if parsed.get("battery") and any(clean_word(v) == clean_word(parsed["battery"]) for v in attr_battery):
        score += 15

    if parsed.get("screen_size") and any(clean_word(v) == clean_word(parsed["screen_size"]) for v in attr_screen):
        score += 15

    for conn in (parsed.get("connectivity") or []):
        if any(clean_word(v) == clean_word(conn) for v in attr_connectivity):
            score += 10

    # Feature keywords matching (e.g. "noise cancelling", "anc", "fast charging")
    for feature in (parsed.get("features") or []):
        f = clean_word(feature)
        if f and f in title:
            score += 15

    if product.get("attr_match"):
        score += 20

    # Price range bonus
    product_price = get_price(product)
    if max_price and product_price <= int(max_price):
        score += 20
    if min_price and product_price >= int(min_price):
        score += 5

    # Availability
    if "in stock" in availability or "available" in availability:
        score += 10
    if "out" in availability:
        score -= 25

    # Priority/sort hints
    if priority == "cheapest":
        score += max(0, 20 - int(product_price / 5000))
    if priority == "trusted" and store in ["priceoye", "daraz", "telemart", "shophive", "ishopping"]:
        score += 20
    if priority == "performance":
        # Boost products with high-end specs mentioned in title
        if any(term in title for term in ["snapdragon", "dimensity", "core i7", "core i9", "ryzen 7", "m3", "m4"]):
            score += 20
    if priority == "battery":
        if attr_battery and int(re.sub(r"[^0-9]", "", attr_battery[0]) or 0) >= 5000:
            score += 20
    if sort_by == "best_value":
        score += 10

    return max(0, score)


# ── Store interleaving ─────────────────────────────────────────────────────────

def interleave_by_store(products: list) -> list:
    """
    Interleave products from different stores so the user sees variety.
    PriceOye and Daraz (our scraped stores) come first, then SerpAPI results.
    """
    store_order = [
        "PriceOye", "Daraz", "Telemart", "Shophive", "iShopping",
        "Symbios", "HomeShopping", "Goto", "Czone", "Naheed",
        "Mega", "Paklap", "HMB", "Audionic", "W11Stop",
    ]

    store_groups: dict[str, list] = {}
    for product in products:
        store = product.get("store") or "Other"
        store_groups.setdefault(store, []).append(product)

    mixed   = []
    max_len = max((len(items) for items in store_groups.values()), default=0)

    for i in range(max_len):
        for store in store_order:
            if store in store_groups and i < len(store_groups[store]):
                mixed.append(store_groups[store][i])
        for store, items in store_groups.items():
            if store not in store_order and i < len(items):
                mixed.append(items[i])

    return mixed


# ── Pipeline ───────────────────────────────────────────────────────────────────

def run_pipeline(products: list, parsed: dict, search_terms: list[str], original_query: str) -> list:
    if not products:
        return []

    # FIX: Removed redundant merge_results(products) call here.
    # all_products is already fully merged before being passed in from
    # search_products(), so this was a wasted O(n) pass on every search.

    # FIX: Collect str IDs only — skip SERP products which have no DB ID.
    # Previously cast to int which (a) fails for UUIDs and (b) mapped None → 0
    # so all SERP products shared a single attrs_map key of 0.
    product_ids = [
        str(p["id"])
        for p in products
        if safe_str_id(p.get("id")) is not None
    ]
    attrs_map = fetch_attributes_for_products(product_ids)

    print(f"[Search] Attribute data loaded for {len(attrs_map)} / {len(products)} products")

    scored = []

    for product in products:
        # FIX: look up by str ID, not int. SERP products (no ID) get empty attrs.
        pid           = safe_str_id(product.get("id"))
        product_attrs = attrs_map.get(pid, {}) if pid else {}
        product["attributes"] = product_attrs

        if not passes_required_intent(
            product=product,
            parsed=parsed,
            search_terms=search_terms,
            original_query=original_query,
            product_attrs=product_attrs,
        ):
            continue

        product["match_score"] = calculate_match_score(
            product=product,
            parsed=parsed,
            search_terms=search_terms,
            product_attrs=product_attrs,
            original_query=original_query,
        )

        add_trust_label(product)

        if product["match_score"] >= MIN_MATCH_SCORE:
            scored.append(product)

    print(f"[Search] After intent+score filter: {len(scored)} / {len(products)}")

    scored.sort(key=lambda p: (-p.get("match_score", 0), get_price(p)))
    scored = group_similar_products(scored)
    scored = interleave_by_store(scored)
    scored = add_recommendations(scored)

    return scored[:MAX_RESULTS]


def load_serp_products(query: str, parsed: dict) -> list[dict]:
    # FIX: Removed the serp_gap_fill fallback — it was defined in serp_service.py
    # as a thin alias that calls fetch_serp_products() itself. If the primary
    # import failed, the fallback import would also fail (same module), so it
    # was dead code that could never be reached.
    try:
        if fetch_serp_products is not None:
            return fetch_serp_products(query, parsed) or []
    except Exception as e:
        print(f"[Search] SerpAPI failed: {e}")
    return []


# ── Public entry point ─────────────────────────────────────────────────────────

def search_products(query: str) -> list:
    """
    Full search pipeline:
      1. Parse & enrich query
      2. Fetch DB candidates (title match + attribute match) — fast, from Daraz & PriceOye
      3. Fetch SerpAPI products — always runs, brings results from Telemart, Shophive,
         Czone, Symbios and others the user would never see otherwise
      4. Merge everything, run intent filter + scoring + grouping + recommendations
      5. Cache final result 4 hours
    """
    q = query.strip()
    if not q:
        return []

    cache_key = f"search:{CACHE_VERSION}:{q.lower()}"

    cached = r.get(cache_key)
    if cached:
        print(f"[Search] Cache HIT: {cache_key}")
        return json.loads(cached)

    print(f"[Search] Cache MISS: {cache_key}")

    parsed       = enrich_parsed(parse_query(q), q)
    search_terms = build_search_terms(parsed, q)

    print(f"[Search] Parsed: {parsed}")
    print(f"[Search] Terms: {search_terms}")

    # Step 1 — DB candidates (Daraz + PriceOye, already scraped — fast)
    title_products = search_by_title(parsed, q)
    attr_products  = search_by_attributes(parsed) if has_attribute_query(parsed) else []
    db_products    = merge_results(title_products, attr_products)

    print(f"[Search] DB candidates: {len(db_products)}")

    # Step 2 — SerpAPI always runs to bring in other stores
    # (Telemart, Shophive, Czone, Symbios, Goto, etc.)
    # SerpAPI has its own 6-hour Redis cache so repeated queries are free
    serp_products = load_serp_products(q, parsed)
    print(f"[Search] SerpAPI products: {len(serp_products)}")

    # If SerpAPI returned products that are already in our DB, prefer the DB version
    # (it has an ID, which is needed for watchlist/alerts)
    if serp_products:
        serp_urls    = [p.get("product_url") for p in serp_products if p.get("product_url")]
        db_versions  = fetch_products_by_urls(serp_urls)
        all_products = merge_results(db_products, db_versions, serp_products)
    else:
        all_products = db_products

    print(f"[Search] Total candidates after merge: {len(all_products)}")

    # Step 3 — run the full pipeline: intent filter → score → group → interleave → recommend
    final_results = run_pipeline(all_products, parsed, search_terms, original_query=q)

    print(f"[Search] Final results: {len(final_results)}")

    r.setex(cache_key, CACHE_TTL, json.dumps(final_results, default=str))
    return final_results



def search_products_fast(query: str) -> list:
    """
    Phase 1 — DB only, no SerpAPI. Returns in ~100ms.
    Frontend calls this first so the user sees results immediately.
    """
    q = query.strip()
    if not q:
        return []

    parsed       = enrich_parsed(parse_query(q), q)
    search_terms = build_search_terms(parsed, q)

    title_products = search_by_title(parsed, q)
    attr_products  = search_by_attributes(parsed) if has_attribute_query(parsed) else []
    db_products    = merge_results(title_products, attr_products)

    if not db_products:
        return []

    return run_pipeline(db_products, parsed, search_terms, original_query=q)    