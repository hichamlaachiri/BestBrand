import sys, os, struct, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
from backend.sync.local_reader import get_local_catalog
from collections import defaultdict

catalog = get_local_catalog()
cat_dict = {it['article_code']: it for it in catalog}

art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    art_data = f.read()

f8_articles = []
for m in re.finditer(rb'AR\d{7}', art_data):
    idx = m.start()
    code = m.group(0).decode()
    tombstone = art_data[idx-8:idx]
    if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
        continue
    fam_bytes = art_data[idx-16:idx-8]
    if len(fam_bytes) == 8 and struct.unpack('<Q', fam_bytes)[0] == 8:
        f8_articles.append(cat_dict.get(code, {'article_code': code}))

def clean_shoe_parent(ref):
    r = ref.strip()
    r = re.sub(r'[\s,]+([1-4][0-9](?:[,.][0-9])?|[2-3][0-9])$', '', r)
    r = re.sub(r'^([A-Z0-9]+)\s+([A-Z0-9]{3,4})$', r'\1-\2', r)
    return r.strip().upper()

grouped = defaultdict(list)
for a in f8_articles:
    grouped[clean_shoe_parent(a.get('reference', ''))].append(a)

other = []
for p_sku, arts in grouped.items():
    s = p_sku.upper()
    known = any(s.startswith(k) for k in [
        '1201', '1202', '1203', '1011', '1012', '1191',
        'ID', 'IF', 'IG', 'IH', 'IE', 'GW', 'HP', 'HQ', 'HR', 'GY', 'GX', 'FZ', 'GZ', 'JH', 'JI', 'JS',
        'FN', 'HF', 'FQ', 'DV', 'DZ', 'FD', 'FB', 'FJ', 'CW', 'CD', 'DH', 'DJ', 'DM', 'DR', 'DQ', 'DN', 'DA', 'CZ', 'CT', 'CU', 'CI', 'CJ', 'CK', 'BQ', 'BV', 'AT', 'AQ', 'AR', 'AH', 'AJ', 'AO', 'AV', 'AA', 'CV', 'DB', 'DC', 'DD', 'DX',
        '302', '46S', '45S', '44S', '43S', '42S', '41S', '47S', '48S'
    ])
    if not known:
        other.append((p_sku, arts[0].get('reference'), arts[0].get('barcode'), arts[0].get('price'), len(arts)))

print(f"Total 'Other/Multi' models: {len(other)}")
print("Sample 35 'Other/Multi' models:")
for o in other[:35]:
    print(f"  SKU: {o[0]:25s} | Raw: {o[1]:25s} | Barcode: {str(o[2]):15s} | Price: {o[3]} | Count: {o[4]}")
