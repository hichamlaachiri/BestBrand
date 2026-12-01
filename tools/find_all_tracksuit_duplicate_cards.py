import os, sys, json, requests, re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD

AUTH = (WP_USER, WP_APP_PASSWORD)

all_prods = []
page = 1
while True:
    r = requests.get(WEB_API_URL + '/products', auth=AUTH, params={'per_page': 100, 'page': page, 'status': 'publish'}, timeout=20)
    batch = r.json()
    if not batch: break
    all_prods.extend(batch)
    if len(batch) < 100: break
    page += 1

tracksuits = [p for p in all_prods if any(c.get('id') == 35 or 'tracksuit' in c.get('name', '').lower() or 'chandal' in c.get('name', '').lower() for c in p.get('categories', []))]

print(f"Total published Tracksuits: {len(tracksuits)}")

with open('frontend/public/caisse_stock.json', 'r', encoding='utf-8') as f:
    caisse_stock = json.load(f)

with open('frontend/public/caisse_sku_map.json', 'r', encoding='utf-8') as f:
    caisse_sku_map = json.load(f)

# Group products by:
# A. Base Title (before | or -)
def normalize_name(n):
    n = re.sub(r'\|.*$', '', n)
    n = re.sub(r'\b(XS|S|M|L|XL|XXL|2XL|3XL|4M|3S|5L|MD|SM)\b', '', n, flags=re.I)
    n = re.sub(r'[^a-zA-Z0-9]', '', n).lower()
    return n

by_norm_name = defaultdict(list)
for p in tracksuits:
    nn = normalize_name(p['name'])
    by_norm_name[nn].append(p)

print("\n" + "=" * 80)
print("TRACKSUIT PRODUCTS WITH MATCHING BASE TITLE:")
print("=" * 80)

for nn, prods in by_norm_name.items():
    if len(prods) > 1:
        print(f"\n--- MATCHING NAME: '{prods[0]['name'].split('|')[0].strip()}' ({len(prods)} products) ---")
        for p in prods:
            sku = p.get('sku', '')
            stk = caisse_stock.get(sku, {}).get('total_qty', 0)
            norm_s = sku.replace(' ', '').replace('-', '')
            if stk == 0:
                stk = caisse_stock.get(norm_s, {}).get('total_qty', 0)
            sizes = [a.get('options') for a in p.get('attributes', []) if a.get('name', '').lower() == 'taille']
            print(f"   ID #{p['id']} | SKU: '{sku}' | Stock: {stk} | Sizes: {sizes} | Title: '{p.get('name')}'")
