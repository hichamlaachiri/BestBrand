import sys, os, struct, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg

fam_path = os.path.join(cfg.DATA_DIR, 'Famille.FIC')
if os.path.exists(fam_path):
    with open(fam_path, 'rb') as f:
        data = f.read()
    # Find all printable strings of length >= 3
    print("Famille.FIC found, size:", len(data))
    matches = re.findall(rb'[A-Za-z0-9_\-\s]{3,25}', data)
    for m in set(matches):
        s = m.decode('latin1', 'ignore').strip()
        if any(k in s.upper() for k in ['SPER', 'SNEAK', 'CHAUSS', 'SHOE', 'BASKET', 'KIDS']):
            print("  Family match:", s)

# Also let's scan Article.FIC to see all family IDs and their counts
art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    art_data = f.read()

from collections import Counter
fam_counter = Counter()
for m in re.finditer(rb'AR\d{7}', art_data):
    idx = m.start()
    tombstone = art_data[idx-8:idx]
    if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
        continue
    fam_bytes = art_data[idx-16:idx-8]
    if len(fam_bytes) == 8:
        fam_id = struct.unpack('<Q', fam_bytes)[0]
        fam_counter[fam_id] += 1

print("\nActive articles per Family ID in Article.FIC:")
for fid, count in sorted(fam_counter.items()):
    print(f"  Family ID {fid:3d}: {count:4d} articles")
