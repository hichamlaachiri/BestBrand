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

print(f"Total Tracksuits: {len(tracksuits)}")

# Extract brand and model code
def extract_model_code(sku, name):
    text = f"{sku} {name}".upper()
    # Common patterns:
    # Nike: e.g. DV9753-010, HV0854-355, FN0245-064, IM9154-355
    m_nike = re.search(r'\b([A-Z]{2}\d{4}[-_]\d{3,4})\b', text)
    if m_nike:
        return ('Nike', m_nike.group(1).replace('_', '-'))
    # Under Armour: e.g. 1387372, 6004967, 1376794
    m_ua = re.search(r'\b(13\d{5}|600\d{4})\b', text)
    if m_ua:
        # Also find color code if present e.g. 001, 025, 035, 348, 390
        m_col = re.search(r'\b(0\d{2}|[1-9]\d{2})\b', sku)
        col = m_col.group(1) if m_col else ''
        return ('UA', f"{m_ua.group(1)} {col}".strip())
    # Lacoste: e.g. WH2574, WH8987, SH9623, SH1299
    m_lac = re.search(r'\b([SW]H\d{4})\b', text)
    if m_lac:
        m_col = re.search(r'\b([A-Z0-9]{3})\b', sku)
        col = m_col.group(1) if m_col else ''
        return ('Lacoste', f"{m_lac.group(1)} {col}".strip())
    # Adidas: e.g. IY1795, IH4289, HS3617
    m_adi = re.search(r'\b([I|H|J][A-Z]\d{4})\b', text)
    if m_adi:
        return ('Adidas', m_adi.group(1))
    return ('Other', sku)

by_code = defaultdict(list)
for p in tracksuits:
    code_type, code = extract_model_code(p.get('sku', ''), p.get('name', ''))
    by_code[(code_type, code)].append(p)

print("\n" + "=" * 80)
print("DETECTED TRACKSUIT GROUPS WITH MULTIPLE PRODUCTS:")
print("=" * 80)

duplicate_groups = {}
for (ctype, ccode), prods in by_code.items():
    if len(prods) > 1 and ctype != 'Other':
        duplicate_groups[f"{ctype} {ccode}"] = prods
        print(f"\nGroup: [{ctype}] {ccode} ({len(prods)} products):")
        for p in prods:
            sizes = [a.get('options') for a in p.get('attributes', []) if a.get('name', '').lower() == 'taille']
            print(f"   ID #{p['id']} | SKU: '{p.get('sku')}' | Name: '{p.get('name')[:55]}' | Sizes: {sizes} | Price: {p.get('regular_price')}")

with open('tools/tracksuits_duplicate_groups.json', 'w', encoding='utf-8') as f:
    json.dump({k: [p['id'] for p in v] for k, v in duplicate_groups.items()}, f, indent=2)

print(f"\nTotal potential duplicate groups: {len(duplicate_groups)}")
