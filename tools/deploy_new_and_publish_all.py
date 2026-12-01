import os, sys, re, json, time, requests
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

def norm_sku(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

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

def download_clean_image(url):
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        if r.ok and len(r.content) > 3000:
            return clean_shoe_image(r.content, target_size=1200)
    except Exception as e:
        print(f"      ⚠️ Erreur téléchargement image {url[:45]}: {e}")
    return None

def upload_image_to_wp(img_bytes, filename, title):
    headers = {
        'Content-Type': 'image/jpeg',
        'Content-Disposition': f'attachment; filename="{filename}"',
        'User-Agent': 'Mozilla/5.0'
    }
    try:
        r = requests.post(MEDIA_URL, auth=AUTH, headers=headers, data=img_bytes, verify=False, timeout=35)
        if r.status_code in [200, 201]:
            m = r.json()
            mid = m['id']
            murl = m['source_url']
            requests.post(f"{MEDIA_URL}/{mid}", auth=AUTH, json={'title': title, 'alt_text': title}, verify=False, timeout=10)
            return mid, murl
    except Exception as e:
        print(f"      ⚠️ Erreur upload WordPress: {e}")
    return None, None

def search_serpapi_shoe(query):
    url = f"https://serpapi.com/search.json?engine=google_images&q={requests.utils.quote(query)}&num=6&api_key={SERPAPI_KEY}"
    try:
        r = requests.get(url, timeout=20)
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
        print(f"      ⚠️ Erreur SerpApi pour {query}: {e}")
    return None, None

def run():
    print("=" * 75)
    print("  🚀 PUBLICATION DES MODÈLES STOCK >= 1 ET NON PUBLIES AVEC BADGE NEW")
    print("=" * 75)

    # 1. Update caisse stock json first
    from tools.export_caisse_json import main as export_caisse_main
    export_caisse_main()

    stock_path = os.path.join(cfg.BASE_DIR, "frontend", "public", "caisse_stock.json")
    with open(stock_path, "r", encoding="utf-8") as f:
        stock_json = json.load(f)

    # 2. Track new arrivals
    new_arrivals_file = os.path.join(cfg.BASE_DIR, "frontend", "public", "new_arrivals.json")
    new_arrivals = {}
    if os.path.exists(new_arrivals_file):
        try:
            with open(new_arrivals_file, "r", encoding="utf-8") as f:
                new_arrivals = json.load(f)
        except Exception:
            new_arrivals = {}

    # 3. Step A: Publish 21 DRAFT models that already exist in WC
    print("\n" + "=" * 50)
    print("  📦 [ÉTAPE 1/2] PUBLICATION DES 21 MODÈLES DRAFT EN STOCK")
    print("=" * 50)

    draft_skus = [
        '3026017-004', '3027596 400', '3ME10100041', '6005284 103', 'CK2630-004',
        'DD4004-001', 'DM0032-045', 'DV1680-100', 'DX4215-005', 'DX4215-014',
        'FB2207-007', 'HF9383 001', 'IH43022-084', 'IM5759-004', 'IQ6590-001',
        'IQ6605-001', 'IR0952-100', 'IR1477-010', 'IR2004-100', 'IZ8912-320', 'U2000420'
    ]

    published_draft_count = 0
    for sku in draft_skus:
        # Fetch WC product
        clean_sku = sku.replace(' ', '-')
        r = requests.get(f"{WC_URL}/products?sku={sku}&status=any", auth=AUTH, verify=False, timeout=20)
        prods = r.json() if r.ok else []
        if not prods:
            r = requests.get(f"{WC_URL}/products?sku={clean_sku}&status=any", auth=AUTH, verify=False, timeout=20)
            prods = r.json() if r.ok else []
        if not prods:
            r = requests.get(f"{WC_URL}/products?search={sku.split()[0]}&status=any", auth=AUTH, verify=False, timeout=20)
            prods = [p for p in r.json() if norm_sku(sku) in norm_sku(p.get('sku',''))] if r.ok else []

        if not prods:
            print(f"  ⚠️ Non trouvé sur WC: {sku}")
            continue

        p = prods[0]
        pid = p["id"]

        # Get sizes from stock_json
        st_entry = stock_json.get(sku) or stock_json.get(norm_sku(sku)) or stock_json.get(clean_sku)
        sizes_dict = st_entry["sizes"] if st_entry else {}
        in_stock_sizes = [sz for sz, q in sizes_dict.items() if q >= 1.0 and sz != "Unique"]
        sorted_sizes = sorted(in_stock_sizes, key=sort_size)

        payload = {"status": "publish"}
        if sorted_sizes:
            payload["attributes"] = [{"name": "Taille", "visible": True, "options": sorted_sizes}]

        up_r = requests.put(f"{WC_URL}/products/{pid}", auth=AUTH, json=payload, verify=False, timeout=20)
        if up_r.ok:
            published_draft_count += 1
            print(f"  ✅ [PUBLIÉ] ID #{pid} | {sku} -> {p.get('name')[:40]} (Tailles: {sorted_sizes})")
            new_arrivals[str(pid)] = {
                "id": pid,
                "sku": sku,
                "name": p.get("name"),
                "date_published": time.strftime("%Y-%m-%d %H:%M")
            }
            new_arrivals[norm_sku(sku)] = True
            new_arrivals[sku] = True
        else:
            print(f"  ❌ Erreur publication ID #{pid} ({sku}): {up_r.text[:80]}")

    print(f"\n  🎉 {published_draft_count}/{len(draft_skus)} modèles DRAFT passés en PUBLISH !")

    # 4. Step B: Scrape and Deploy the 12 NON PUBLIE models
    print("\n" + "=" * 50)
    print("  🔍 [ÉTAPE 2/2] SCRAPING & CRÉATION DES 12 MODÈLES NON PUBLIÉS")
    print("=" * 50)

    local_catalog = get_local_catalog()

    non_pub_specs = [
        {"sku": "6005280-001", "q": "Under Armour 6005280-001 Apparition Tech", "brand": "Under Armour", "cat_id": 19, "def_price": "1000"},
        {"sku": "60052280-014", "q": "Under Armour 6005280-014 Apparition Tech", "brand": "Under Armour", "cat_id": 19, "def_price": "1000"},
        {"sku": "60071983-008", "q": "Under Armour 60071983-008 Phantom X", "brand": "Under Armour", "cat_id": 19, "def_price": "1200"},
        {"sku": "FB2207-403", "q": "Nike FB2207-403 Revolution 7 Game Royal", "brand": "Nike", "cat_id": 19, "def_price": "450"},
        {"sku": "Fb2207-011", "q": "Nike FB2207-011 Revolution 7 Light Bone", "brand": "Nike", "cat_id": 19, "def_price": "450"},
        {"sku": "IH4289-010", "q": "Adidas IH4289-010 Sportswear Tracksuit", "brand": "Adidas", "cat_id": 35, "def_price": "1200"},
        {"sku": "TT120C6B00596", "q": "Tommy Hilfiger Kids Bold Tommy Sneaker", "brand": "Tommy Hilfiger", "cat_id": 19, "def_price": "800"},
        {"sku": "TT1901CB03301", "q": "Tommy Hilfiger Bobber Sneaker Dark Brown", "brand": "Tommy Hilfiger", "cat_id": 19, "def_price": "800"},
        {"sku": "TTBQJD3B07039", "q": "Tommy Hilfiger Badria Sneaker Black", "brand": "Tommy Hilfiger", "cat_id": 19, "def_price": "900"},
        {"sku": "TTK050B00395", "q": "Tommy Hilfiger Men Sneaker White", "brand": "Tommy Hilfiger", "cat_id": 19, "def_price": "1000"},
        {"sku": "TTK30T0B00218", "q": "Tommy Hilfiger Mixed Texture Basketball Trainers", "brand": "Tommy Hilfiger", "cat_id": 19, "def_price": "1100"},
        {"sku": "TTK50V0B00112", "q": "Tommy Hilfiger Knit Running Sneakers", "brand": "Tommy Hilfiger", "cat_id": 19, "def_price": "900"}
    ]

    deployed_new_count = 0
    for idx, spec in enumerate(non_pub_specs, 1):
        sku = spec["sku"]
        q = spec["q"]
        brand = spec["brand"]
        cat_id = spec["cat_id"]
        def_price = spec["def_price"]

        # Find items in local catalog to extract real sizes, barcode, price
        arts = [a for a in local_catalog if norm_sku(sku) in norm_sku(a.get("parent_sku", "")) or norm_sku(sku) in norm_sku(a.get("reference", ""))]
        sizes = sorted(list(set(str(a["size"]) for a in arts if a["size"] and str(a["size"]).strip() not in ["", "Unique"] and a["stock_qty"] >= 1)), key=sort_size)
        if not sizes:
            sizes = sorted(list(set(str(a["size"]) for a in arts if a["size"] and str(a["size"]).strip() not in ["", "Unique"])), key=sort_size)
        barcode = arts[0]["barcode"] if arts else ""
        price = str(int(arts[0]["price"])) if (arts and arts[0]["price"] > 0) else def_price

        print(f"\n[{idx}/{len(non_pub_specs)}] 🔍 SerpApi Scraping: {q}...")
        img_url, img_title = search_serpapi_shoe(q)
        if not img_url:
            print(f"  ⚠️ Pas d'image trouvée pour {sku}")
            continue

        clean_title = re.sub(r'\s+', ' ', img_title).strip()
        clean_title = re.sub(r'(?i)(free shipping|official store|in stock: size|ebay|amazon|best price).*$', '', clean_title).strip()
        if len(clean_title) < 5 or not any(c.isalpha() for c in clean_title):
            clean_title = f"{brand} {sku}"
        if sku not in clean_title:
            clean_title = f"{clean_title} | {sku}"

        print(f"  📷 Image: {img_url[:65]}...")
        print(f"  🏷️  Titre: {clean_title}")

        img_bytes = download_clean_image(img_url)
        if not img_bytes:
            print(f"  ⚠️ Erreur nettoyage image pour {sku}")
            continue

        fname = f"{sku.replace(' ', '_').replace('/', '_')}_{int(time.time())}.jpg"
        mid, murl = upload_image_to_wp(img_bytes, fname, clean_title)
        if not mid:
            print(f"  ⚠️ Échec upload image WordPress pour {sku}")
            continue

        prod_payload = {
            "name": clean_title,
            "type": "simple",
            "status": "publish",
            "regular_price": price,
            "sku": sku,
            "categories": [{"id": cat_id}],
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
                {"key": "_is_new_arrival", "value": "yes"}
            ]
        }

        cr_r = requests.post(f"{WC_URL}/products", auth=AUTH, json=prod_payload, verify=False, timeout=30)
        if cr_r.status_code in [200, 201]:
            created = cr_r.json()
            pid = created["id"]
            deployed_new_count += 1
            print(f"  ✅ [PUBLIÉ EN LIGNE] WC ID #{pid} : {clean_title}")
            new_arrivals[str(pid)] = {
                "id": pid,
                "sku": sku,
                "name": clean_title,
                "date_published": time.strftime("%Y-%m-%d %H:%M")
            }
            new_arrivals[norm_sku(sku)] = True
            new_arrivals[sku] = True
        else:
            print(f"  ❌ Erreur création WooCommerce {sku}: HTTP {cr_r.status_code} {cr_r.text[:80]}")

    # 5. Save new_arrivals.json
    with open(new_arrivals_file, "w", encoding="utf-8") as f:
        json.dump(new_arrivals, f, indent=2, ensure_ascii=False)
    print(f"\n[+] {len(new_arrivals)} clés enregistrées dans {new_arrivals_file}")

    # 6. Regenerate caisse stock & baseline excel
    from tools.sync_smartbase_engine import run_smartbase_sync
    run_smartbase_sync(export_excel=True, update_caisse_json=True)

    print("\n" + "=" * 75)
    print(f"  🎉 FIN DE L'OPÉRATION : {published_draft_count} DRAFT RÉACTIVÉS + {deployed_new_count} NOUVEAUX SCRAPÉS & PUBLIÉS !")
    print("=" * 75)

if __name__ == "__main__":
    run()

