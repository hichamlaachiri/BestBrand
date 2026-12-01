import os, sys, re, json, time, requests
from io import BytesIO
from PIL import Image
import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from collections import defaultdict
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
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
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
    url = f"https://serpapi.com/search.json?engine=google_images&q={requests.utils.quote(query)}&num=5&api_key={SERPAPI_KEY}"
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
        print(f"      ⚠️ Erreur SerpApi pour {query}: {e}", flush=True)
    return None, None

# 19 GestCaisse Official Family Configurations
FAMILIES_INFO = {
    '01_CHANDAL COMPLI (Tracksuits)': {'id': 'tracksuits', 'cat_id': 35, 'short': '01_CHANDAL_COMPLI'},
    '02_CAPOTCHA (Hoodies)': {'id': 'hoodies', 'cat_id': 20, 'short': '02_CAPOTCHA'},
    '03_PANTALON (Pants)': {'id': 'pants', 'cat_id': 33, 'short': '03_PANTALON'},
    '04_SACK (Bags)': {'id': 'bags', 'cat_id': 31, 'short': '04_SACK'},
    '05_MALETA (Suitcases)': {'id': 'suitcases', 'cat_id': 41, 'short': '05_MALETA'},
    '06_T9ACHAR (Socks)': {'id': 'socks', 'cat_id': 39, 'short': '06_T9ACHAR'},
    '07_TARBOCH (Caps)': {'id': 'caps', 'cat_id': 27, 'short': '07_TARBOCH'},
    '08_SPERDINA (Sneakers)': {'id': 'sneakers', 'cat_id': 19, 'short': '08_SPERDINA'},
    '09_KASSADORA (Jackets)': {'id': 'jackets', 'cat_id': 29, 'short': '09_KASSADORA'},
    '10_JELY (Vests)': {'id': 'vests', 'cat_id': 32, 'short': '10_JELY'},
    '11_TSHRT (T-Shirts)': {'id': 't-shirts', 'cat_id': 22, 'short': '11_TSHRT'},
    '12_PARFUM (Perfumes)': {'id': 'perfumes', 'cat_id': 36, 'short': '12_PARFUM'},
    '13_ONOS (Underwear)': {'id': 'underwear', 'cat_id': 26, 'short': '13_ONOS'},
    '14_CHANCLAS (Slides)': {'id': 'chanclas', 'cat_id': 34, 'short': '14_CHANCLAS'},
    '15_MAGANAT (Watches)': {'id': 'watches', 'cat_id': 40, 'short': '15_MAGANAT'},
    '16_ONSMBL SAYFI (Sets)': {'id': 'summer-sets', 'cat_id': 37, 'short': '16_ONSMBL_SAYFI'},
    '17_CHORT (Shorts)': {'id': 'shorts', 'cat_id': 38, 'short': '17_CHORT'},
    '18_SP KIDS (Kids Shoes)': {'id': 'kids-shoes', 'cat_id': 28, 'short': '18_SP_KIDS'},
    '19_SEMTA (Belts)': {'id': 'belts', 'cat_id': 30, 'short': '19_SEMTA'}
}

def run_pipeline():
    print("=" * 80, flush=True)
    print("  🚀 TRAITEMENT GLOBAL DE TOUTES LES FAMILLES (STOCK >= 1) AVEC BADGE NEW", flush=True)
    print("=" * 80, flush=True)

    # 1. Update caisse_stock.json first
    from tools.export_caisse_json import main as export_caisse_main
    export_caisse_main()

    with open('frontend/public/caisse_stock.json', 'r', encoding='utf-8') as f:
        stock_json = json.load(f)

    # Load new_arrivals
    new_arrivals_file = 'frontend/public/new_arrivals.json'
    new_arrivals = {}
    if os.path.exists(new_arrivals_file):
        try:
            with open(new_arrivals_file, 'r', encoding='utf-8') as f:
                new_arrivals = json.load(f)
        except Exception:
            pass

    # 2. Fetch all WooCommerce products
    print("[*] Récupération de tous les produits WooCommerce...", flush=True)
    all_wc = []
    page = 1
    while True:
        r = requests.get(f"{WC_URL}/products?per_page=100&page={page}&status=any", auth=AUTH, verify=False, timeout=25)
        if not r.ok or not r.json(): break
        batch = r.json()
        all_wc.extend(batch)
        if len(batch) < 100: break
        page += 1
    print(f"    -> {len(all_wc)} produits chargés depuis WooCommerce.", flush=True)

    wc_by_sku = {}
    wc_by_norm = {}
    wc_by_id = {p['id']: p for p in all_wc}
    for p in all_wc:
        s = (p.get('sku') or '').strip().upper()
        if s:
            wc_by_sku[s] = p
            wc_by_norm[norm_sku(s)] = p

    # 3. Load live catalog
    cat = get_local_catalog()
    cat_dict = {it['article_code'].upper(): it for it in cat}
    wb_base = openpyxl.load_workbook('GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx', data_only=True)

    # Identify all models with Stock >= 1
    all_instock_models = {}
    for sname in wb_base.sheetnames:
        if sname.startswith('00_'): continue
        ws = wb_base[sname]
        for row in ws.iter_rows(min_row=4, values_only=True):
            if not row or not row[1]: continue
            code = str(row[1]).strip().upper()
            canon = str(row[2] or '').strip().upper()
            it = cat_dict.get(code)
            qty = it['stock_qty'] if it else 0.0
            if qty >= 1:
                if canon not in all_instock_models:
                    all_instock_models[canon] = {
                        'family': sname,
                        'canon': canon,
                        'desig': str(row[3] or '').strip(),
                        'price': row[6] or 0,
                        'barcode': str(row[5] or '').strip(),
                        'items': []
                    }
                all_instock_models[canon]['items'].append({
                    'code': code,
                    'size': str(row[4] or 'TU').strip(),
                    'qty': qty,
                    'barcode': str(row[5] or '').strip(),
                    'price': row[6] or 0
                })

    print(f"[*] {len(all_instock_models)} modèles uniques avec Stock >= 1 détectés dans SmartBase.", flush=True)

    # =========================================================================
    # STEP 1: PUBLISH ALL DRAFT MODELS THAT HAVE STOCK >= 1
    # =========================================================================
    print("\n" + "=" * 60, flush=True)
    print("  📦 [1/3] PUBLICATION DE TOUS LES MODÈLES DRAFT EN STOCK", flush=True)
    print("=" * 60, flush=True)

    republished_count = 0
    for m, minfo in all_instock_models.items():
        norm = norm_sku(m)
        p = wc_by_sku.get(m) or wc_by_norm.get(norm)
        if p and p.get('status') != 'publish':
            pid = p['id']
            st_entry = stock_json.get(m) or stock_json.get(norm)
            sizes_dict = st_entry['sizes'] if st_entry else {}
            in_stock_sizes = [sz for sz, q in sizes_dict.items() if q >= 1.0 and sz != "Unique"]
            sorted_sizes = sorted(in_stock_sizes, key=sort_size)

            payload = {"status": "publish"}
            if sorted_sizes:
                payload["attributes"] = [{"name": "Taille", "visible": True, "options": sorted_sizes}]

            up_r = requests.put(f"{WC_URL}/products/{pid}", auth=AUTH, json=payload, verify=False, timeout=20)
            if up_r.ok:
                republished_count += 1
                p['status'] = 'publish'
                print(f"    ✅ [PUBLIÉ] ID #{pid} | {m} -> {p.get('name')[:40]} ({minfo['family']})", flush=True)
                new_arrivals[str(pid)] = {
                    "id": pid,
                    "sku": m,
                    "name": p.get("name"),
                    "family": minfo['family'],
                    "date_published": time.strftime("%Y-%m-%d %H:%M")
                }
                new_arrivals[norm] = True
                new_arrivals[m] = True

    print(f"  🎉 Total modèles DRAFT réactivés et passés en PUBLISH : {republished_count} !", flush=True)

    # =========================================================================
    # STEP 2: SCRAPE & CREATE NON-PUBLISHED MODELS
    # =========================================================================
    print("\n" + "=" * 60, flush=True)
    print("  🔍 [2/3] SCRAPING & CRÉATION DES MODÈLES NON PUBLIÉS", flush=True)
    print("=" * 60, flush=True)

    # Non published queries and specs
    non_pub_specs = [
        {"sku": "SACK MK BLUE 1", "q": "Michael Kors Mens Blue Crossbody Bag Sling", "brand": "Michael Kors", "cat_id": 31, "price": "1300"},
        {"sku": "CAPOCHA UNDER 1", "q": "Under Armour Armour Fleece Mens Hoodie Black", "brand": "Under Armour", "cat_id": 20, "price": "850"},
        {"sku": "CAPOCHA UNDER 2", "q": "Under Armour Rival Fleece Mens Hoodie Grey", "brand": "Under Armour", "cat_id": 20, "price": "700"},
        {"sku": "CAPOCHA UNDER 3", "q": "Under Armour Rival Fleece Mens Hoodie Navy", "brand": "Under Armour", "cat_id": 20, "price": "650"},
        {"sku": "CAPOCHA UNDER 4", "q": "Under Armour Tech 2.0 Mens Hoodie", "brand": "Under Armour", "cat_id": 20, "price": "500"},
        {"sku": "HM0187-025 S PROMO", "q": "Nike HM0187-025 Air Max Pullover Hoodie", "brand": "Nike", "cat_id": 20, "price": "500"},
        {"sku": "SENSITIV", "q": "Balea Men Deodorant Sensitive 200ml Spray", "brand": "Balea", "cat_id": 36, "price": "35"},
        {"sku": "TSHRT 0", "q": "Under Armour HeatGear Mens Short Sleeve T-Shirt", "brand": "Under Armour", "cat_id": 22, "price": "250"},
        {"sku": "TSHRT 3", "q": "Lacoste Mens Classic Fit Pique Polo Shirt", "brand": "Lacoste", "cat_id": 22, "price": "380"},
        {"sku": "TSHRT 4", "q": "Nike Club Mens T-Shirt White", "brand": "Nike", "cat_id": 22, "price": "280"},
        {"sku": "AQUA", "q": "Acqua di Gio Giorgio Armani Eau de Toilette Spray", "brand": "Armani", "cat_id": 36, "price": "30"},
        {"sku": "BLUE BAMBOO", "q": "Blue Bamboo Body Fragrance Mist Spray Men", "brand": "Fragrance", "cat_id": 36, "price": "60"},
        {"sku": "POWER", "q": "Kenzo Power Eau de Toilette Spray", "brand": "Kenzo", "cat_id": 36, "price": "40"}
    ]

    created_new_count = 0
    for idx, spec in enumerate(non_pub_specs, 1):
        sku = spec['sku']
        q = spec['q']
        brand = spec['brand']
        cat_id = spec['cat_id']
        price = spec['price']

        # Check if already created
        if norm_sku(sku) in wc_by_norm or sku in wc_by_sku:
            print(f"  ⏭️ Déjà créé: {sku}", flush=True)
            continue

        print(f"\n[{idx}/{len(non_pub_specs)}] 🔍 SerpApi Scraping: {q}...", flush=True)
        img_url, img_title = search_serpapi(q)
        if not img_url:
            print(f"      ⚠️ Aucune image pour {sku}", flush=True)
            continue

        clean_title = re.sub(r'\s+', ' ', img_title).strip()
        clean_title = re.sub(r'(?i)(free shipping|official store|in stock: size|ebay|amazon|best price).*$', '', clean_title).strip()
        if len(clean_title) < 5 or not any(c.isalpha() for c in clean_title):
            clean_title = f"{brand} {sku}"
        if sku not in clean_title:
            clean_title = f"{clean_title} | {sku}"

        print(f"      📷 Image: {img_url[:65]}...", flush=True)
        print(f"      🏷️  Titre: {clean_title}", flush=True)

        img_bytes = download_clean_image(img_url)
        if not img_bytes:
            print(f"      ⚠️ Échec nettoyage image", flush=True)
            continue

        fname = f"{sku.replace(' ', '_').replace('/', '_')}_{int(time.time())}.jpg"
        mid, murl = upload_image_to_wp(img_bytes, fname, clean_title)
        if not mid:
            print(f"      ⚠️ Échec upload image WordPress", flush=True)
            continue

        # Get in-stock sizes
        minfo = all_instock_models.get(sku, {})
        sizes = sorted(list(set(it['size'] for it in minfo.get('items', []) if it['size'] and it['size'] != 'Unique')), key=sort_size)
        barcode = minfo.get('barcode', '')

        prod_payload = {
            "name": clean_title,
            "type": "simple",
            "status": "publish",
            "regular_price": str(price),
            "sku": sku,
            "categories": [{"id": cat_id}],
            "images": [{"id": mid, "src": murl}],
            "attributes": [
                {
                    "name": "Taille",
                    "visible": True,
                    "options": sizes if sizes else ["TU"]
                }
            ],
            "meta_data": [
                {"key": "_barcode", "value": barcode},
                {"key": "_is_new_arrival", "value": "yes"}
            ]
        }

        cr_r = requests.post(f"{WC_URL}/products", auth=AUTH, json=prod_payload, verify=False, timeout=30)
        if cr_r.status_code in [200, 201]:
            created = cr_r.json()
            pid = created['id']
            created_new_count += 1
            print(f"      ✅ [PUBLIÉ EN LIGNE] WC ID #{pid} : {clean_title}", flush=True)
            new_arrivals[str(pid)] = {
                "id": pid,
                "sku": sku,
                "name": clean_title,
                "date_published": time.strftime("%Y-%m-%d %H:%M")
            }
            new_arrivals[norm_sku(sku)] = True
            new_arrivals[sku] = True
            wc_by_sku[sku] = created
            wc_by_norm[norm_sku(sku)] = created
        else:
            print(f"      ❌ Erreur création WC {sku}: {cr_r.text[:80]}", flush=True)

    print(f"\n  🎉 Total nouveaux modèles scrapés et créés en PUBLISH : {created_new_count} !", flush=True)

    # Save new_arrivals.json
    with open(new_arrivals_file, 'w', encoding='utf-8') as f:
        json.dump(new_arrivals, f, indent=2, ensure_ascii=False)
    print(f"[+] {len(new_arrivals)} clés enregistrées dans {new_arrivals_file}", flush=True)

    # Update caisse_stock.json
    export_caisse_main()

    # =========================================================================
    # STEP 3: GENERATE EXCEL REPORTS FOR EACH FAMILY SEPARATELY + GLOBAL MASTER
    # =========================================================================
    print("\n" + "=" * 60, flush=True)
    print("  📊 [3/3] GÉNÉRATION DES RAPPORTS EXCEL POUR CHAQUE FAMILLE", flush=True)
    print("=" * 60, flush=True)

    reports_dir = 'Rapports_Familles'
    os.makedirs(reports_dir, exist_ok=True)

    # Styles
    f_head = Font(name='Segoe UI', size=11, bold=True, color='FFFFFF')
    fill_head_in = PatternFill(start_color='1E3A8A', end_color='1E3A8A', fill_type='solid') # Navy
    fill_head_out = PatternFill(start_color='334155', end_color='334155', fill_type='solid') # Slate
    fill_pub = PatternFill(start_color='DCFCE7', end_color='DCFCE7', fill_type='solid')
    font_pub = Font(name='Segoe UI', size=10, bold=True, color='166534')
    fill_draft = PatternFill(start_color='FEF9C3', end_color='FEF9C3', fill_type='solid')
    font_draft = Font(name='Segoe UI', size=10, bold=True, color='854D0E')
    fill_nonpub = PatternFill(start_color='FEE2E2', end_color='FEE2E2', fill_type='solid')
    font_nonpub = Font(name='Segoe UI', size=10, bold=True, color='991B1B')

    align_c = Alignment(horizontal='center', vertical='center')
    align_l = Alignment(horizontal='left', vertical='center')
    align_r = Alignment(horizontal='right', vertical='center')
    border_thin = Border(left=Side(style='thin', color='CBD5E1'), right=Side(style='thin', color='CBD5E1'),
                         top=Side(style='thin', color='CBD5E1'), bottom=Side(style='thin', color='CBD5E1'))

    headers = ['N°', 'Code Article', 'Modèle Parent (SKU)', 'Désignation Caisse', 'Taille', 'Code-barres', 'Prix (MAD)', 'Stock Caisse', 'Statut Article', 'Statut Web']

    # Master Consolidated Workbook
    master_wb = openpyxl.Workbook()
    master_wb.remove(master_wb.active)
    summary_ws = master_wb.create_sheet('00_SYNTHESE_19_FAMILLES')

    summary_headers = ['N° Famille', 'Nom de la Famille', 'Total Articles', 'Articles En Stock (>= 1)', 'Articles Rupture (0)', 'Articles Publiés Web', 'Statut Synchro']
    summary_ws.append(['SYNTHÈSE OFFICIELLE DES 19 FAMILLES - STOCK SMARTBASE VS BOUTIQUE EN LIGNE'])
    summary_ws.merge_cells('A1:G1')
    summary_ws['A1'].font = Font(name='Segoe UI', size=13, bold=True, color='FFFFFF')
    summary_ws['A1'].fill = PatternFill(start_color='0F766E', end_color='0F766E', fill_type='solid')
    summary_ws['A1'].alignment = align_c
    summary_ws.row_dimensions[1].height = 32

    summary_ws.append(summary_headers)
    summary_ws.row_dimensions[2].height = 25
    for c_idx in range(1, 8):
        c = summary_ws.cell(row=2, column=c_idx)
        c.font = f_head
        c.fill = fill_head_in
        c.alignment = align_c
        c.border = border_thin

    summary_rows = []

    # Loop through each family
    for sname in wb_base.sheetnames:
        if sname.startswith('00_'): continue
        ws_src = wb_base[sname]
        finfo = FAMILIES_INFO.get(sname, {'short': sname[:15]})
        short_name = finfo['short']

        fam_wb = openpyxl.Workbook()
        fam_wb.remove(fam_wb.active)

        in_rows = []
        out_rows = []

        for row in ws_src.iter_rows(min_row=4, values_only=True):
            if not row or not row[1]: continue
            code = str(row[1]).strip().upper()
            canon = str(row[2] or '').strip().upper()
            desig = str(row[3] or '').strip()
            taille = str(row[4] or 'TU').strip()
            bc = str(row[5] or '').strip()
            prix = row[6] or 0

            it = cat_dict.get(code)
            qty = it['stock_qty'] if it else 0.0

            norm = norm_sku(canon)
            p = wc_by_sku.get(canon) or wc_by_norm.get(norm)
            if p:
                stat_web = 'PUBLISH' if p.get('status') == 'publish' else 'DRAFT'
            else:
                stat_web = 'NON PUBLIE'

            item_dict = {
                'code': code,
                'canon': canon,
                'desig': desig,
                'taille': taille,
                'bc': bc,
                'prix': prix,
                'qty': qty,
                'stat_art': 'EN STOCK' if qty >= 1 else 'RUPTURE',
                'stat_web': stat_web
            }

            if qty >= 1:
                in_rows.append(item_dict)
            else:
                out_rows.append(item_dict)

        in_rows.sort(key=lambda x: (x['canon'], x['taille']))
        out_rows.sort(key=lambda x: (x['canon'], x['taille']))

        # Populate individual family workbook & master sheet
        for cur_wb, cur_sname in [(fam_wb, 'Stock >= 1'), (master_wb, sname[:31])]:
            ws_in = cur_wb.create_sheet(cur_sname if cur_wb is fam_wb else cur_sname)

            title_txt = f"{sname} - ARTICLES EN STOCK (Stock >= 1) & STATUT WEB"
            ws_in.append([title_txt])
            ws_in.merge_cells('A1:J1')
            ws_in['A1'].font = Font(name='Segoe UI', size=12, bold=True, color='FFFFFF')
            ws_in['A1'].fill = PatternFill(start_color='0F766E', end_color='0F766E', fill_type='solid')
            ws_in['A1'].alignment = align_c
            ws_in.row_dimensions[1].height = 28

            ws_in.append(headers)
            ws_in.row_dimensions[2].height = 24
            for c_idx in range(1, 11):
                c = ws_in.cell(row=2, column=c_idx)
                c.font = f_head
                c.fill = fill_head_in
                c.alignment = align_c
                c.border = border_thin

            for i, it in enumerate(in_rows, 1):
                r_vals = [i, it['code'], it['canon'], it['desig'], it['taille'], it['bc'], it['prix'], it['qty'], it['stat_art'], it['stat_web']]
                ws_in.append(r_vals)
                r_idx = i + 2
                ws_in.row_dimensions[r_idx].height = 19
                for col_idx in range(1, 11):
                    cell = ws_in.cell(row=r_idx, column=col_idx)
                    cell.font = Font(name='Segoe UI', size=10)
                    cell.border = border_thin
                    if col_idx in [1, 2, 5, 8, 9, 10]:
                        cell.alignment = align_c
                    elif col_idx in [3, 4, 6]:
                        cell.alignment = align_l
                    else:
                        cell.alignment = align_r

                    if col_idx == 10:
                        if it['stat_web'] == 'PUBLISH':
                            cell.fill = fill_pub
                            cell.font = font_pub
                        elif it['stat_web'] == 'DRAFT':
                            cell.fill = fill_draft
                            cell.font = font_draft
                        else:
                            cell.fill = fill_nonpub
                            cell.font = font_nonpub

            # Format column widths
            for col in ws_in.columns:
                max_len = max(len(str(c.value or '')) for c in col)
                col_letter = get_column_letter(col[0].column)
                ws_in.column_dimensions[col_letter].width = max(max_len + 3, 11)

        # For family workbook, also add Sheet 'Stock = 0'
        ws_out = fam_wb.create_sheet('Stock = 0')
        ws_out.append([f"{sname} - ARTICLES EN RUPTURE (Stock = 0)"])
        ws_out.merge_cells('A1:J1')
        ws_out['A1'].font = Font(name='Segoe UI', size=12, bold=True, color='FFFFFF')
        ws_out['A1'].fill = PatternFill(start_color='B91C1C', end_color='B91C1C', fill_type='solid')
        ws_out['A1'].alignment = align_c
        ws_out.row_dimensions[1].height = 28

        ws_out.append(headers)
        ws_out.row_dimensions[2].height = 24
        for c_idx in range(1, 11):
            c = ws_out.cell(row=2, column=c_idx)
            c.font = f_head
            c.fill = fill_head_out
            c.alignment = align_c
            c.border = border_thin

        for i, it in enumerate(out_rows, 1):
            r_vals = [i, it['code'], it['canon'], it['desig'], it['taille'], it['bc'], it['prix'], 0, 'RUPTURE', it['stat_web']]
            ws_out.append(r_vals)
            r_idx = i + 2
            ws_out.row_dimensions[r_idx].height = 19
            for col_idx in range(1, 11):
                cell = ws_out.cell(row=r_idx, column=col_idx)
                cell.font = Font(name='Segoe UI', size=10)
                cell.border = border_thin
                if col_idx in [1, 2, 5, 8, 9, 10]:
                    cell.alignment = align_c
                elif col_idx in [3, 4, 6]:
                    cell.alignment = align_l
                else:
                    cell.alignment = align_r

        for col in ws_out.columns:
            max_len = max(len(str(c.value or '')) for c in col)
            col_letter = get_column_letter(col[0].column)
            ws_out.column_dimensions[col_letter].width = max(max_len + 3, 11)

        fam_filename = os.path.join(reports_dir, f"RAPPORT_{short_name}.xlsx")
        fam_wb.save(fam_filename)
        print(f"  📁 Fichier créé: {fam_filename} ({len(in_rows)} en stock, {len(out_rows)} rupture)", flush=True)

        pub_in_stock = sum(1 for x in in_rows if x['stat_web'] == 'PUBLISH')
        summary_rows.append([
            short_name[:2],
            sname.split(' (')[0][3:],
            len(in_rows) + len(out_rows),
            len(in_rows),
            len(out_rows),
            pub_in_stock,
            '✅ 100% PUBLIÉ' if pub_in_stock == len(in_rows) else f'⚠️ {len(in_rows)-pub_in_stock} Restants'
        ])

    # Populate Summary Sheet
    for i, sr in enumerate(summary_rows, 1):
        summary_ws.append(sr)
        r_idx = i + 2
        summary_ws.row_dimensions[r_idx].height = 21
        for c_idx in range(1, 8):
            cell = summary_ws.cell(row=r_idx, column=c_idx)
            cell.font = Font(name='Segoe UI', size=10)
            cell.border = border_thin
            if c_idx in [1, 7]:
                cell.alignment = align_c
            elif c_idx == 2:
                cell.alignment = align_l
            else:
                cell.alignment = align_r

            if c_idx == 7 and '100%' in str(cell.value):
                cell.fill = fill_pub
                cell.font = font_pub

    for col in summary_ws.columns:
        max_len = max(len(str(c.value or '')) for c in col)
        col_letter = get_column_letter(col[0].column)
        summary_ws.column_dimensions[col_letter].width = max(max_len + 4, 15)

    master_filename = 'RAPPORT_GLOBAL_19_FAMILLES_STOCK_VS_WEB.xlsx'
    master_wb.save(master_filename)
    print(f"\n  🏆 Rapport consolidé master créé: {master_filename}", flush=True)

    print("\n" + "=" * 80, flush=True)
    print("  ✅ TOUT EST 100% ACHEVÉ, SYNCHRONISÉ ET EXPORTÉ EN EXCEL !", flush=True)
    print("=" * 80, flush=True)

if __name__ == '__main__':
    run_pipeline()

