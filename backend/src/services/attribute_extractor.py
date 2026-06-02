"""
attribute_extractor.py
----------------------
Extracts structured attributes from any product and saves them
to the `product_attributes` table.

Electronics gadgets only. No fashion, no home, no beauty, no grocery.
Extracts: ram, storage, battery, screen_size, processor, connectivity, color

Called from:
  1. backfill_attributes.py  — one-time run on all existing products
  2. Scrapers                — after inserting a new product
"""

import json
from openai import OpenAI

from backend.src.config.settings import OPENAI_API_KEY
from backend.src.db.supabase_client import supabase
from backend.src.db.redis_client import r

# ── Config ──────────────────────────────────────────────────────────────────────

CACHE_TTL    = 60 * 60 * 24 * 7   # 7 days — attributes don't change
CACHE_PREFIX = "attrs:v2:"        # Bumped version since we changed the extraction logic

# Maps the JSON field name GPT returns → the key stored in product_attributes
# Cleaned up to only include relevant electronics attributes
LIST_FIELD_MAP = {
    "colors": "color",
    "connectivities": "connectivity",
    "processors": "processor",
    "rams": "ram",
    "storages": "storage",
    "batteries": "battery",
    "screen_sizes": "screen_size"
}

SYSTEM_PROMPT = """
You are an AI attribute extractor for Bazaarly, a Pakistani electronics price comparison platform.
Your job is to extract ONLY electronics-related attributes from the given product title and description.

Return a JSON object containing ONLY the following keys if you find them. If an attribute is missing, omit the key entirely.
The values should always be strings or lists of strings.

Expected keys:
- "color": list of strings
- "ram": string
- "storage": string
- "battery": string
- "screen_size": string
- "processor": string
- "connectivity": list of strings (e.g., ["5G", "Bluetooth", "Wi-Fi"])
"""

def extract_attributes_from_product(product: dict) -> dict:
    """Uses GPT-4o-mini to extract electronics attributes from product data."""
    title = product.get("title") or ""
    description = product.get("description") or ""
    
    text_to_analyze = f"Title: {title}\nDescription: {description}"
    
    client = OpenAI(api_key=OPENAI_API_KEY)
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text_to_analyze},
            ],
            temperature=0,
        )
        
        raw = response.choices[0].message.content.strip()
        return json.loads(raw)
    except Exception as e:
        print(f"[Extractor] OpenAi API Error: {e}")
        return {}

def _flatten_to_rows(product_id: str, attrs: dict) -> list[dict]:
    """Flattens the JSON dictionary into a list of DB rows."""
    rows = []
    for key, value in attrs.items():
        # Clean up plural keys from AI
        db_key = LIST_FIELD_MAP.get(key, key)
        
        if isinstance(value, list):
            for v in value:
                rows.append({"product_id": product_id, "key": db_key, "value": str(v).strip()})
        else:
            rows.append({"product_id": product_id, "key": db_key, "value": str(value).strip()})
            
    return rows

def save_attributes(product_id: str, rows: list[dict]) -> bool:
    """Saves the flattened rows to Supabase."""
    try:
        # Delete old attributes first to avoid duplicates
        supabase.table("product_attributes").delete().eq("product_id", product_id).execute()
        
        if rows:
            supabase.table("product_attributes").insert(rows).execute()
            
        # Cache that we extracted this product
        r.setex(f"{CACHE_PREFIX}{product_id}", CACHE_TTL, "1")
        return True
    except Exception as e:
        print(f"[Extractor] DB Save Error: {e}")
        return False

def extract_and_save(product: dict) -> bool:
    """
    Main entrypoint.
    Called by backfill script or after inserting a new product.
    """
    product_id = product.get("id")

    if product_id is None:
        return False

    # FIX REVERTED: Supabase uses string UUIDs. Force it to str, not int.
    product_id = str(product_id)   

    # Check cache to avoid double-processing
    if r.get(f"{CACHE_PREFIX}{product_id}"):
        return True

    attrs = extract_attributes_from_product(product)

    if not attrs:
        # Cache the empty result so we don't try again
        r.setex(f"{CACHE_PREFIX}{product_id}", CACHE_TTL, "1")
        return False

    rows = _flatten_to_rows(product_id, attrs)

    if not rows:
        return False

    success = save_attributes(product_id, rows)

    if success:
        print(
            f"[Extractor] Saved {len(rows)} attributes "
            f"for product={product_id} "
            f"title={str(product.get('title', ''))[:40]}"
        )

    return success

def get_product_attributes(product_id: str) -> dict[str, list[str]]:
    """
    Fetch all attributes for a product from DB.
    Returns { key: [value1, value2, ...] }

    Used by search to attach attributes to products
    so scoring can check them.
    """
    try:
        result = (
            supabase
            .table("product_attributes")
            .select("key, value")
            # FIX REVERTED: match string UUIDs
            .eq("product_id", str(product_id))   
            .execute()
        )

        attrs: dict[str, list[str]] = {}
        for row in (result.data or []):
            key   = row["key"]
            value = row["value"]
            if key not in attrs:
                attrs[key] = []
            attrs[key].append(value)

        return attrs
    except Exception as e:
        print(f"[Extractor] Failed to get attributes for {product_id}: {e}")
        return {}