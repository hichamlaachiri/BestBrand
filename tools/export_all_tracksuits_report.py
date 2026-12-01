import os, sys, json, requests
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

# Sort by SKU
tracksuits.sort(key=lambda p: (p.get('sku') or '').upper())

with open('tools/all_tracksuits_report.txt', 'w', encoding='utf-8') as f:
    f.write(f"Total Tracksuits: {len(tracksuits)}\n\n")
    for p in tracksuits:
        attrs = [f"{a.get('name')}: {a.get('options')}" for a in p.get('attributes', [])]
        f.write(f"ID #{p['id']} | SKU: {p.get('sku')} | Name: {p.get('name')} | Price: {p.get('regular_price')} | Attrs: {attrs}\n")

print(f"Wrote all {len(tracksuits)} tracksuits to tools/all_tracksuits_report.txt")
