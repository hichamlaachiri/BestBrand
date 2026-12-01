import sys, os, struct, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

import requests
import backend.config as cfg
from backend.sync.local_reader import get_local_catalog
import urllib3
urllib3.disable_warnings()

art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    art_data = f.read()

catalog = get_local_catalog()
cat_dict = {it['article_code']: it for it in catalog}

family_4_articles = []
for m in re.finditer(rb'AR\d{7}', art_data):
    idx = m.start()
    code = m.group(0).decode()
    tombstone = art_data[idx-8:idx]
    is_deleted = (tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4)
    fam_bytes = art_data[idx-16:idx-8]
    fam_id = struct.unpack('<Q', fam_bytes)[0] if len(fam_bytes) == 8 else 0
    if fam_id == 4:
        cat_info = cat_dict.get(code, {})
        family_4_articles.append({
            'code': code,
            'is_deleted': is_deleted,
            'info': cat_info
        })

print(f"Total SACK records in DB: {len(family_4_articles)}")
active = [a for a in family_4_articles if not a['is_deleted']]
deleted = [a for a in family_4_articles if a['is_deleted']]
print(f"Active SACK: {len(active)}, Deleted: {len(deleted)}")

# Group by parent SKU
grouped = {}
for a in active:
    info = a['info']
    raw_parent = info.get('parent_sku') or info.get('reference', '')
    clean_parent = re.sub(r'[\s\.\-]+[X2-5]*[SML]+$', '', raw_parent.strip(), flags=re.I)
    clean_parent = re.sub(r'^(\d{7})\s+(\d{3})$', r'\1-\2', clean_parent)
    grouped.setdefault(clean_parent, []).append({
        'code': a['code'],
        'reference': info.get('reference'),
        'size': info.get('size'),
        'price': info.get('price'),
        'barcode': info.get('barcode')
    })

print(f"Total Unique Parent Models: {len(grouped)}\n")

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
url = f"{cfg.WEB_API_URL}/products"

print(f"{'#':2} | {'Parent SKU':18} | {'Arts':4} | {'Prix Caisse':11} | {'Code-barres':14} | {'Ref Caisse':20}")
print("-" * 80)

idx = 1
for p_sku, arts in sorted(grouped.items()):
    prices_list = sorted(set(int(x['price']) for x in arts))
    prices_str = f"{prices_list[0]} MAD" if len(prices_list) == 1 else f"{prices_list[0]}-{prices_list[-1]} MAD"
    first_bc = arts[0]['barcode'] if arts else ""
    first_ref = arts[0]['reference'] if arts else ""
    print(f"{idx:2} | {p_sku:18} | {len(arts):2}   | {prices_str:11} | {first_bc:14} | {first_ref:20}")
    idx += 1
