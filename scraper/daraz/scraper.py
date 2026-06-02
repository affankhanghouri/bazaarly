import re
import time
from typing import Optional
from playwright.sync_api import sync_playwright

BASE_URL = "https://www.daraz.pk"

# Gadget-only categories. The key is the exact product_type saved to DB.
CATEGORY_URLS = {
    "mobile": "/phones/",
    "earbuds": "/wireless-earbuds/",
    "smartwatch": "/smart-watches/",
    "charger": "/chargers/",
    "powerbank": "/power-banks/",
    "laptop": "/laptops/",
    "tablet": "/tablets/",
    "headphones": "/headphones/",
    "speaker": "/bluetooth-speakers/",
    "keyboard": "/keyboards/",
    "mouse": "/computer-mouse/",
    "monitor": "/monitors/",
    "camera": "/digital-cameras/",
    "gaming": "/gaming/",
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
    r"\b[a-z]{1,5}[-\s]?\d{2,5}[a-z]*\b",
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


def make_product(title: str, price: int, href: str, image_url: str, product_type: str) -> dict:
    brand = extract_brand(title)
    model = extract_model(title)
    return {
        "title": title.strip(),
        "price": int(price),
        "store": "Daraz",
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

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        for page_num in range(1, max_pages + 1):
            url = f"{BASE_URL}{category_path}?page={page_num}"
            print(f"    Fetching Daraz {product_type}: {url}")

            try:
                page.goto(url, timeout=60000, wait_until="domcontentloaded")
                page.wait_for_timeout(3000)

                try:
                    page.wait_for_selector("div[data-qa-locator='product-item']", timeout=15000)
                except Exception:
                    print(f"    No products found on page {page_num}, stopping.")
                    break

                page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
                page.wait_for_timeout(1000)
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(2000)

                cards = page.query_selector_all("div[data-qa-locator='product-item']")
                if not cards:
                    print(f"    No cards on page {page_num}, stopping.")
                    break

                page_products = 0
                for card in cards:
                    try:
                        title_el = card.query_selector("div.RfADt a")
                        title = title_el.get_attribute("title").strip() if title_el else None

                        price_el = card.query_selector("span.ooOxS")
                        price_text = price_el.inner_text().strip() if price_el else None
                        price_text = re.sub(r"[^\d]", "", price_text) if price_text else None
                        price = int(price_text) if price_text and price_text.isdigit() else None

                        link_el = card.query_selector("div.RfADt a")
                        href = link_el.get_attribute("href") if link_el else None
                        if href and href.startswith("//"):
                            href = "https:" + href
                        elif href and href.startswith("/"):
                            href = BASE_URL + href

                        img_el = card.query_selector("img[type='product']") or card.query_selector("img")
                        image_url = ""
                        if img_el:
                            try:
                                img_el.scroll_into_view_if_needed()
                            except Exception:
                                pass
                            image_url = (
                                img_el.get_attribute("src")
                                or img_el.get_attribute("data-src")
                                or img_el.get_attribute("data-lazy")
                                or ""
                            )
                        if image_url and ".avif" in image_url:
                            image_url = image_url.replace("_200x200q80.avif", "_200x200q80.jpg")

                        if title and price and href:
                            products.append(make_product(title, price, href, image_url, product_type))
                            page_products += 1
                    except Exception:
                        continue

                print(f"    Page {page_num}: {page_products} products")
                time.sleep(2)

            except Exception as e:
                print(f"    Failed page {page_num}: {e}")
                break

        browser.close()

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
        print(f"  Scraping Daraz product_type: {product_type}")
        results = scrape_category(product_type, path, max_pages=max_pages)
        print(f"  Done: {len(results)} products from Daraz {product_type}")
        all_products.extend(results)
        time.sleep(3)
    return all_products