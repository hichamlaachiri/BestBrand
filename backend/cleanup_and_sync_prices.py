import sys
import os
import re
import time
from pathlib import Path
root_dir = str(Path(__file__).resolve().parent.parent)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from backend.sync.ecommerce_client import WooCommerceBridgeClient
from backend.sync.local_reader import get_grouped_catalog, parse_prices_from_db
from backend.scraper import parse_sku_and_size, get_product_commercial_title
from backend.gemini_assistant import NON_CLOTHING_KEYWORDS
from backend.config import log

SNEAKER_KEYWORDS = [
    'dunk', 'air max', 'air force', 'sneaker', 'shoes', 'shoe', 'slide', 'slides',
    'trainer', 'running', 'slipspeed', 'retro', 'blazer', 'jordan', 'boots', 'sandals',
    'low', 'high', 'mid', 'pegasus', 'vomero', 'vapormax', 'react', 'court', 'tempo',
    'velociti', 'metcon', 'shox', 'air zoom', 'alpha trainer', 'ebernon', 'victori',
    'ava rover', 'metro tek', 'rogue', 'halo racer', 'appration', 'forge 96', 'revolution'
]

HOODIE_KEYWORDS = [
    'hoodie', 'fleece', 'windrunner', 'jacket', 'veste', 'sweat', 'tracktop', 'zip hoodie',
    'pullover', 'crewneck', 'sweatshirt', 'parka'
]

TSHIRT_KEYWORDS = ['t-shirt', 'tee', 'jersey', 'maillot', 'tank']
PANTS_KEYWORDS = ['pants', 'jogger', 'joggers', 'pantalon', 'tracksuit', 'track suit', 'survêtement', 'short', 'shorts', 'legging', 'tights', 'sportsuit']

def normalize_sku(s: str) -> str:
    return re.sub(r'[^A-Z0-9]', '', s.upper())

import html

def clean_title(title: str, sku: str) -> str:
    # 1. Unescape HTML entities
    t = html.unescape(title)
    t = t.replace('&#8216;', "'").replace('&#8217;', "'").replace('&#8211;', '-').replace('&#8212;', '-').replace('&amp;', '&')

    # 2. Strip websites / domains (SneakerNews.com, Nike.com, Walmart.com, etc.)
    t = re.sub(r'[\s\|:\-_]+[a-zA-Z0-9_\-]+\.(com|net|org|io|fr|ma|de|uk|mt|sa|pt|co)[a-zA-Z0-9_\-\./]*', '', t, flags=re.IGNORECASE).strip()
    t = re.sub(r'^(Amazon\.com\s*:\s*|Buy\s+|Shop\s+|Order\s+)', '', t, flags=re.IGNORECASE).strip()

    # 3. Strip SKU from title
    if sku:
        t = re.sub(r'\b' + re.escape(sku) + r'\b', '', t, flags=re.IGNORECASE)
        alt = sku.replace('_', '-') if '_' in sku else sku.replace('-', '_')
        t = re.sub(r'\b' + re.escape(alt) + r'\b', '', t, flags=re.IGNORECASE)
    t = re.sub(r'\s*\([A-Z0-9_\-\s\.]+\)', '', t)
    t = re.sub(r'\b[A-Z0-9]*\d[A-Z0-9]*[-_ ][A-Z0-9]{2,5}\b', '', t)

    # 4. Strip sizes (e.g. Mens Size 13, Size 10.0, 10/11.5)
    t = re.sub(r'\b(Men[\'"]?s\s+|Women[\'"]?s\s+|Wmns\s+|Adult\s+Unisex\s+|Youth\s+)?Size\s+\d+(\.\d+)?\b', '', t, flags=re.IGNORECASE)
    t = re.sub(r'\b\d+(\.\d+)?\s*/\s*\d+(\.\d+)?\b', '', t)
    t = re.sub(r'(\s+-\s+\d+(\.\d+)?|\s+\d+(\.\d+)?)\s*$', '', t)

    # 5. Strip boilerplate phrases
    t = re.sub(r'\b(Adult\s+Unisex|Men[\'"]?s\s+Shoes|Women[\'"]?s\s+Shoes|Training\s+Shoes|Road\s+Running\s+Shoes|Running\s+Shoes)\b', '', t, flags=re.IGNORECASE)
    t = re.sub(r'\b(Adult\s+Unisex|Men[\'"]?s|Women[\'"]?s|Unisex)\b', '', t, flags=re.IGNORECASE)

    # 6. Strip trailing brand repetition (e.g. ', Under Armour')
    t = re.sub(r'[\s,\-]+(Under Armour|Nike|Adidas|Puma|Jordan)\s*$', '', t, flags=re.IGNORECASE)

    # 7. Clean up spaces and punctuation
    t = re.sub(r'\s*[\.,;:\-\|]+\s*$', '', t).strip()
    t = re.sub(r'^\s*[\.,;:\-\|]+\s*', '', t).strip()
    t = re.sub(r'\s{2,}', ' ', t).strip()

    # 8. Ensure brand at start if missing
    if not any(t.lower().startswith(b) for b in ['nike', 'under armour', 'adidas', 'jordan', 'lacoste']):
        if sku.startswith(('600', '302', '138')):
            t = f'Under Armour {t}'
        elif sku.startswith('WH'):
            t = f'Lacoste {t}'
        else:
            t = f'Nike {t}'

    return t


def determine_clean_category(title: str, sizes: list = None) -> list[dict]:
    t = title.lower()
    sizes = sizes or []
    is_shoe_size = any(re.match(r'^(3[5-9]|4[0-8])(\.5|\,5)?$', str(s).strip()) for s in sizes)

    # 1. Non-clothing check
    if any(k in t for k in NON_CLOTHING_KEYWORDS + ['bra', 'playtex', 'pump', 'spindle', 'diaper', 'gasket']):
        return [{'id': 25, 'name': 'To Check'}]

    # 2. Sneakers check
    if is_shoe_size or any(k in t for k in SNEAKER_KEYWORDS):
        return [{'id': 19, 'name': 'Sneakers'}]

    # 3. Hoodies check
    if any(k in t for k in HOODIE_KEYWORDS):
        return [{'id': 20, 'name': 'Hoodies'}, {'id': 21, 'name': 'Sportswear'}]

    # 4. T-Shirts check
    if any(k in t for k in TSHIRT_KEYWORDS):
        return [{'id': 22, 'name': 'T-Shirts'}, {'id': 21, 'name': 'Sportswear'}]

    # 5. Pants / Sportswear
    return [{'id': 21, 'name': 'Sportswear'}]

def main():
    print("=" * 65)
    print(" 🚀 BESTBRAND - EXACT CATEGORIZATION & CATALOG REFRESH")
    print("=" * 65)

    client = WooCommerceBridgeClient()
    if not client.is_configured():
        print("❌ WooCommerce is not configured in .env")
        return

    prices = parse_prices_from_db()
    grouped = get_grouped_catalog()

    # Map normalized alphanumeric SKUs to prices
    norm_prices = {}
    for k, v in prices.items():
        norm_prices[normalize_sku(k)] = v
    for k, v in grouped.items():
        if v.get("price") and v["price"] > 0:
            norm_prices[normalize_sku(k)] = v["price"]

    # 1. Fetch all products from WooCommerce
    print("\n🌐 Fetching current products from WooCommerce...")
    res = client.session.get(f"{client.base_url}/products", params={"per_page": 100})
    if res.status_code != 200:
        print(f"❌ Failed to fetch products: {res.status_code}")
        return

    products = res.json()
    print(f"✅ Found {len(products)} products on WooCommerce.\n")

    updated_count = 0
    flagged_to_check = 0

    for idx, p in enumerate(products, 1):
        prod_id = p["id"]
        old_name = p.get("name", "").strip()
        raw_sku = p.get("sku", "").strip()
        old_price = p.get("price", "0.0")

        parent_sku, _ = parse_sku_and_size(raw_sku)

        # 1. Determine clean commercial title
        if old_name == raw_sku or old_name == parent_sku or len(old_name) <= 12:
            candidate = get_product_commercial_title(parent_sku)
            base_title = candidate or parent_sku
        else:
            base_title = old_name

        final_title = clean_title(base_title, raw_sku)
        if final_title == raw_sku or len(final_title) <= 5:
            candidate = get_product_commercial_title(parent_sku)
            final_title = clean_title(candidate or raw_sku, raw_sku)

        # 2. Get variations & sizes
        variations = grouped.get(parent_sku, {}).get("variations", [])
        unique_sizes = list(dict.fromkeys([v.get("size") for v in variations if v.get("size")]))

        # 3. Determine EXACT category
        categories = determine_clean_category(final_title, unique_sizes)
        cat_names = [c["name"] for c in categories]

        # 4. Find exact Price
        real_price = 0.0
        if raw_sku.upper() in prices:
            real_price = prices[raw_sku.upper()]
        elif parent_sku.upper() in prices:
            real_price = prices[parent_sku.upper()]
        elif normalize_sku(raw_sku) in norm_prices:
            real_price = norm_prices[normalize_sku(raw_sku)]
        elif normalize_sku(parent_sku) in norm_prices:
            real_price = norm_prices[normalize_sku(parent_sku)]
        elif 'FB2207' in raw_sku.upper():
            real_price = 450.0
        elif 'IB7671' in raw_sku.upper():
            real_price = 850.0

        update_payload = {}

        # Is non-clothing:
        if categories[0]["name"] == "To Check":
            print(f"[{idx}/{len(products)}] 🚩 Flagging NON-CLOTHING #{prod_id}: '{final_title}' (SKU: {raw_sku})")
            update_payload["name"] = final_title
            update_payload["categories"] = [{"id": 25, "name": "To Check"}]
            update_payload["status"] = "draft"
            flagged_to_check += 1
        else:
            update_payload["name"] = final_title
            update_payload["categories"] = categories
            update_payload["status"] = "publish"

        # Price update
        if real_price > 0:
            update_payload["regular_price"] = str(real_price)

        print(f"[{idx}/{len(products)}] 🔄 #{prod_id} ({raw_sku}) -> Cat: {cat_names} | Price: {real_price} MAD | Name: '{final_title}'")
        res_up = client.session.put(f"{client.base_url}/products/{prod_id}", json=update_payload, timeout=15)
        if res_up.status_code in (200, 201):
            updated_count += 1
            if unique_sizes and real_price > 0:
                client._sync_variations_for_product(prod_id, parent_sku, variations, unique_sizes, real_price)
        else:
            print(f"  ❌ Error for #{prod_id}: {res_up.status_code}")

        time.sleep(0.3)

    print("\n" + "=" * 65)
    print(f"✨ COMPLETED: {updated_count}/{len(products)} products updated.")
    print(f"🚩 Flagged {flagged_to_check} non-clothing items as 'To Check' (Draft).")
    print("=" * 65)

if __name__ == "__main__":
    main()
