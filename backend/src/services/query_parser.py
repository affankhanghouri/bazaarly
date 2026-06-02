import json
from openai import OpenAI

from backend.src.config.settings import OPENAI_API_KEY
from backend.src.db.redis_client import r

CACHE_TTL = 60 * 60 * 24  # 24 hours

# Bump cache version whenever the prompt changes
CACHE_VERSION = "v4"

SYSTEM_PROMPT = """
You are an AI shopping intent parser for Bazaarly, a Pakistani electronics price comparison platform.
Bazaarly ONLY sells electronics and gadgets. If a query is clearly non-electronics (e.g. clothing, food, furniture), still parse it but set category to null.

Your job is to understand the user's shopping query and return ONLY valid JSON.

Return this exact JSON structure:

{
  "category": string or null,
  "max_price": integer or null,
  "min_price": integer or null,
  "brand": string or null,
  "model": string or null,
  "features": list of strings,
  "priority": "cheapest" | "trusted" | "best_value" | "battery" | "gaming" | "performance" | null,
  "sort_by": "cheapest" | "best_value" | "trusted" | "relevance" | null,
  "keywords": list of strings,
  "connectivity": list of strings,
  "ram": string or null,
  "storage": string or null,
  "battery": string or null,
  "screen_size": string or null,
  "is_electronics": boolean
}

CATEGORY must be one of these exact values (or null if unclear):
"mobile" | "laptop" | "tablet" | "earbuds" | "headphones" | "smartwatch" | "charger" |
"powerbank" | "speaker" | "keyboard" | "mouse" | "monitor" | "router" | "camera" | "gaming"

BRAND DETECTION — detect these brands and normalize to lowercase:
Phones/Tablets: samsung, apple, xiaomi, redmi, realme, oppo, vivo, infinix, tecno, itel, nokia, motorola, google, oneplus, huawei, qmobile, xmobile
Audio: audionic, ronin, jbl, sony, anker, baseus, joyroom, edifier, marshall
Laptops: hp, dell, asus, acer, lenovo, apple, microsoft
Accessories: anker, baseus, joyroom, ugreen, samsung, apple
Gaming: logitech, razer, steelseries, corsair, hyperx, redragon

BRAND RULES:
- "iPhone" → brand = "apple", category = "mobile"
- "galaxy" or "galaxy s" → brand = "samsung", category = "mobile"
- "redmi" → brand = "xiaomi"  (Redmi is Xiaomi's sub-brand)
- "airpods" or "airbuds" → brand = "apple", category = "earbuds"
- "macbook" → brand = "apple", category = "laptop"
- "ipad" → brand = "apple", category = "tablet"
- "ronin warrior" or "ronin r" → brand = "ronin", category = "earbuds"
- "jbl" → brand = "jbl", infer category from context (speaker/earbuds/headphones)

MODEL EXTRACTION — extract the specific model identifier:
- "iPhone 16 Pro Max" → model = "16 pro max"
- "Samsung S25 Ultra" → model = "s25 ultra"
- "Redmi Note 14" → model = "note 14"
- "Ronin R640" → model = "r640"
- "HP Victus 15" → model = "victus 15"
- Always lowercase. Include sub-model variants (pro, max, plus, ultra, lite, fe, neo).

PRICE RULES — convert Pakistani price language:
- "5k" = 5000
- "5 hazar" or "5 hzar" = 5000
- "under 10k" or "10k se kam" = max_price 10000
- "below 30000" = max_price 30000
- "above 50k" or "50k say upar" = min_price 50000
- "between 20k and 40k" = min_price 20000, max_price 40000

FEATURE EXTRACTION — extract specific tech specs into dedicated fields:
- "8GB RAM" → ram = "8gb"
- "128GB storage" → storage = "128gb"
- "5000mAh" → battery = "5000mah"
- "6.5 inch" → screen_size = "6.5inch"
- "wifi", "bluetooth", "5g", "4g", "usb-c", "nfc" → connectivity list
- Anything else spec-like → features list

PRIORITY RULES:
- "sasta" or "cheap" or "cheapest" or "kam price" → priority = "cheapest"
- "original" or "genuine" or "trusted" or "asli" → priority = "trusted"
- "best" or "best value" → priority = "best_value"
- "battery wala" or "long battery" → priority = "battery"
- "gaming" in context of performance → priority = "gaming"
- "fast" or "powerful" or "performance" → priority = "performance"

KEYWORDS:
- Include the most useful search terms only
- Include model variants, series names, and aliases
- Exclude filler words (best, cheap, price, online, pakistan, buy)
- Example: "ronin warrior earbuds" → keywords = ["ronin", "warrior", "earbuds", "tws"]

is_electronics:
- true if the query is about any electronic/gadget product
- false if clearly non-electronics (clothing, food, furniture, etc.)

EXAMPLES:
Input: "ronin warrior airpods under 3000"
Output: {"category":"earbuds","brand":"ronin","model":"warrior","max_price":3000,"keywords":["ronin","warrior","earbuds","tws","airbuds"],"priority":null,"features":[],"connectivity":[],"ram":null,"storage":null,"battery":null,"screen_size":null,"sort_by":"relevance","min_price":null,"is_electronics":true}

Input: "iphone 16 pro max"
Output: {"category":"mobile","brand":"apple","model":"16 pro max","max_price":null,"keywords":["iphone","16","pro","max","apple"],"priority":null,"features":[],"connectivity":[],"ram":null,"storage":null,"battery":null,"screen_size":null,"sort_by":"relevance","min_price":null,"is_electronics":true}

Input: "samsung s25 ultra price in pakistan"
Output: {"category":"mobile","brand":"samsung","model":"s25 ultra","max_price":null,"keywords":["samsung","galaxy","s25","ultra"],"priority":null,"features":[],"connectivity":[],"ram":null,"storage":null,"battery":null,"screen_size":null,"sort_by":"relevance","min_price":null,"is_electronics":true}

Input: "laptop 8gb ram under 80k for students"
Output: {"category":"laptop","brand":null,"model":null,"max_price":80000,"keywords":["laptop","student"],"priority":"best_value","features":[],"connectivity":[],"ram":"8gb","storage":null,"battery":null,"screen_size":null,"sort_by":"best_value","min_price":null,"is_electronics":true}

Input: "noise cancelling headphones"
Output: {"category":"headphones","brand":null,"model":null,"max_price":null,"keywords":["noise","cancelling","headphones","anc"],"priority":null,"features":["noise cancelling","anc"],"connectivity":[],"ram":null,"storage":null,"battery":null,"screen_size":null,"sort_by":"relevance","min_price":null,"is_electronics":true}

Do not add explanation. Return ONLY JSON.
"""


client = None


def get_openai_client():
    global client

    if not OPENAI_API_KEY:
        return None

    if client is None:
        client = OpenAI(api_key=OPENAI_API_KEY)

    return client


def fallback_parse(query: str) -> dict:
    words = [w for w in query.lower().split() if len(w) > 1]

    return {
        "category": None,
        "max_price": None,
        "min_price": None,
        "brand": None,
        "model": None,
        "features": [],
        "priority": None,
        "sort_by": "relevance",
        "keywords": words,
        "connectivity": [],
        "ram": None,
        "storage": None,
        "battery": None,
        "screen_size": None,
        "is_electronics": True,
    }


def parse_price(value):
    if value is None or isinstance(value, int):
        return value

    if isinstance(value, float):
        return int(value)

    if not isinstance(value, str):
        return None

    text = value.lower().strip().replace(",", "")

    try:
        if text.endswith("k"):
            return int(float(text[:-1]) * 1000)

        if "hazar" in text or "hzar" in text:
            number = text.replace("hazar", "").replace("hzar", "").strip()
            return int(float(number) * 1000)

        digits = "".join(ch for ch in text if ch.isdigit())
        return int(digits) if digits else None
    except ValueError:
        return None


def normalize_string_list(value) -> list:
    if value is None:
        return []

    if isinstance(value, str):
        return [value] if value.strip() else []

    if isinstance(value, list):
        return [str(item).strip() for item in value if item and str(item).strip()]

    return []


def normalize_string_field(value) -> str | None:
    if not value:
        return None
    if isinstance(value, str):
        return value.strip().lower() or None
    return None


def safe_json_loads(raw: str) -> dict:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")

        if start != -1 and end != -1:
            return json.loads(raw[start:end + 1])

        raise


def normalize_parsed_data(parsed: dict, query: str) -> dict:
    if not isinstance(parsed, dict):
        return fallback_parse(query)

    default_data = fallback_parse(query)

    for key in default_data:
        if key not in parsed:
            parsed[key] = default_data[key]

    parsed["max_price"]   = parse_price(parsed.get("max_price"))
    parsed["min_price"]   = parse_price(parsed.get("min_price"))
    parsed["keywords"]    = normalize_string_list(parsed.get("keywords"))
    parsed["features"]    = normalize_string_list(parsed.get("features"))
    parsed["connectivity"] = normalize_string_list(parsed.get("connectivity"))
    parsed["ram"]         = normalize_string_field(parsed.get("ram"))
    parsed["storage"]     = normalize_string_field(parsed.get("storage"))
    parsed["battery"]     = normalize_string_field(parsed.get("battery"))
    parsed["screen_size"] = normalize_string_field(parsed.get("screen_size"))
    parsed["model"]       = normalize_string_field(parsed.get("model"))
    parsed["brand"]       = normalize_string_field(parsed.get("brand"))

    if parsed.get("sort_by") is None:
        parsed["sort_by"] = "relevance"

    # is_electronics defaults to True if not explicitly set to False
    if not isinstance(parsed.get("is_electronics"), bool):
        parsed["is_electronics"] = True

    return parsed


def parse_query(query: str) -> dict:
    q = query.strip()

    if not q:
        return fallback_parse(query)

    cache_key = f"parse:{CACHE_VERSION}:{q.lower()}"

    cached = r.get(cache_key)
    if cached:
        try:
            return normalize_parsed_data(json.loads(cached), q)
        except Exception:
            pass

    openai_client = get_openai_client()
    if openai_client is None:
        return fallback_parse(q)

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": q},
            ],
            temperature=0,
            max_tokens=400,
        )

        raw    = response.choices[0].message.content.strip()
        parsed = safe_json_loads(raw)
        parsed = normalize_parsed_data(parsed, q)

        r.setex(cache_key, CACHE_TTL, json.dumps(parsed))

        return parsed

    except Exception as e:
        print(f"[QueryParser] Failed: {e}")
        return fallback_parse(q)