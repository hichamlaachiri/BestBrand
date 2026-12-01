import sys, os, re, struct
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg

art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    art_data = f.read()

targets = [b'137338957641', b'137338957361', b'MMAB00171', b'1364190', b'FZ7221', b'Fz7221']

for t in targets:
    for m in re.finditer(t, art_data):
        idx = m.start()
        start = max(0, idx - 100)
        end = min(len(art_data), idx + 150)
        chunk = art_data[start:end]
        ar_match = re.search(rb'AR\d{7}', chunk)
        ar_code = ar_match.group(0).decode() if ar_match else "No AR"
        printable = "".join(chr(c) if 32 <= c <= 126 else " " for c in chunk)
        print(f"Target: {t.decode()} | AR: {ar_code} | Pos: {idx}\n  Context: {printable}\n")
