from typing import List, Dict


def get_price(product: Dict) -> int:
    try:
        return int(product.get("price") or 999999999)
    except:
        return 999999999


def get_trust_score(product: Dict) -> int:
    try:
        return int(product.get("trust_score") or 50)
    except:
        return 50


def add_recommendations(products: List[Dict]) -> List[Dict]:
    if not products:
        return []

    valid_prices = [get_price(p) for p in products if get_price(p) < 999999999]

    if not valid_prices:
        return products

    min_price = min(valid_prices)
    avg_price = sum(valid_prices) / len(valid_prices)

    for product in products:
        price = get_price(product)
        match_score = int(product.get("match_score") or 0)
        trust_score = get_trust_score(product)
        availability = (product.get("availability") or "").lower()

        group_min_price = product.get("group_min_price")
        is_group_best_price = product.get("is_group_best_price", False)

        label = "Compare More"
        reason = "Compare this option with other listings before buying."
        decision = "Compare More"

        if "out" in availability:
            label = "Out of Stock"
            reason = "This product is currently not available."
            decision = "Wait"

        elif trust_score < 45 and price <= min_price:
            label = "Cheapest but Risky"
            reason = "This is cheap, but seller information is limited."
            decision = "Compare More"

        elif is_group_best_price and match_score >= 60 and trust_score >= 60:
            label = "Best Value"
            reason = "This looks like the best balance of price, relevance, and trust."
            decision = "Buy Now"

        elif price == min_price and trust_score >= 60:
            label = "Cheapest Trusted"
            reason = "This is the lowest trusted price found in current results."
            decision = "Buy Now"

        elif match_score >= 75 and price <= avg_price and trust_score >= 60:
            label = "Best Match"
            reason = "This product closely matches your search and has a reasonable price."
            decision = "Buy Now"

        elif price > avg_price and match_score < 60:
            label = "Wait"
            reason = "This does not look like the best deal right now."
            decision = "Wait"

        elif match_score >= 50:
            label = "Compare More"
            reason = "This product is relevant, but you should compare other options."
            decision = "Compare More"

        product["recommendation"] = label
        product["recommendation_reason"] = reason
        product["buy_decision"] = decision

    return products