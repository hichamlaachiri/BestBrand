from backend.sync.ecommerce_client import WooCommerceBridgeClient
from backend.config import DATA_DIR
from backend.scraper import parse_sku_and_size
import re, struct
from collections import defaultdict

# 1. Map Famille ID to Name
fam_data = (DATA_DIR / 'Famille.FIC').read_bytes()
fam_names = {}
for m in re.finditer(b'\xff([\x00-\x40])\x00\x00\x00\x00\x00\x00\x00([A-Za-z0-9\\s/]{3,30})\x00', fam_data):
    fam_names[m.group(1)[0]] = m.group(2).decode('latin1', 'ignore').strip()

# 2. Parse Article.FIC to map Parent SKU -> Famille Name
art_data = (DATA_DIR / 'Article.FIC').read_bytes()
art_matches = list(re.finditer(b'AR[0-9]{7}', art_data))

sku_to_fam = {}
fam_total_models = defaultdict(set)
fam_total_articles = defaultdict(int)

for m in art_matches:
    idx = m.start()
    raw_desig = art_data[idx-85:idx-10].decode('latin1', 'ignore').split('\x00')[0].strip()
    if not raw_desig:
        continue
    parent_sku, _ = parse_sku_and_size(raw_desig)
    fam_id = struct.unpack('<I', art_data[idx-16:idx-12])[0]
    fam_name = fam_names.get(fam_id, f'Famille #{fam_id}')
    sku_to_fam[parent_sku] = fam_name
    fam_total_models[fam_name].add(parent_sku)
    fam_total_articles[fam_name] += 1

# 3. Fetch all online products from WooCommerce
client = WooCommerceBridgeClient()
online_skus = set()
for page in range(1, 10):
    res = client.session.get(f'{client.base_url}/products', params={'per_page': 100, 'page': page})
    if res.status_code != 200:
        break
    items = res.json()
    if not items:
        break
    for p in items:
        if p.get('sku'):
            online_skus.add(p['sku'].strip())

# 4. Count uploaded vs remaining per family
fam_uploaded = defaultdict(int)
for sku in online_skus:
    fam = sku_to_fam.get(sku, 'Autres / Sans référence')
    fam_uploaded[fam] += 1

print('=' * 85)
print(f"{'FAMILLE GESTCAISSE':<22} | {'ARTICLES':<10} | {'MODELES':<10} | {'EN LIGNE':<10} | {'RESTE':<10} | {'STATUT'}")
print('=' * 85)

all_fams = sorted(list(fam_names.values()))
for fam in all_fams:
    total_arts = fam_total_articles.get(fam, 0)
    total_mods = len(fam_total_models.get(fam, []))
    uploaded = fam_uploaded.get(fam, 0)
    remain = max(0, total_mods - uploaded)
    
    if uploaded == 0:
        status = '❌ Mazal ma t-uploadach'
    elif uploaded >= total_mods and total_mods > 0:
        status = '✅ Kamla 100%'
    else:
        pct = round(uploaded / total_mods * 100) if total_mods else 0
        status = f'⏳ {pct}% ({uploaded}/{total_mods})'
        
    print(f"{fam:<22} | {total_arts:<10} | {total_mods:<10} | {uploaded:<10} | {remain:<10} | {status}")

if fam_uploaded.get('Autres / Sans référence'):
    other_cnt = fam_uploaded['Autres / Sans référence']
    print(f"{'Autres / Importés':<22} | {'-':<10} | {'-':<10} | {other_cnt:<10} | {'0':<10} | {'✅ En ligne'}")

print('=' * 85)
