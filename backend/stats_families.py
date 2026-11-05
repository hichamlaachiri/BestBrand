from pathlib import Path
import re, struct
from collections import defaultdict
from backend.config import DATA_DIR
from backend.scraper import parse_sku_and_size

def analyze_families():
    # 1. Read Famille.FIC
    fam_path = DATA_DIR / 'Famille.FIC'
    if not fam_path.exists():
        print(f"Error: {fam_path} not found")
        return

    fam_data = fam_path.read_bytes()
    fam_names = {}
    for m in re.finditer(b'\xff([\x00-\x40])\x00\x00\x00\x00\x00\x00\x00([A-Za-z0-9\\s/]{3,30})\x00', fam_data):
        fam_id = m.group(1)[0]
        fam_name = m.group(2).decode('latin1', 'ignore').strip()
        fam_names[fam_id] = fam_name

    # 2. Read Article.FIC
    art_path = DATA_DIR / 'Article.FIC'
    if not art_path.exists():
        print(f"Error: {art_path} not found")
        return

    art_data = art_path.read_bytes()
    art_matches = list(re.finditer(b'AR[0-9]{7}', art_data))

    fam_models = defaultdict(set)
    fam_articles_count = defaultdict(int)
    total_articles = 0
    all_models = set()

    for m in art_matches:
        idx = m.start()
        # Designation is located prior to AR code
        raw_desig = art_data[idx-85:idx-10].decode('latin1', 'ignore').split('\x00')[0].strip()
        if not raw_desig:
            continue
        
        parent_sku, size = parse_sku_and_size(raw_desig)
        fam_id = struct.unpack('<I', art_data[idx-16:idx-12])[0]
        fam_name = fam_names.get(fam_id, f'Famille #{fam_id}')

        fam_models[fam_name].add(parent_sku.upper())
        fam_articles_count[fam_name] += 1
        all_models.add(parent_sku.upper())
        total_articles += 1

    print("\n" + "=" * 70)
    print(f"{'FAMILLE GESTCAISSE':<25} | {'NB MODÈLES':<15} | {'NB ARTICLES (PIÈCES/TAILLES)'}")
    print("=" * 70)

    # Sort families by article count descending
    sorted_fams = sorted(fam_articles_count.keys(), key=lambda f: fam_articles_count[f], reverse=True)

    for fam in sorted_fams:
        nb_models = len(fam_models[fam])
        nb_arts = fam_articles_count[fam]
        print(f"{fam:<25} | {nb_models:<15} | {nb_arts}")

    print("=" * 70)
    print(f"{'TOTAL GLOBAL':<25} | {len(all_models):<15} | {total_articles}")
    print("=" * 70 + "\n")

if __name__ == '__main__':
    analyze_families()
