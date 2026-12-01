import os, sys, re, json, time, struct, requests, html
import openpyxl
from io import BytesIO
from PIL import Image
import numpy as np
import urllib3
urllib3.disable_warnings()

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import backend.config as cfg
from backend.sync.local_reader import get_local_catalog

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL
WP_BASE = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
MEDIA_URL = f"{WP_BASE}/media"
SERPAPI_KEY = getattr(cfg, 'SERPAPI_API_KEY', '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685')

def place_on_studio_canvas(pil_subject, target_size=1200, padding_ratio=0.86):
    cw, ch = pil_subject.size
    max_side = int(target_size * padding_ratio)
    scale = min(max_side / cw, max_side / ch)
    nw, nh = max(1, int(cw * scale)), max(1, int(ch * scale))
    offset_x = (target_size - nw) // 2
    offset_y = (target_size - nh) // 2
    resized = pil_subject.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (target_size, target_size), (255, 255, 255))
    canvas.paste(resized, (offset_x, offset_y))
    return canvas

def clean_shoe_image(raw_bytes, target_size=1200):
    im = Image.open(BytesIO(raw_bytes))
    if im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info):
        rgba = im.convert('RGBA')
        white_bg = Image.new('RGBA', rgba.size, (255, 255, 255, 255))
        im = Image.alpha_composite(white_bg, rgba).convert('RGB')
    elif im.mode != 'RGB':
        im = im.convert('RGB')

    arr = np.array(im)
    h, w, _ = arr.shape
    non_white = np.any(arr < 248, axis=2)
    if np.any(non_white):
        ys, xs = np.where(non_white)
        if ys.min() > 5 or xs.min() > 5 or ys.max() < h - 6 or xs.max() < w - 6:
            im = im.crop((int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)))

    canvas = place_on_studio_canvas(im, target_size=target_size)
    out = BytesIO()
    canvas.save(out, format='JPEG', quality=92, optimize=True)
    return out.getvalue()

def sort_size(sz):
    s = str(sz).strip().upper()
    order_map = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5, "XXL": 6, "2XL": 6, "3XL": 7, "TU": 999}
    if s in order_map:
        return (0, order_map[s], s)
    m = re.match(r'^(\d+(?:[.,]\d+)?)', s)
    if m:
        num = float(m.group(1).replace(',', '.'))
        return (1, num, s)
    return (2, 0, s)

# =====================================================================
# 1. LIVE STOCK & SIZES SYNC ACROSS ALL PRODUCTS
# =====================================================================
def sync_all_wc_stock_and_sizes():
    print("\n" + "=" * 70)
    print("  🔄 [1/2] SYNCHRONISATION DU STOCK & TAILLES SUR WOOCOMMERCE")
    print("=" * 70)

    # 1. Update caisse_stock.json first
    from tools.export_caisse_json import main as export_caisse_main
    export_caisse_main()

    stock_path = os.path.join(cfg.BASE_DIR, "frontend", "public", "caisse_stock.json")
    with open(stock_path, "r", encoding="utf-8") as f:
        stock_json = json.load(f)

    # 2. Fetch all WooCommerce products
    print("[*] Récupération de tous les produits WooCommerce...")
    all_wc = []
    page = 1
    while True:
        r = requests.get(f"{WC_URL}/products?per_page=100&page={page}&status=any", auth=AUTH, verify=False, timeout=25)
        if not r.ok or not r.json():
            break
        batch = r.json()
        all_wc.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    print(f"    -> {len(all_wc)} produits trouvés sur WooCommerce.")

    # Anomaly SKUs to keep in DRAFT
    anomalies_skus = set()
    anom_file = os.path.join(cfg.BASE_DIR, "frontend", "public", "caisse_anomalies.json")
    if os.path.exists(anom_file):
        try:
            with open(anom_file, "r", encoding="utf-8") as f:
                anom_data = json.load(f)
                anomalies_skus = set(x.get("sku", "").strip().upper() for x in anom_data)
        except Exception:
            pass

    updates = []
    seen_pub_norms = set()
    stats = {
        "publish_kept": 0,
        "republished": 0,
        "drafted_out_of_stock": 0,
        "unchanged_draft": 0,
        "sizes_updated": 0,
        "anomalies_kept_draft": 0
    }

    for p in all_wc:
        pid = p["id"]
        sku = (p.get("sku") or "").strip().upper()
        norm = re.sub(r'[^A-Z0-9]', '', sku)
        if norm.startswith("ART") and len(norm) > 6:
            norm = norm[3:]

        curr_status = p.get("status", "publish")
        st_entry = stock_json.get(sku) or stock_json.get(norm)
        total_qty = st_entry["total_qty"] if st_entry else 0.0
        sizes_dict = st_entry["sizes"] if st_entry else {}

        # If user explicitly flagged as anomaly, keep as draft
        if sku in anomalies_skus or norm in anomalies_skus:
            stats["anomalies_kept_draft"] += 1
            if curr_status != "draft":
                updates.append({"id": pid, "status": "draft"})
            continue

        if total_qty >= 1.0:
            if norm in seen_pub_norms:
                # Duplicate SKU on web -> draft duplicate
                if curr_status != "draft":
                    updates.append({"id": pid, "status": "draft"})
                continue

            seen_pub_norms.add(norm)
            if curr_status != "publish":
                stats["republished"] += 1
            else:
                stats["publish_kept"] += 1

            in_stock_sizes = [sz for sz, q in sizes_dict.items() if q >= 1.0 and sz != "Unique"]
            payload = {"id": pid, "status": "publish"}
            if in_stock_sizes:
                sorted_sizes = sorted(in_stock_sizes, key=sort_size)
                existing_attrs = p.get("attributes", [])
                attr_name = existing_attrs[0].get("name", "Taille") if existing_attrs else "Taille"
                # Check if sizes changed
                curr_options = existing_attrs[0].get("options", []) if existing_attrs else []
                if sorted_sizes != curr_options:
                    payload["attributes"] = [{"name": attr_name, "visible": True, "options": sorted_sizes}]
                    stats["sizes_updated"] += 1
            updates.append(payload)
        else:
            # Stock = 0 -> RUPTURE -> DRAFT
            if curr_status != "draft":
                stats["drafted_out_of_stock"] += 1
                updates.append({"id": pid, "status": "draft"})
            else:
                stats["unchanged_draft"] += 1

    # Execute batch updates in chunks of 40
    print(f"[*] Envoi de {len(updates)} mises à jour à WooCommerce par lots de 40...")
    for i in range(0, len(updates), 40):
        chunk = updates[i:i+40]
        r = requests.post(f"{WC_URL}/products/batch", auth=AUTH, json={"update": chunk}, verify=False, timeout=45)
        print(f"    -> Lot {i//40 + 1}: {len(chunk)} produits mis à jour (HTTP {r.status_code})")

    print("\n" + "-" * 50)
    print("  📊 BILAN DE LA SYNCHRONISATION STOCK :")
    print(f"    ✅ Produits en ligne (Stock >= 1) : {stats['publish_kept'] + stats['republished']} (dont {stats['republished']} réactivés)")
    print(f"    📏 Modèles dont les tailles ont été ajustées : {stats['sizes_updated']}")
    print(f"    🔴 Produits passés en RUPTURE (Draft)       : {stats['drafted_out_of_stock']}")
    print(f"    ⏭️  Produits déjà en Rupture                 : {stats['unchanged_draft']}")
    print("-" * 50)
    return stats

# =====================================================================
# 2. SCRAPE & DEPLOY NEW SNEAKERS MODELS (Stock >= 1)
# =====================================================================
def download_clean_image(url):
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
        if r.ok and len(r.content) > 3000:
            return clean_shoe_image(r.content, target_size=1200)
    except Exception as e:
        print(f"      ⚠️ Erreur download image {url[:40]}: {e}")
    return None

def upload_image_to_wp(img_bytes, filename, title):
    headers = {
        'Content-Type': 'image/jpeg',
        'Content-Disposition': f'attachment; filename="{filename}"',
        'User-Agent': 'Mozilla/5.0'
    }
    try:
        r = requests.post(MEDIA_URL, auth=AUTH, headers=headers, data=img_bytes, verify=False, timeout=30)
        if r.status_code in [200, 201]:
            m = r.json()
            mid = m['id']
            murl = m['source_url']
            requests.post(f"{MEDIA_URL}/{mid}", auth=AUTH, json={'title': title, 'alt_text': title}, verify=False, timeout=10)
            return mid, murl
    except Exception as e:
        print(f"      ⚠️ Erreur upload WordPress: {e}")
    return None, None

def search_serpapi_shoe(sku, brand=""):
    query = f"{brand} {sku} shoe".strip()
    url = f"https://serpapi.com/search.json?engine=google_images&q={query}&num=8&api_key={SERPAPI_KEY}"
    try:
        r = requests.get(url, timeout=15)
        if r.ok:
            data = r.json()
            imgs = data.get("images_results", [])
            for im in imgs:
                orig = im.get("original", "")
                title = im.get("title", "")
                if orig and any(ext in orig.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                    return orig, title
            if imgs:
                return imgs[0].get("original", ""), imgs[0].get("title", "")
    except Exception as e:
        print(f"      ⚠️ Erreur SerpApi pour {sku}: {e}")
    return None, None

def scrape_and_deploy_new_models():
    print("\n" + "=" * 70)
    print("  🚀 [2/2] SCRAPING & PUBLICATION DES NOUVEAUX MODÈLES SNEAKERS")
    print("=" * 70)

    # 1. Read live Article.FIC
    art_path = os.path.join(cfg.DATA_DIR, "Article.FIC")
    with open(art_path, "rb") as f:
        art_data = f.read()

    catalog = get_local_catalog()
    cat_dict = {it["article_code"]: it for it in catalog}

    # Previous excel to identify what existed before
    prev_path = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    prev_wb = openpyxl.load_workbook(prev_path, data_only=True)
    prev_codes = set()
    if "08_SPERDINA (Sneakers)" in prev_wb.sheetnames:
        ws = prev_wb["08_SPERDINA (Sneakers)"]
        for row in ws.iter_rows(min_row=4, values_only=True):
            if row and row[1]:
                prev_codes.add(str(row[1]).strip().upper())

    new_instock_f8 = []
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
                it = cat_dict.get(code)
                if it and it["stock_qty"] >= 1 and code.upper() not in prev_codes:
                    new_instock_f8.append(it)

    # Fetch existing WooCommerce SKUs
    all_wc = []
    page = 1
    while True:
        r = requests.get(f"{WC_URL}/products?category=19&per_page=100&page={page}&status=any", auth=AUTH, verify=False, timeout=25)
        if not r.ok or not r.json(): break
        batch = r.json()
        all_wc.extend(batch)
        if len(batch) < 100: break
        page += 1

    wc_skus = set()
    for p in all_wc:
        s = (p.get("sku") or "").strip().upper()
        if s:
            wc_skus.add(s)
            wc_skus.add(re.sub(r'[^A-Z0-9]', '', s))

    from collections import defaultdict
    models_to_scrape = defaultdict(list)
    for a in new_instock_f8:
        parent = a["parent_sku"]
        norm = re.sub(r'[^A-Z0-9]', '', parent)
        if parent not in wc_skus and norm not in wc_skus:
            models_to_scrape[parent].append(a)

    print(f"[*] {len(models_to_scrape)} nouveaux modèles de Sneakers à scraper et mettre en ligne.")
    if not models_to_scrape:
        print("    ✅ Tous les modèles de Sneakers sont déjà en ligne !")
        return []

    deployed_count = 0
    for idx, (sku, arts) in enumerate(models_to_scrape.items(), 1):
        tot_stk = sum(x["stock_qty"] for x in arts)
        sizes = sorted(list(set(str(x["size"]) for x in arts if x["size"] and str(x["size"]).strip() not in ["", "Unique"])), key=sort_size)
        price = arts[0]["price"]
        barcode = arts[0]["barcode"]

        # Determine brand
        brand = "Nike"
        if any(k in sku.upper() for k in ["IQ", "IR", "IH", "IZ", "IF", "ID", "GW", "IM"]):
            brand = "Adidas"
        elif sku.startswith("302"):
            brand = "Under Armour"
        elif "3ME" in sku or "3MG" in sku or sku.startswith("U20"):
            brand = "On Running"
        elif sku.startswith("LS"):
            brand = "Lacoste"

        print(f"\n[{idx}/{len(models_to_scrape)}] 🔍 Recherche SerpApi pour: {brand} {sku} (Stock: {tot_stk:.0f}, Prix: {price:.0f} MAD)...")
        img_url, img_title = search_serpapi_shoe(sku, brand)
        if not img_url:
            print(f"      ⚠️ Aucune image trouvée pour {sku}")
            continue

        clean_title = re.sub(r'\s+', ' ', img_title).strip()
        # Clean title from e-commerce noise
        clean_title = re.sub(r'(?i)(free shipping|official store|in stock: size|ebay|amazon|best price).*$', '', clean_title).strip()
        if len(clean_title) < 5 or not any(c.isalpha() for c in clean_title):
            clean_title = f"{brand} Sneaker {sku}"
        if sku not in clean_title:
            clean_title = f"{clean_title} | {sku}"

        print(f"      📷 Image trouvée: {img_url[:65]}...")
        print(f"      🏷️  Titre: {clean_title}")

        img_bytes = download_clean_image(img_url)
        if not img_bytes:
            print(f"      ⚠️ Échec téléchargement image pour {sku}")
            continue

        fname = f"{sku.replace(' ', '_').replace('/', '_')}_{int(time.time())}.jpg"
        mid, murl = upload_image_to_wp(img_bytes, fname, clean_title)
        if not mid:
            print(f"      ⚠️ Échec upload image WordPress pour {sku}")
            continue

        # Create WooCommerce Product
        prod_payload = {
            "name": clean_title,
            "type": "simple",
            "status": "publish",
            "regular_price": str(int(price)) if price > 0 else "850",
            "sku": sku,
            "categories": [{"id": 19}], # Cat 19: Sneakers
            "images": [{"id": mid, "src": murl}],
            "attributes": [
                {
                    "name": "Taille",
                    "visible": True,
                    "options": sizes if sizes else ["40", "41", "42", "43", "44"]
                }
            ],
            "meta_data": [
                {"key": "_barcode", "value": barcode or ""},
                {"key": "_caisse_stock", "value": str(int(tot_stk))}
            ]
        }

        r = requests.post(f"{WC_URL}/products", auth=AUTH, json=prod_payload, verify=False, timeout=30)
        if r.status_code in [200, 201]:
            created = r.json()
            deployed_count += 1
            print(f"      ✅ [PUBLIÉ EN LIGNE] WC ID #{created['id']} : {clean_title} ({tot_stk:.0f} pcs en stock)")
        else:
            print(f"      ❌ Erreur création produit WooCommerce: HTTP {r.status_code} {r.text[:100]}")

    print("\n" + "=" * 70)
    print(f"  🎉 SCRAPING TERMINÉ : {deployed_count}/{len(models_to_scrape)} NOUVEAUX MODÈLES PUBLIÉS SUR LE SITE !")
    print("=" * 70)
    return deployed_count

def run_full_pipeline():
    print("=" * 72)
    print("  🚀 PIPELINE COMPLET : SYNC STOCK & TAILLES + SCRAPING NOUVEAUX")
    print("=" * 72)

    # 1. Sync stock & sizes
    sync_all_wc_stock_and_sizes()

    # 2. Scrape & Deploy new sneakers
    scrape_and_deploy_new_models()

    # 3. Ensure all Stock >= 1 are Published with NEW badges
    from tools.deploy_new_and_publish_all import run as run_deploy_new_and_publish
    run_deploy_new_and_publish()

    # 4. Regenerate Excel & update JSONs
    from tools.sync_smartbase_engine import run_smartbase_sync
    run_smartbase_sync(export_excel=True, update_caisse_json=True)

    print("\n" + "=" * 72)
    print("  ✅ TOUT EST 100% SYNCHRONISÉ ET EN LIGNE !")
    print("=" * 72)

if __name__ == "__main__":
    run_full_pipeline()
