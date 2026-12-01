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

family_9_articles = []
for m in re.finditer(rb'AR\d{7}', art_data):
    idx = m.start()
    code = m.group(0).decode()
    tombstone = art_data[idx-8:idx]
    is_deleted = (tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4)
    fam_bytes = art_data[idx-16:idx-8]
    fam_id = struct.unpack('<Q', fam_bytes)[0] if len(fam_bytes) == 8 else 0
    if fam_id == 9:
        cat_info = cat_dict.get(code, {})
        family_9_articles.append({
            'code': code,
            'is_deleted': is_deleted,
            'info': cat_info
        })

print(f"Total KASSADORA records in DB: {len(family_9_articles)}")
active = [a for a in family_9_articles if not a['is_deleted']]
deleted = [a for a in family_9_articles if a['is_deleted']]
print(f"Active KASSADORA: {len(active)}, Deleted: {len(deleted)}")

# Group by parent SKU
grouped = {}
for a in active:
    info = a['info']
    raw_parent = info.get('parent_sku') or info.get('reference', '')
    # Strip clothing size suffix (S, M, L, XL, XXL, etc.)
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

# Check WooCommerce status for each parent model
auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
url = f"{cfg.WEB_API_URL}/products"

print(f"{'#':2} | {'Parent SKU':16} | {'Articles':8} | {'Tailles':20} | {'Prix Caisse':11} | {'Status Site':12}")
print("-" * 80)

model_summary = []
idx = 1
for p_sku, arts in sorted(grouped.items()):
    sizes_str = ", ".join(sorted(set(str(x['size']) for x in arts)))
    prices_str = ", ".join(sorted(set(str(int(x['price'])) for x in arts))) + " MAD"
    
    # Check WC
    site_status = "NON PUBLIE (0)"
    try:
        r = requests.get(url, auth=auth, verify=False, params={'search': p_sku}, timeout=5)
        if r.ok:
            wc_items = [it for it in r.json() if p_sku.lower() in it.get('sku', '').lower() or p_sku.lower() in it.get('name', '').lower()]
            if wc_items:
                site_status = f"EN LIGNE (#{wc_items[0]['id']})"
    except:
        pass

    print(f"{idx:2} | {p_sku:16} | {len(arts):2} art     | {sizes_str:20} | {prices_str:11} | {site_status:12}")
    model_summary.append({
        "sku": p_sku,
        "count": len(arts),
        "sizes": sizes_str,
        "prices": prices_str,
        "status": site_status,
        "articles": arts
    })
    idx += 1
