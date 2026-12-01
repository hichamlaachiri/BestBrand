import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests, json
from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD

AUTH = (WP_USER, WP_APP_PASSWORD)

# 1. Fetch all published products from WC
products = []
page = 1
while True:
    r = requests.get(f'{WEB_API_URL}/products', auth=AUTH, params={'per_page': 100, 'page': page, 'status': 'publish'}, timeout=20)
    data = r.json()
    if not data or not isinstance(data, list):
        break
    products.extend(data)
    if len(data) < 100:
        break
    page += 1

print(f'Total published in WC: {len(products)}')

published_skus = set()
for p in products:
    sku = p.get('sku', '').strip()
    if sku:
        published_skus.add(sku.upper())
    for m in p.get('meta_data', []):
        if m.get('key') in ('_gestcaisse_all_skus', '_merged_skus'):
            val = m.get('value', '')
            if isinstance(val, list):
                for s in val:
                    published_skus.add(str(s).strip().upper())
            elif isinstance(val, str):
                try:
                    parsed = json.loads(val)
                    if isinstance(parsed, list):
                        for s in parsed:
                            published_skus.add(str(s).strip().upper())
                except:
                    for s in val.split(','):
                        published_skus.add(s.strip().upper())

# 2. Load caisse_stock.json and caisse_sku_map.json
with open('frontend/public/caisse_stock.json', 'r', encoding='utf-8') as f:
    caisse_stock = json.load(f)

with open('frontend/public/caisse_sku_map.json', 'r', encoding='utf-8') as f:
    sku_map = json.load(f)

with open('frontend/public/caisse_barcodes.json', 'r', encoding='utf-8') as f:
    caisse_barcodes = json.load(f)

unpublished_in_stock = {}
for sku, info in caisse_stock.items():
    total_stk = info.get('total_stk', 0)
    if total_stk >= 1:
        map_entry = sku_map.get(sku, {})
        canon = map_entry.get('canonical_sku', sku)
        parents = map_entry.get('all_parent_skus', [sku])
        
        is_published = False
        if canon.upper() in published_skus:
            is_published = True
        for p_sku in parents:
            if p_sku.upper() in published_skus:
                is_published = True
                break
        
        if not is_published:
            if canon not in unpublished_in_stock:
                unpublished_in_stock[canon] = {
                    'canonical_sku': canon,
                    'stock': total_stk,
                    'sizes': info.get('sizes', {}),
                    'parents': parents,
                    'family': map_entry.get('family', 'Unknown'),
                    'brand': map_entry.get('brand', 'Unknown'),
                    'article_name': map_entry.get('article_name', ''),
                    'price': map_entry.get('price', 0),
                    'barcodes': [caisse_barcodes[p] for p in parents if p in caisse_barcodes]
                }

print(f'Total unpublished canonical models with stock >= 1: {len(unpublished_in_stock)}')
with open('tools/unpublished_instock_report.json', 'w', encoding='utf-8') as f:
    json.dump(unpublished_in_stock, f, indent=2, ensure_ascii=False)

for canon, data in list(unpublished_in_stock.items())[:20]:
    print(f"{canon} | Stock: {data['stock']} | Brand: {data['brand']} | Family: {data['family']} | Name: {data['article_name']}")
