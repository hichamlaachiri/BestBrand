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

# 2. Parse Article.FIC: Build normalized lookup dict
art_data = (DATA_DIR / 'Article.FIC').read_bytes()
art_matches = list(re.finditer(b'AR[0-9]{7}', art_data))

sku_to_fam = {}
norm_to_fam = {}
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
    
    sku_to_fam[parent_sku.upper()] = fam_name
    sku_to_fam[raw_desig.upper()] = fam_name
    
    # Normalized key (alphanumeric only)
    norm_key = re.sub(r'[^A-Z0-9]', '', parent_sku.upper())
    norm_to_fam[norm_key] = fam_name
    
    fam_total_models[fam_name].add(parent_sku.upper())
    fam_total_articles[fam_name] += 1

# 3. Fetch all products from WooCommerce
client = WooCommerceBridgeClient()
all_wc_products = []
for page in range(1, 10):
    res = client.session.get(f'{client.base_url}/products', params={'per_page': 100, 'page': page, 'status': 'any'})
    if res.status_code != 200:
        break
    items = res.json()
    if not items:
        break
    all_wc_products.extend(items)

print(f"Total WC products fetched: {len(all_wc_products)}")

# 4. Count by status per family
fam_published = defaultdict(int)
fam_draft = defaultdict(int)
unmatched_pub = []
unmatched_draft = []

for p in all_wc_products:
    sku = p.get('sku', '').strip()
    st = p.get('status', 'draft')
    
    # Try exact match, then normalized match, then prefix match
    fam = sku_to_fam.get(sku.upper())
    if not fam:
        norm = re.sub(r'[^A-Z0-9]', '', sku.upper())
        fam = norm_to_fam.get(norm)
    if not fam:
        parent, _ = parse_sku_and_size(sku)
        fam = sku_to_fam.get(parent.upper())
    if not fam:
        # Check if SKU starts with any parent_sku in sku_to_fam
        for k in sku_to_fam:
            if len(k) >= 5 and (sku.upper().startswith(k) or k.startswith(sku.upper())):
                fam = sku_to_fam[k]
                break

    if not fam:
        if st == 'publish':
            unmatched_pub.append(sku)
        else:
            unmatched_draft.append(sku)
        fam = 'Autres / Non reconnus'

    if st == 'publish':
        fam_published[fam] += 1
    elif st == 'draft':
        fam_draft[fam] += 1

print("\n" + "=" * 95)
print(f"{'FAMILLE GESTCAISSE':<20} | {'MODELES GC':<10} | {'PUBLISHED':<11} | {'DRAFT':<8} | {'TOTAL EN LIGNE':<14} | {'STATUT PUBLISHED'}")
print("=" * 95)

all_fams = sorted(list(fam_names.values()))
for fam in all_fams:
    total_mods = len(fam_total_models.get(fam, []))
    pub = fam_published.get(fam, 0)
    drf = fam_draft.get(fam, 0)
    total_online = pub + drf
    
    if pub >= total_mods and total_mods > 0:
        stat_pub = f"✅ 100% ({pub}/{total_mods})"
    elif pub > 0:
        pct = round(pub / total_mods * 100) if total_mods else 0
        stat_pub = f"⏳ {pct}% ({pub}/{total_mods})"
    else:
        stat_pub = "❌ 0%"
        
    print(f"{fam:<20} | {total_mods:<10} | {pub:<11} | {drf:<8} | {total_online:<14} | {stat_pub}")

print("-" * 95)
pub_other = fam_published.get('Autres / Non reconnus', 0)
drf_other = fam_draft.get('Autres / Non reconnus', 0)
print(f"{'Autres / Importés':<20} | {'-':<10} | {pub_other:<11} | {drf_other:<8} | {pub_other + drf_other:<14} | {'-'}")
print("=" * 95)

if unmatched_pub:
    print(f"\nSample unmatched PUBLISHED SKUs ({len(unmatched_pub)}):", unmatched_pub[:10])
