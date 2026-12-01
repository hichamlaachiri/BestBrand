import sys
sys.path.append('.')
from backend.config import DATA_DIR, APP_DIR
from backend.sync.local_reader import LocalCaisseReader
import json

print('APP_DIR:', APP_DIR, 'exists:', APP_DIR.exists())
print('DATA_DIR:', DATA_DIR, 'exists:', DATA_DIR.exists())

reader = LocalCaisseReader()
# Read articles in family 4 (SACK)
articles = reader.get_articles_by_family(4)
print(f"Total articles in Family 4: {len(articles)}")

targets = ['MMAB00171', '1364190', 'FZ7221', 'Fz7221', '137338957641', '137338957361']
found = []
for a in articles:
    ref = str(a.get('reference', ''))
    des = str(a.get('designation', ''))
    code = str(a.get('code_article', ''))
    code_barre = str(a.get('code_barre', ''))
    all_str = f"{ref} {des} {code} {code_barre}"
    for t in targets:
        if t.lower() in all_str.lower():
            found.append(a)
            break

print(f"\nFound {len(found)} target articles in Family 4:")
for a in found:
    print(f"Code: {a.get('code_article')} | Ref: {a.get('reference')} | Desig: {a.get('designation')} | Barcode: {a.get('code_barre')} | Price: {a.get('prix_vente_ttc')}")
