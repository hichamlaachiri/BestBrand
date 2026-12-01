import sys, os, struct, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg

fam_path = os.path.join(cfg.DATA_DIR, 'Famille.FIC')
with open(fam_path, 'rb') as f:
    data = f.read()

# Let's inspect Famille.FIC records
print("Famille.FIC length:", len(data))
# Look for occurrences of SPERDINA
for m in re.finditer(rb'SPERDINA', data):
    idx = m.start()
    chunk = data[max(0, idx-30):min(len(data), idx+50)]
    printable = "".join(chr(c) if 32 <= c <= 126 else " " for c in chunk)
    print("SPERDINA record:", printable)

# Let's see some articles from Family 8
art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    art_data = f.read()

from backend.sync.local_reader import get_local_catalog
catalog = get_local_catalog()
cat_dict = {it['article_code']: it for it in catalog}

f8_articles = []
for m in re.finditer(rb'AR\d{7}', art_data):
    idx = m.start()
    code = m.group(0).decode()
    tombstone = art_data[idx-8:idx]
    if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
        continue
    fam_bytes = art_data[idx-16:idx-8]
    if len(fam_bytes) == 8:
        fid = struct.unpack('<Q', fam_bytes)[0]
        if fid == 8:
            it = cat_dict.get(code, {'article_code': code})
            f8_articles.append(it)

print(f"\nTotal Family 8 (SPERDINA) active articles: {len(f8_articles)}")
print("Sample 15 SPERDINA articles:")
for a in f8_articles[:15]:
    print(f"  Code: {a.get('article_code')} | Ref: {a.get('reference')} | Parent: {a.get('parent_sku')} | Size: {a.get('size')} | Price: {a.get('price')} MAD | Barcode: {a.get('barcode')}")
