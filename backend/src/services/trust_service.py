"""
trust_service.py
----------------
Assigns a trust score and label to every product based on the store it comes from.
Electronics stores only — all fashion/lifestyle stores removed.

Trust score is based on:
  - How established the store is in Pakistan
  - Whether they have a return/warranty policy for electronics
  - Buyer protection / official seller status
  - Whether a product URL and image exist (signals real listing)
  - Availability penalty for out-of-stock items
"""

# Tier 1 — Large platforms, strong buyer protection, well established
TIER_1 = {
    "priceoye":    90,   # Electronics-only aggregator, very reliable
    "daraz":       82,   # Largest marketplace, buyer protection exists
    "telemart":    80,   # Well known electronics store
    "shophive":    78,   # Established electronics retailer
    "ishopping":   76,   # Known electronics platform
}

# Tier 2 — Reliable, mid-size electronics retailers
TIER_2 = {
    "homeshopping": 74,
    "symbios":      73,
    "goto":         71,
    "czone":        70,   # Computer/electronics focused
    "mega":         68,
    "paklap":       68,   # Laptops/accessories focused
    "hmb":          66,
    "audionic":     82,   # Official brand store — highly trusted for their products
    "alfatah":      62,
}

# Tier 3 — Less known, limited buyer protection info
TIER_3 = {
    "w11stop":  60,
    "galaxy":   58,
}

KNOWN_STORES: dict[str, int] = {**TIER_1, **TIER_2, **TIER_3}


def add_trust_label(product: dict) -> dict:
    store        = (product.get("store") or "").lower().strip()
    image_url    = product.get("image_url")
    product_url  = product.get("product_url")
    availability = (product.get("availability") or "").lower()

    # Base score — default 48 for any unknown store
    trust_score = KNOWN_STORES.get(store, 48)

    # Bonuses — signals that the listing is real and well-maintained
    if product_url:
        trust_score += 5   # has a direct link to the product
    if image_url:
        trust_score += 3   # has a product image

    # Penalty
    if "out" in availability:
        trust_score -= 10

    # Hard clamp
    trust_score = max(0, min(trust_score, 100))

    # Label
    if trust_score >= 82:
        trust_label = "Highly Trusted"
    elif trust_score >= 70:
        trust_label = "Known Store"
    elif trust_score >= 55:
        trust_label = "Moderate Trust"
    else:
        trust_label = "Limited Information"

    product["trust_score"] = trust_score
    product["trust_label"] = trust_label

    return product