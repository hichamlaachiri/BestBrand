import os, sys, json, requests
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD

AUTH = (WP_USER, WP_APP_PASSWORD)

with open('frontend/public/caisse_stock.json', 'r', encoding='utf-8') as f:
    caisse_stock = json.load(f)

with open('frontend/public/caisse_sku_map.json', 'r', encoding='utf-8') as f:
    caisse_sku_map = json.load(f)

# Inspect specific groups
target_ids = [
    # Group 1: WH2574 IN 525
    [12376, 12374, 11246, 11242, 11238],
    # Group 2: WH8987 00 C5L
    [11282, 11277],
    # Group 3: 6004967-035
    [10464, 10461],
    # Group 4: 6005897
    [10470, 10467],
    # Group 5: 1387372 348
    [10883, 10871],
    # Group 6: 1376794 AVY 025
    [10873, 10872],
    # Group 7: HV0854-355
    [11047, 11046],
    # Group 8: IM9154-355
    [11083, 11082],
    # Group 9: IY1795
    [11099, 11097],
]

for g in target_ids:
    print("\n" + "=" * 60)
    print(f"GROUP: {g}")
    for pid in g:
        r = requests.get(f"{WEB_API_URL}/products/{pid}", auth=AUTH, timeout=15)
        if not r.ok:
            print(f"  ID #{pid}: Not found / error")
            continue
        p = r.json()
        sku = p.get('sku', '')
        stk_info = caisse_stock.get(sku, {})
        norm_sku = sku.upper().replace(' ', '').replace('-', '')
        if not stk_info:
            stk_info = caisse_stock.get(norm_sku, {})
        
        status = p.get('status')
        imgs = [img.get('src') for img in p.get('images', [])]
        attrs = {a.get('name'): a.get('options') for a in p.get('attributes', [])}
        
        print(f"  ID #{pid} ({status}): SKU='{sku}' | Name='{p.get('name')}'")
        print(f"       Stock Info: {stk_info}")
        print(f"       Attributes: {attrs}")
        print(f"       Images ({len(imgs)}): {imgs[:2]}")
