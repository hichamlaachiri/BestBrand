import os, sys, json, requests, openpyxl
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD

AUTH = (WP_USER, WP_APP_PASSWORD)

with open('frontend/public/caisse_stock.json', 'r', encoding='utf-8') as f:
    stk = json.load(f)

# 1. Fetch all products from WooCommerce (both publish and draft)
wc_products = []
page = 1
while True:
    r = requests.get(WEB_API_URL + '/products', auth=AUTH, params={'status': 'any', 'per_page': 100, 'page': page}, timeout=15)
    batch = r.json()
    if not batch: break
    wc_products.extend(batch)
    if len(batch) < 100: break
    page += 1

print(f"Total WC products (any status): {len(wc_products)}")

published_skus = set()
wc_by_sku = {}
wc_by_norm = {}

for p in wc_products:
    sku = p.get('sku', '').strip().upper()
    norm = sku.replace('-', '').replace(' ', '')
    if sku:
        wc_by_sku[sku] = p
        wc_by_norm[norm] = p
    
    is_pub = (p.get('status') == 'publish')
    if is_pub:
        if sku:
            published_skus.add(sku)
            published_skus.add(norm)
        for m in p.get('meta_data', []):
            if m.get('key') in ('_gestcaisse_all_skus', '_merged_skus'):
                v = m.get('value', '')
                if isinstance(v, list):
                    for s in v:
                        s_up = str(s).strip().upper()
                        published_skus.add(s_up)
                        published_skus.add(s_up.replace('-', '').replace(' ', ''))
                elif isinstance(v, str):
                    for s in v.split(','):
                        s_up = s.strip().upper()
                        published_skus.add(s_up)
                        published_skus.add(s_up.replace('-', '').replace(' ', ''))

print(f"Total published SKU variations: {len(published_skus)}")

wb = openpyxl.load_workbook('GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx', data_only=True)
unpublished_models = {}

for sname in wb.sheetnames:
    if sname.startswith('00_'): continue
    ws = wb[sname]
    for row in ws.iter_rows(min_row=4, values_only=True):
        if not row or not row[1]: continue
        code = str(row[1]).strip().upper()
        canon = str(row[2] or '').strip().upper()
        if not canon: canon = code
        
        # Check stock
        qty = 0
        if canon in stk:
            qty = stk[canon].get('total_qty', 0)
        norm = canon.replace('-', '').replace(' ', '')
        if qty == 0 and norm in stk:
            qty = stk[norm].get('total_qty', 0)
        if qty == 0 and code in stk:
            qty = stk[code].get('total_qty', 0)
            
        if qty >= 1:
            if canon not in published_skus and norm not in published_skus:
                if canon not in unpublished_models:
                    existing_wc = wc_by_sku.get(canon) or wc_by_norm.get(norm)
                    unpublished_models[canon] = {
                        'family': sname,
                        'canon': canon,
                        'desig': str(row[3] or '').strip(),
                        'size': str(row[4] or 'TU').strip(),
                        'barcode': str(row[5] or '').strip(),
                        'price': row[6] or 0,
                        'stock_qty': qty,
                        'wc_existing_id': existing_wc['id'] if existing_wc else None,
                        'wc_existing_status': existing_wc['status'] if existing_wc else None,
                        'wc_existing_images': len(existing_wc.get('images', [])) if existing_wc else 0
                    }

print(f"Total unpublished models with stock >= 1 in SmartBase: {len(unpublished_models)}")
drafts_with_images = [m for m, d in unpublished_models.items() if d['wc_existing_id'] and d['wc_existing_images'] > 0]
drafts_no_images = [m for m, d in unpublished_models.items() if d['wc_existing_id'] and d['wc_existing_images'] == 0]
need_creation = [m for m, d in unpublished_models.items() if not d['wc_existing_id']]

print(f"  -> Existing WC drafts WITH images (just need publish status + stock): {len(drafts_with_images)}")
print(f"  -> Existing WC drafts WITHOUT images: {len(drafts_no_images)}")
print(f"  -> Not in WC at all (need SerpApi search & creation): {len(need_creation)}")

with open('tools/unpublished_audit.json', 'w', encoding='utf-8') as f:
    json.dump(unpublished_models, f, indent=2, ensure_ascii=False)

for m in drafts_with_images[:10]:
    d = unpublished_models[m]
    print(f"  [DRAFT+IMG] {m} | WC ID: {d['wc_existing_id']} | Qty: {d['stock_qty']} | Desig: {d['desig']}")

for m in need_creation[:10]:
    d = unpublished_models[m]
    print(f"  [NEED CREATE] {m} | Qty: {d['stock_qty']} | Desig: {d['desig']} | Barcode: {d['barcode']}")
