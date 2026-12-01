import os, sys, struct, re, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

import urllib3
urllib3.disable_warnings()
import requests
import backend.config as cfg
from backend.sync.local_reader import get_local_catalog

art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    data = f.read()

catalog = get_local_catalog()
cat_dict = {it['article_code']: it for it in catalog}

# Serper search helper
def get_commercial_info(sku):
    if not cfg.SERPER_API_KEY:
        return sku, ""
    try:
        url = 'https://google.serper.dev/search'
        headers = {'X-API-KEY': cfg.SERPER_API_KEY, 'Content-Type': 'application/json'}
        res = requests.post(url, headers=headers, json={'q': f'{sku} kids shoes sneakers', 'num': 2}, timeout=10)
        if res.ok:
            items = res.json().get('organic', [])
            if items:
                return items[0].get('title', sku), items[0].get('snippet', '')
    except Exception as e:
        print(f"Serper error for {sku}: {e}")
    return sku, ""

items_18 = []
for m in re.finditer(rb'AR\d{7}', data):
    idx = m.start()
    code = m.group(0).decode()
    tombstone = data[idx-8:idx]
    is_deleted = (tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4)
    fam_bytes = data[idx-16:idx-8]
    fam_id = struct.unpack('<Q', fam_bytes)[0] if len(fam_bytes) == 8 else 0
    if fam_id == 18:
        cat_info = cat_dict.get(code, {})
        items_18.append({
            'code': code,
            'is_deleted': is_deleted,
            'cat_info': cat_info
        })

print(f"Total SP KIDS records in DB: {len(items_18)}")

# Group by parent SKU
grouped = {}
for it in items_18:
    info = it['cat_info']
    raw_parent = info.get('parent_sku') or info.get('reference', '')
    clean_parent = re.sub(r'^(\d{7})\s+(\d{3})$', r'\1-\2', raw_parent.strip())
    
    if clean_parent not in grouped:
        grouped[clean_parent] = []
    grouped[clean_parent].append({
        'article_code': it['code'],
        'reference': info.get('reference'),
        'size': info.get('size'),
        'price': info.get('price'),
        'barcode': info.get('barcode'),
        'is_deleted': it['is_deleted']
    })

print(f"Total Unique Parent Models: {len(grouped)}")

report_lines = [
    "=" * 75,
    "        RAPPORT COMPARATIF OFFICIEL : FAMILLE SP KIDS (KIDS SHOES)        ",
    "=" * 75,
    "",
    "1. STATISTIQUES GENERALES :",
    f"   - Total Articles f Caisse (avec pointures) : {len(items_18)} articles",
    f"   - Total Modeles f Caisse (Parents)         : {len(grouped)} modeles uniques",
    f"   - Modeles Actifs                           : {len([m for m, arts in grouped.items() if any(not a['is_deleted'] for a in arts)])} modeles",
    "   - Famille Smart Caisse                     : ID 18 ('SP KIDS')",
    "",
    "-" * 75,
    "2. DETAIL DES MODELES ET POINTURES (CAISSE) :",
    "-" * 75
]

idx = 1
for p_sku, arts in sorted(grouped.items()):
    title, snippet = get_commercial_info(p_sku)
    active_arts = [a for a in arts if not a['is_deleted']]
    sizes_str = ", ".join([f"Pointure {a['size']} ({a['price']} MAD)" for a in active_arts])
    report_lines.append(f"{idx}. Modele Caisse : '{p_sku}'")
    report_lines.append(f"   - Titre Officiel : {title}")
    report_lines.append(f"   - SKU Normalise  : {p_sku}")
    report_lines.append(f"   - Prix Caisse    : {active_arts[0]['price'] if active_arts else 0} MAD")
    report_lines.append(f"   - Total Pointures: {len(active_arts)} pointure(s) -> [{sizes_str}]")
    for a in active_arts:
        report_lines.append(f"     * {a['article_code']} -> Pointure: {a['size']} | Code-barres: {a['barcode']}")
    report_lines.append("")
    idx += 1

out_path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\SP_KIDS.txt"
with open(out_path, 'w', encoding='utf-8') as f:
    f.write("\n".join(report_lines))

print(f"Wrote report to {out_path} successfully!")
for line in report_lines:
    print(line)
