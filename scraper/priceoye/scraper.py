import httpx
from bs4 import BeautifulSoup
import re
import time
from typing import Optional

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

BASE_URL = "https://priceoye.pk"

# Gadget-only categories. The key is the exact product_type saved to DB.
CATEGORY_URLS = {
    "mobile": "/mobiles",
    "earbuds": "/wireless-earbuds",
    "smartwatch": "/smart-watches",
    "charger": "/mobile-chargers",
    "powerbank": "/power-banks",
    "laptop": "/laptops",
    "tablet": "/tablets",
    "headphones": "/headphones",
    "speaker": "/bluetooth-speakers",
    "keyboard": "/keyboards",
    "mouse": "/mouse",
    "monitor": "/monitors",
    "router": "/routers",
    "camera": "/cameras",
    "gaming": "/gaming-accessories",
}

BRAND_ALIASES = {
    "apple": ["apple", "iphone", "ipad", "macbook", "airpods", "airpod"],
    "samsung": ["samsung", "galaxy"],
    "xiaomi": ["xiaomi", "redmi", "mi "],
    "ronin": ["ronin"],
    "audionic": ["audionic"],
    "dany": ["dany"],
    "space": ["space"],
    "anker": ["anker"],
    "baseus": ["baseus"],
    "joyroom": ["joyroom"],
    "jbl": ["jbl"],
    "sony": ["sony"],
    "oppo": ["oppo"],
    "vivo": ["vivo"],
    "realme": ["realme"],
    "infinix": ["infinix"],
    "tecno": ["tecno"],
    "itel": ["itel"],
    "hp": ["hp"],
    "dell": ["dell"],
    "lenovo": ["lenovo"],
    "asus": ["asus"],
    "acer": ["acer"],
}

MODEL_PATTERNS = [
    r"\biphone\s?\d{1,2}\s?(?:pro|max|plus|mini)?\b",
    r"\bgalaxy\s?[a-z]?\d{1,3}\s?(?:ultra|plus|fe)?\b",
    r"\b[a-z]{1,5}[-\s]?\d{2,5}[a-z]*\b",   # r-520, airdots 2, note 13
    r"\b\d{1,3}[a-z]{1,3}\b",
]


def normalize_text(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9\s\-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def extract_brand(title: str) -> Optional[str]:
    t = normalize_text(title)
    padded = f" {t} "
    for brand, aliases in BRAND_ALIASES.items():
        for alias in aliases:
            if f" {alias.strip()} " in padded or alias.strip() in t.split():
                return brand
    return None


def extract_model(title: str) -> Optional[str]:
    t = normalize_text(title)
    for pattern in MODEL_PATTERNS:
        match = re.search(pattern, t)
        if match:
            return match.group(0).replace(" ", "").replace("-", "")
    return None


def parse_price(text: str) -> Optional[int]:
    prices = re.findall(r"Rs\s*([\d,]+)", text or "", re.IGNORECASE)
    if not prices:
        return None
    try:
        price = int(prices[0].replace(",", ""))
        return price if price >= 100 else None
    except ValueError:
        return None


def make_product(title: str, price: int, href: str, image_url: str, product_type: str) -> dict:
    brand = extract_brand(title)
    model = extract_model(title)
    return {
        "title": title.strip(),
        "price": int(price),
        "store": "PriceOye",
        "image_url": image_url or "",
        "product_url": href,
        "availability": "In Stock",
        "category": product_type,
        "brand": brand,
        "model": model,
        "product_type": product_type,
        "is_gadget": True,
    }


def scrape_category(product_type: str, category_path: str, max_pages: int = 10) -> list:
    products = []

    for page_num in range(1, max_pages + 1):
        url = f"{BASE_URL}{category_path}" if page_num == 1 else f"{BASE_URL}{category_path}?page={page_num}"
        print(f"    Fetching PriceOye {product_type}: {url}")

        try:
            response = httpx.get(url, headers=HEADERS, timeout=20, follow_redirects=True)
            if response.status_code != 200:
                print(f"    Status {response.status_code}, stopping.")
                break

            soup = BeautifulSoup(response.text, "html.parser")
            cards = soup.select("a.ga-dataset")
            if not cards:
                print(f"    No products on page {page_num}, stopping.")
                break

            page_products = 0
            for card in cards:
                try:
                    title = (card.get("data-vars-value") or "").strip()
                    href = (card.get("href") or "").strip()
                    if not title or not href:
                        continue
                    if not href.startswith("http"):
                        href = BASE_URL + href

                    price = parse_price(card.get_text(" "))
                    if price is None:
                        continue

                    img = card.select_one("img.product-thumbnail")
                    image_url = ""
                    if img:
                        image_url = img.get("src") or img.get("data-src") or ""

                    products.append(make_product(title, price, href, image_url, product_type))
                    page_products += 1
                except Exception:
                    continue

            print(f"    Page {page_num}: {page_products} products")
            time.sleep(1.5)

        except Exception as e:
            print(f"    Failed page {page_num}: {e}")
            break

    seen = set()
    unique = []
    for product in products:
        if product["product_url"] not in seen:
            seen.add(product["product_url"])
            unique.append(product)

    return unique


def scrape_all_categories(max_pages: int = 10) -> list:
    all_products = []
    for product_type, path in CATEGORY_URLS.items():
        print(f"  Scraping PriceOye product_type: {product_type}")
        results = scrape_category(product_type, path, max_pages=max_pages)
        print(f"  Done: {len(results)} products from PriceOye {product_type}")
        all_products.extend(results)
        time.sleep(2)
    return all_products