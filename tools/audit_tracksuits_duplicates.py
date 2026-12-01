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

print(f"Total published products: {len(all_prods)}")
print(f"Total Tracksuits published: {len(tracksuits)}")

def clean_title_for_comparison(t):
    # Remove SKU part after | or -
    t = re.sub(r'\|.*$', '', t)
    t = re.sub(r'\s+', ' ', t).strip().lower()
    return t

def get_base_sku(sku):
    # Strip sizes and suffixes like 4M, XL, L, S, etc.
    s = str(sku or '').strip().upper()
    s = re.sub(r'\s+(XS|S|M|L|XL|XXL|2XL|3XL|4M|3S|5L|6XL|035-MD|MD|SM)$', '', s)
    return s

by_clean_title = defaultdict(list)
by_base_sku = defaultdict(list)
by_sku = defaultdict(list)
by_image = defaultdict(list)

for p in tracksuits:
    ct = clean_title_for_comparison(p['name'])
    sku = (p.get('sku') or '').strip().upper()
    bsku = get_base_sku(sku)
    
    by_clean_title[ct].append(p)
    if sku:
        by_sku[sku].append(p)
    if bsku:
        by_base_sku[bsku].append(p)
    
    # check first image url
    imgs = p.get('images', [])
    if imgs:
        src = imgs[0].get('src', '')
        # extract filename
        fname = src.split('/')[-1]
        by_image[fname].append(p)

print("\n" + "=" * 80)
print("1. DUPLICATE BY BASE SKU ROOT")
print("=" * 80)
dup_base_skus = {k: v for k, v in by_base_sku.items() if len(v) > 1}
for bsku, prods in dup_base_skus.items():
    print(f"\n[BASE SKU: {bsku}] ({len(prods)} products):")
    for p in prods:
        sizes = [a.get('options') for a in p.get('attributes', []) if a.get('name', '').lower() == 'taille']
        print(f"  -> ID #{p['id']} | SKU: '{p.get('sku')}' | Name: {p['name'][:55]} | Sizes: {sizes} | Price: {p.get('regular_price')}")

print("\n" + "=" * 80)
print("2. DUPLICATE BY CLEAN TITLE")
print("=" * 80)
dup_titles = {k: v for k, v in by_clean_title.items() if len(v) > 1}
for ct, prods in dup_titles.items():
    print(f"\n[TITLE: {ct}] ({len(prods)} products):")
    for p in prods:
        print(f"  -> ID #{p['id']} | SKU: '{p.get('sku')}' | Name: {p['name']} | Price: {p.get('regular_price')}")

print("\n" + "=" * 80)
print("3. DUPLICATE BY SAME IMAGE FILENAME")
print("=" * 80)
dup_images = {k: v for k, v in by_image.items() if len(v) > 1 and k}
for fname, prods in dup_images.items():
    print(f"\n[IMAGE: {fname}] ({len(prods)} products):")
    for p in prods:
        print(f"  -> ID #{p['id']} | SKU: '{p.get('sku')}' | Name: {p['name']}")
