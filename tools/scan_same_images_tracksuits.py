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

# Check duplicate images (same photo used on multiple products)
img_to_prods = defaultdict(list)
for p in tracksuits:
    for img in p.get('images', []):
        src = img.get('src', '')
        # normalize filename
        fname = src.split('/')[-1].split('?')[0].lower()
        # strip timestamp suffix if needed e.g. _1794...
        fname_root = re.sub(r'_\d{9,12}', '', fname)
        img_to_prods[fname_root].append(p)

print("\n" + "=" * 80)
print("DUPLICATE PRODUCTS SHARING THE SAME IMAGE:")
print("=" * 80)
dup_imgs = {k: v for k, v in img_to_prods.items() if len(v) > 1}
seen_pairs = set()
for froot, prods in dup_imgs.items():
    ids = tuple(sorted(set(p['id'] for p in prods)))
    if len(ids) > 1 and ids not in seen_pairs:
        seen_pairs.add(ids)
        print(f"\nImage root: '{froot}' -> Products: {ids}")
        for pid in ids:
            p = next(x for x in prods if x['id'] == pid)
            print(f"   ID #{p['id']} | SKU: '{p.get('sku')}' | Name: '{p.get('name')}'")
