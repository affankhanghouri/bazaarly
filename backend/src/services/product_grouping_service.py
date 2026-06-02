import re
import hashlib
from typing import List, Dict


COMMON_WORDS = {
    "wireless", "bluetooth", "original", "official", "new", "latest",
    "with", "for", "and", "the", "in", "stock", "handsfree", "headphones",
    "earphones", "earbuds", "airbuds", "buds", "mobile", "phone",
    "smartphone", "charger", "adapter", "watch", "smartwatch",
}

# Removed "iphone" from this list
BRANDS = [
    "samsung",
    "apple",
    "xiaomi",
    "redmi",
    "realme",
    "oppo",
    "vivo",
    "infinix",
    "tecno",
    "itel",
    "audionic",
    "ronin",
    "dany",
    "space",
    "anker",
    "baseus",
    "joyroom",
    "lenovo",
    "hp",
    "dell",
    "asus",
    "acer",
]


def normalize_title(title: str) -> str:
    title = title.lower()
    title = re.sub(r"[^a-z0-9\s\-]", " ", title)
    title = re.sub(r"\s+", " ", title).strip()
    return title


def extract_brand(title: str) -> str:
    title = normalize_title(title)

    for brand in BRANDS:
        if re.search(rf"\b{brand}\b", title):
            return brand
    return "unknown"


def extract_model(title: str) -> str | None:
    title = normalize_title(title)
    brand = extract_brand(title)

    if brand != "unknown":
        title = re.sub(rf"\b{brand}\b", "", title).strip()

    words = title.split()
    model_words = []

    for word in words:
        if word in COMMON_WORDS:
            continue
        model_words.append(word)
        if len(model_words) == 3:
            break

    if model_words:
        return " ".join(model_words)

    return None


def similarity_score(title1: str, title2: str) -> float:
    words1 = set(normalize_title(title1).split())
    words2 = set(normalize_title(title2).split())

    if not words1 or not words2:
        return 0.0

    intersection = words1.intersection(words2)
    union = words1.union(words2)

    return len(intersection) / len(union)


def get_price(product: Dict) -> int:
    try:
        return int(product.get("price") or 999999999)
    except:
        return 999999999


def make_group_id(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]


def group_similar_products(products: List[Dict]) -> List[Dict]:
    """
    Groups products by brand/model/similarity so the frontend 
    can show "Apple iPhone 14 Pro" as a single card with multiple store prices.
    """
    if not products:
        return []

    groups = []

    for product in products:
        title = product.get("title") or ""
        brand = extract_brand(title)
        model = extract_model(title)

        placed = False

        for group in groups:
            same_brand = brand != "unknown" and brand == group["brand"]
            same_model = model and model == group["model"]

            title_similarity = similarity_score(title, group["main_title"])

            if same_brand and (same_model or title_similarity >= 0.45):
                group["products"].append(product)
                placed = True
                break

        if not placed:
            groups.append({
                "brand": brand,
                "model": model,
                "main_title": title,
                "products": [product],
            })

    final_products = []

    for group in groups:
        group_products = group["products"]
        group_min_price = min(get_price(p) for p in group_products)
        group_id_text = f"{group['brand']}:{group['model']}:{group['main_title']}"
        group_id = make_group_id(group_id_text)

        for product in group_products:
            product["product_group_id"] = group_id
            product["group_title"] = group["main_title"]
            product["group_size"] = len(group_products)
            product["group_min_price"] = group_min_price
            product["is_group_best_price"] = get_price(product) == group_min_price

            final_products.append(product)

    return final_products