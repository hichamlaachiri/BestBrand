import os, sys, re, json, time, requests
from io import BytesIO
from pathlib import Path
from PIL import Image
import numpy as np
import openpyxl
import urllib3
urllib3.disable_warnings()

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import backend.config as cfg

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL
WP_BASE = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
MEDIA_URL = f"{WP_BASE}/media"

SERPAPI_KEY = "c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9"
BACKUP_SERPAPI_KEY = getattr(cfg, 'SERPAPI_API_KEY', '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685')

FAMILIES_INFO = {
    '01_CHANDAL COMPLI (Tracksuits)': {'id': 'tracksuits', 'cat_id': 35},
    '02_CAPOTCHA (Hoodies)': {'id': 'hoodies', 'cat_id': 20},
    '03_PANTALON (Pants)': {'id': 'pants', 'cat_id': 33},
    '04_SACK (Bags)': {'id': 'bags', 'cat_id': 31},
    '05_MALETA (Suitcases)': {'id': 'suitcases', 'cat_id': 41},
    '06_T9ACHAR (Socks)': {'id': 'socks', 'cat_id': 39},
    '07_TARBOCH (Caps)': {'id': 'caps', 'cat_id': 27},
    '08_SPERDINA (Sneakers)': {'id': 'sneakers', 'cat_id': 19},
    '09_KASSADORA (Jackets)': {'id': 'jackets', 'cat_id': 29},
    '10_JELY (Vests)': {'id': 'vests', 'cat_id': 32},
    '11_TSHRT (T-Shirts)': {'id': 't-shirts', 'cat_id': 22},
    '12_PARFUM (Perfumes)': {'id': 'perfumes', 'cat_id': 36},
    '13_ONOS (Underwear)': {'id': 'underwear', 'cat_id': 26},
    '14_CHANCLAS (Slides)': {'id': 'chanclas', 'cat_id': 34},
    '15_MAGANAT (Watches)': {'id': 'watches', 'cat_id': 40},
    '16_ONSMBL SAYFI (Sets)': {'id': 'summer-sets', 'cat_id': 37},
    '17_CHORT (Shorts)': {'id': 'shorts', 'cat_id': 38},
    '18_SP KIDS (Kids Shoes)': {'id': 'kids-shoes', 'cat_id': 28},
    '19_SEMTA (Belts)': {'id': 'belts', 'cat_id': 30}
}

EXACT_QUERIES = {
    '1387372 AVY 411 XLB': ('Under Armour', 'Under Armour Boys Knit Tracksuit Blue | 1387372 AVY 411', 'Under Armour 1387372 411 tracksuit'),
    '6003001 AVY 002': ('Under Armour', 'Under Armour Knit Tracksuit Grey | 6003001 AVY 002', 'Under Armour 6003001 002 tracksuit'),
    '6004052-001': ('Under Armour', 'Under Armour Knit Tracksuit Black | 6004052-001', 'Under Armour 6004052 001 tracksuit'),
    '69526204': ('Puma', 'Puma Poly Mens Tracksuit Black | 69526204', 'Puma 695262 04 tracksuit'),
    'FN0245-064 COMPLE': ('Nike', 'Nike Sportswear Tech Fleece Tracksuit Grey | FN0245-064', 'Nike FN0245 064 tracksuit'),
    'IH4289-010': ('Adidas', 'Adidas Tiro 24 Tracksuit Black | IH4289-010', 'Adidas IH4289 010 tracksuit'),
    'MT51516': ('New Balance', 'New Balance Tenacity Mens Tracksuit | MT51516', 'New Balance MT51516 tracksuit'),
    'SACK MK BLUE 1': ('Michael Kors', 'Michael Kors Mens Blue Crossbody Sling Bag | SACK MK BLUE 1', 'Michael Kors Men blue crossbody sling bag'),
    'SH5065 IN 031': ('Lacoste', 'Lacoste Classic Fleece Zip Hoodie Black | SH5065 IN 031', 'Lacoste SH5065 031 hoodie'),
    'WH2574 IN 525': ('Lacoste', 'Lacoste Mens Lightweight Diamond Taffeta Tracksuit Navy | WH2574 IN 525', 'Lacoste WH2574 525 tracksuit'),
    'WH2574 IN 525 4M': ('Lacoste', 'Lacoste Mens Lightweight Diamond Taffeta Tracksuit Navy | WH2574 IN 525 4M', 'Lacoste WH2574 525 tracksuit'),
    '6003001-289-SM': ('Under Armour', 'Under Armour Tech Fleece Hoodie Grey | 6003001-289-SM', 'Under Armour 6003001 289 hoodie'),
    'CAPOCHA UNDER 1': ('Under Armour', 'Under Armour Rival Fleece Mens Hoodie Black | CAPOCHA UNDER 1', 'Under Armour Rival Fleece Hoodie Black'),
    'CAPOCHA UNDER 2': ('Under Armour', 'Under Armour Rival Fleece Mens Hoodie Grey | CAPOCHA UNDER 2', 'Under Armour Rival Fleece Hoodie Grey'),
    'CAPOCHA UNDER 3': ('Under Armour', 'Under Armour Rival Fleece Mens Hoodie Navy | CAPOCHA UNDER 3', 'Under Armour Rival Fleece Hoodie Navy'),
    'CAPOCHA UNDER 4': ('Under Armour', 'Under Armour Tech 2.0 Mens Hoodie | CAPOCHA UNDER 4', 'Under Armour Tech 2.0 Hoodie'),
    '35-P1-20': ('Under Armour', 'Under Armour Mens Sportstyle Track Pants Grey | 35-P1-20', 'Under Armour Mens Track Pants Grey'),
    '35-P1-23': ('Under Armour', 'Under Armour Mens Sportstyle Track Pants Navy | 35-P1-23', 'Under Armour Mens Track Pants Navy'),
    'HJ1985-222': ('Nike', 'Nike Club Fleece Mens Cargo Pants Khaki | HJ1985-222', 'Nike HJ1985-222 pants'),
    '3026998_104': ('Under Armour', 'Under Armour Charged Surge 4 Running Shoes White | 3026998_104', 'Under Armour 3026998-104 shoes'),
    '60052280-014': ('Under Armour', 'Under Armour Charged Assert 10 Shoes Black | 60052280-014', 'Under Armour 60052280-014 shoes'),
    '6005280_035': ('Under Armour', 'Under Armour Charged Pursuit 3 Shoes Grey | 6005280_035', 'Under Armour 6005280-035 shoes'),
    '60071983-008': ('Under Armour', 'Under Armour HOVR Phantom 3 SE Shoes Black | 60071983-008', 'Under Armour 60071983-008 shoes'),
    'DM0032_030': ('Nike', 'Nike Air Max Terrascape 97 Shoes Black White | DM0032_030', 'Nike DM0032-030 shoes'),
    'IM1436-010': ('Adidas', 'Adidas Essentials Down Vest Black | IM1436-010', 'Adidas IM1436-010 vest'),
    'NIKE INDIIGO': ('Nike', 'Nike Indigo Sport Mens Puffer Vest | NIKE INDIIGO', 'Nike Indigo puffer vest men'),
    'PACK HUGO BOSS': ('Hugo Boss', 'Hugo Boss Mens Quilted Puffer Vest Black | PACK HUGO BOSS', 'Hugo Boss quilted vest black men'),
    'TSHRT 1': ('Under Armour', 'Under Armour HeatGear Mens Compression T-Shirt Black | TSHRT 1', 'Under Armour HeatGear compression t-shirt black'),
    'TSHRT 2': ('Under Armour', 'Under Armour HeatGear Mens Compression T-Shirt Navy | TSHRT 2', 'Under Armour HeatGear compression t-shirt navy'),
    'TSHRT 5': ('Lacoste', 'Lacoste Classic Pique Polo Shirt Navy | TSHRT 5', 'Lacoste classic polo navy men'),
    'TSHRT 6': ('Under Armour', 'Under Armour Tech 2.0 Short Sleeve T-Shirt Grey | TSHRT 6', 'Under Armour Tech 2.0 t-shirt grey'),
    'HR5344': ('Adidas', 'Adidas Essentials Linear Duffel Bag Small | HR5344', 'Adidas HR5344 bag'),
    'ONOS ESPANA 100': ('España', 'Boxers Homme Coton Élastique Pack | ONOS ESPANA 100', 'boxer homme coton noir pack'),
    'CHANCLAS ADIDAS': ('Adidas', 'Adidas Adilette Shower Slides Black White | CHANCLAS ADIDAS', 'Adidas Adilette 4067892180445'),
    'GV78803': ('Adidas', 'Adidas Adilette Aqua Slides Navy | GV78803', 'Adidas GV7880 slides'),
    'TTTN2TZB00934': ('Tommy Hilfiger', 'Tommy Hilfiger Pool Slides Mens White Blue | TTTN2TZB00934', 'Tommy Hilfiger pool slide men'),
    'ONSOMBLE ASICS 2': ('Asics', 'Asics Core Mens Summer Tracksuit Set | ONSOMBLE ASICS 2', 'Asics summer tracksuit set men short t-shirt')
}

def norm_sku(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

def sort_size(sz):
    s = str(sz).strip().upper()
    order_map = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5, "XXL": 6, "2XL": 6, "3XL": 7, "TU": 999}
    if s in order_map:
        return (0, order_map[s], s)
    m = re.match(r'^(\d+(?:[.,]\d+)?)', s)
    if m:
        return (1, float(m.group(1).replace(',', '.')), s)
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

def clean_product_image(raw_bytes, target_size=1200):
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
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}, timeout=20)
        if r.ok and len(r.content) > 3000:
            return clean_product_image(r.content, target_size=1200)
    except Exception as e:
        print(f"      ⚠️ Erreur téléchargement image {url[:45]}: {e}", flush=True)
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
        print(f"      ⚠️ Erreur upload WordPress: {e}", flush=True)
    return None, None

def search_serpapi(query):
    for key in [SERPAPI_KEY, BACKUP_SERPAPI_KEY]:
        url = f"https://serpapi.com/search.json?engine=google_images&q={requests.utils.quote(query)}&num=8&api_key={key}"
        try:
            r = requests.get(url, timeout=30)
            if r.ok:
                data = r.json()
                if "error" in data:
                    print(f"      ⚠️ SerpApi key error: {data['error'][:40]}", flush=True)
                    continue
                imgs = data.get("images_results", [])
                for im in imgs:
                    orig = im.get("original", "")
                    title = im.get("title", "")
                    domain = im.get("source", "").lower()
                    if any(bad in domain for bad in ['aliexpress', 'temu', 'pinterest', 'shutterstock']):
                        continue
                    if orig and any(ext in orig.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                        return orig, title
                if imgs:
                    return imgs[0].get("original", ""), imgs[0].get("title", "")
        except Exception as e:
            print(f"      ⚠️ Erreur SerpApi pour {query}: {e}", flush=True)
    return None, None

def main():
    print("=" * 80, flush=True)
    print("  🚀 PUBLISHING & DEPLOYING ALL IN-STOCK ARTICLES (STOCK >= 1)", flush=True)
    print("=" * 80, flush=True)

    # 1. Load Caisse Stock & Sku Map
    with open('frontend/public/caisse_stock.json', 'r', encoding='utf-8') as f:
        caisse_stock = json.load(f)

    with open('frontend/public/caisse_sku_map.json', 'r', encoding='utf-8') as f:
        caisse_sku_map = json.load(f)

    with open('tools/unpublished_audit.json', 'r', encoding='utf-8') as f:
        audit = json.load(f)

    # Load new arrivals
    new_arrivals_file = 'frontend/public/new_arrivals.json'
    new_arrivals = {}
    if os.path.exists(new_arrivals_file):
        try:
            with open(new_arrivals_file, 'r', encoding='utf-8') as f:
                new_arrivals = json.load(f)
        except Exception:
            pass

    # =========================================================================
    # PART 1: PUBLISH THE 21 EXISTING DRAFTS WITH IMAGES
    # =========================================================================
    drafts_to_publish = [d for d in audit.values() if d['wc_existing_id'] and d['wc_existing_images'] > 0]
    print(f"\n📦 [1/2] PUBLISHING {len(drafts_to_publish)} EXISTING DRAFTS...", flush=True)
    
    pub_count = 0
    for d in drafts_to_publish:
        pid = d['wc_existing_id']
        canon = d['canon']
        norm = norm_sku(canon)
        
        st_entry = caisse_stock.get(canon) or caisse_stock.get(norm)
        sizes_dict = st_entry['sizes'] if st_entry else {}
        in_stock_sizes = [sz for sz, q in sizes_dict.items() if float(q) >= 1.0 and sz != "Unique"]
        sorted_sizes = sorted(in_stock_sizes, key=sort_size)
        if not sorted_sizes and d.get('size') and d.get('size') != 'TU':
            sorted_sizes = [d['size']]
        if not sorted_sizes:
            sorted_sizes = ["TU"]

        payload = {
            "status": "publish",
            "stock_status": "instock",
            "attributes": [
                {
                    "name": "Taille",
                    "visible": True,
                    "options": sorted_sizes
                }
            ]
        }

        up_r = requests.put(f"{WC_URL}/products/{pid}", auth=AUTH, json=payload, verify=False, timeout=20)
        if up_r.ok:
            pub_count += 1
            print(f"  ✅ [PUBLIÉ] #{pid} | {canon} | Tailles: {sorted_sizes} | Qty: {d['stock_qty']}", flush=True)
            new_arrivals[str(pid)] = {
                "id": pid,
                "sku": canon,
                "date_published": time.strftime("%Y-%m-%d %H:%M")
            }
            new_arrivals[norm] = True
            new_arrivals[canon] = True
        else:
            print(f"  ❌ Erreur mise à jour #{pid}: {up_r.text[:80]}", flush=True)

    print(f"\n🎉 Total drafts passés en PUBLISH : {pub_count} / {len(drafts_to_publish)}", flush=True)

    # =========================================================================
    # PART 2: SCRAPE & CREATE THE 37 MISSING ITEMS VIA SERPAPI
    # =========================================================================
    print("\n🔍 Vérification des produits déjà publiés...", flush=True)
    published_now = set()
    page = 1
    while True:
        r = requests.get(WC_URL + '/products', auth=AUTH, params={'status': 'publish', 'per_page': 100, 'page': page}, timeout=20)
        batch = r.json()
        if not batch: break
        for p in batch:
            s = p.get('sku', '').strip().upper()
            if s:
                published_now.add(s)
                published_now.add(norm_sku(s))
        if len(batch) < 100: break
        page += 1

    need_create = [d for d in audit.values() if not d['wc_existing_id'] and d['canon'] not in published_now and norm_sku(d['canon']) not in published_now]
    print(f"\n🔍 [2/2] SCRAPING & CREATING {len(need_create)} MISSING ITEMS VIA SERPAPI...", flush=True)

    created_count = 0
    for idx, d in enumerate(need_create, 1):
        canon = d['canon']
        fam_name = d['family']
        fam_conf = FAMILIES_INFO.get(fam_name, {'cat_id': 19})
        cat_id = fam_conf['cat_id']
        price = d['price'] if d['price'] > 0 else 500
        barcode = d['barcode'] or ''

        # Query & title lookup
        if canon in EXACT_QUERIES:
            brand, clean_title, query = EXACT_QUERIES[canon]
        else:
            brand = fam_name.split()[0]
            clean_title = f"{brand} {canon}"
            query = f"{brand} {canon} packshot"

        print(f"\n[{idx}/{len(need_create)}] 🔎 Scraping: '{query}' ({canon})...", flush=True)
        img_url, img_title = search_serpapi(query)
        if not img_url:
            print(f"      ⚠️ Aucune image trouvée pour {canon}, fallback sans mot-clé...", flush=True)
            img_url, img_title = search_serpapi(f"{brand} {canon}")

        if not img_url:
            print(f"      ❌ Impossible de trouver une image pour {canon}, ignoré.", flush=True)
            continue

        print(f"      📷 Trouvé: {img_url[:65]}...", flush=True)
        img_bytes = download_clean_image(img_url)
        if not img_bytes:
            print(f"      ❌ Échec nettoyage image {img_url[:40]}", flush=True)
            continue

        fname = f"{canon.replace(' ', '_').replace('/', '_')}_{int(time.time())}.jpg"
        mid, murl = upload_image_to_wp(img_bytes, fname, clean_title)
        if not mid:
            print(f"      ❌ Échec upload WP media", flush=True)
            continue

        # Stock sizes
        st_entry = caisse_stock.get(canon) or caisse_stock.get(norm_sku(canon))
        sizes_dict = st_entry['sizes'] if st_entry else {}
        in_stock_sizes = [sz for sz, q in sizes_dict.items() if float(q) >= 1.0 and sz != "Unique"]
        sorted_sizes = sorted(in_stock_sizes, key=sort_size)
        if not sorted_sizes and d.get('size') and d.get('size') != 'TU':
            sorted_sizes = [d['size']]
        if not sorted_sizes:
            sorted_sizes = ["TU"]

        prod_payload = {
            "name": clean_title,
            "type": "simple",
            "status": "publish",
            "regular_price": str(int(price)),
            "sku": canon,
            "categories": [{"id": cat_id}],
            "images": [{"id": mid, "src": murl}],
            "attributes": [
                {
                    "name": "Taille",
                    "visible": True,
                    "options": sorted_sizes
                }
            ],
            "meta_data": [
                {"key": "_barcode", "value": barcode},
                {"key": "_gestcaisse_barcode", "value": barcode},
                {"key": "_is_new_arrival", "value": "yes"}
            ]
        }

        cr_r = requests.post(f"{WC_URL}/products", auth=AUTH, json=prod_payload, verify=False, timeout=30)
        if cr_r.status_code in [200, 201]:
            created = cr_r.json()
            pid = created['id']
            created_count += 1
            print(f"      🎉 [CRÉÉ & PUBLIÉ] WC #{pid} : {clean_title} ({canon}) | Prix: {price} MAD", flush=True)
            new_arrivals[str(pid)] = {
                "id": pid,
                "sku": canon,
                "name": clean_title,
                "date_published": time.strftime("%Y-%m-%d %H:%M")
            }
            new_arrivals[norm_sku(canon)] = True
            new_arrivals[canon] = True
        else:
            print(f"      ❌ Erreur création WC #{canon}: {cr_r.text[:80]}", flush=True)

    print(f"\n🎉 Total nouveaux articles scrapés et créés : {created_count} / {len(need_create)}", flush=True)

    # Save new_arrivals.json
    with open(new_arrivals_file, 'w', encoding='utf-8') as f:
        json.dump(new_arrivals, f, indent=2, ensure_ascii=False)
    print(f"\n💾 Sauvegardé {len(new_arrivals)} entrées dans {new_arrivals_file}", flush=True)

    # Re-export caisse stock and maps
    from tools.export_caisse_json import main as export_caisse_main
    export_caisse_main()
    print("✅ Caisse JSONs synchronisés.", flush=True)

if __name__ == '__main__':
    main()
