import sys, os, time, re, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

import requests
from io import BytesIO
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
import backend.config as cfg
from backend.sync.local_reader import get_local_catalog
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

def detect_bag_brand(ref, bc=""):
    s = ref.strip().upper()
    if s.startswith(('136', '1376', '1381')):
        return "Under Armour"
    if s.startswith(('BA', 'DD', 'DB', 'FZ', 'HF')):
        return "Nike"
    if s.startswith(('NH', 'NH4', 'NH2')):
        return "Lacoste"
    if s.startswith('137338'):
        return "Tommy Hilfiger"
    if s.startswith('MMAB'):
        return "Antony Morato"
    if s.startswith('HR'):
        return "Adidas"
    if s.startswith(('37', '33', '36', '3F', 'S1', 'S2', 'S4', 'S5', 'S6')):
        return "Michael Kors"
    return "Sportswear"

def enhance_img_url(u):
    if 'media-amazon.com' in u or 'ssl-images-amazon.com' in u:
        u = re.sub(r'\._[A-Z0-9_\-]+_\.', '.', u)
    elif 'imagena1.lacoste.com' in u:
        u = re.sub(r'imwidth=\d+', 'imwidth=1200', u)
    elif 'underarmour.scene7.com' in u:
        u = re.sub(r'wid=\d+', 'wid=1200', u)
        u = re.sub(r'hei=\d+', 'hei=1500', u)
    elif 'assets.adidas.com' in u:
        u = re.sub(r'w_\d+', 'w_1200', u)
    return u

def upload_local_jpeg(image_bytes, filename):
    try:
        req_headers = {
            'Content-Disposition': f'attachment; filename="{filename}"',
            'Content-Type': 'image/jpeg'
        }
        res = requests.post(media_url, headers=req_headers, data=image_bytes, auth=auth, verify=False, timeout=25)
        if res.ok:
            return res.json().get('id')
    except Exception as e:
        print(f"Error uploading {filename}: {e}", flush=True)
    return None

# Load SACK items from Caisse
import struct
art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    art_data = f.read()

catalog = get_local_catalog()
cat_dict = {it['article_code']: it for it in catalog}

sack_items = []
for m in re.finditer(rb'AR\d{7}', art_data):
    idx = m.start()
    code = m.group(0).decode()
    tombstone = art_data[idx-8:idx]
    if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
        continue
    fam_bytes = art_data[idx-16:idx-8]
    fam_id = struct.unpack('<Q', fam_bytes)[0] if len(fam_bytes) == 8 else 0
    if fam_id == 4:
        sack_items.append(cat_dict.get(code, {'article_code': code}))

ERRORS = {'2031E192', 'GW8747', '354401125', '2031E192 S', 'GW8747  42', '354401125 44.5'}
valid = [it for it in sack_items if it.get('reference') not in ERRORS and not any(e in it.get('reference', '') for e in ['2031E192', 'GW8747', '354401125'])]

def clean_sku(ref):
    r = ref.strip()
    r = re.sub(r'[\s\.\-]+[X2-5]*[SML]+$', '', r, flags=re.I)
    r = re.sub(r'^(\d{7})\s+(\d{3})$', r'\1-\2', r)
    return r

grouped = {}
for it in valid:
    p_sku = clean_sku(it.get('reference', ''))
    grouped.setdefault(p_sku, []).append(it)

# Fetch existing products in WC
existing_res = requests.get(f"{cfg.WEB_API_URL}/products?per_page=100&category=31", auth=auth, verify=False)
already_in_wc = {}
if existing_res.ok:
    for p in existing_res.json():
        if p.get('sku'):
            already_in_wc[p['sku'].upper()] = p['id']

MODELS_TO_PROCESS = []
for p_sku, arts in grouped.items():
    if p_sku.upper() in already_in_wc:
        print(f"Skipping {p_sku} (Already in WC as #{already_in_wc[p_sku.upper()]})", flush=True)
        continue
    
    brand = detect_bag_brand(p_sku, arts[0].get('barcode', ''))
    prices = [float(a.get('price', 0)) for a in arts if float(a.get('price', 0)) > 0]
    default_price = str(int(prices[0])) if prices else "0"
    is_draft = (default_price == "0")
    
    barcodes = [str(a.get('barcode')).strip() for a in arts if a.get('barcode')]
    first_barcode = barcodes[0] if barcodes else ""
    
    MODELS_TO_PROCESS.append({
        "sku": p_sku,
        "brand": brand,
        "price": default_price,
        "is_draft": is_draft,
        "barcode": first_barcode,
        "articles_count": len(arts),
        "raw_ref": arts[0].get('reference', '')
    })

print(f"\n[*] Total SACK models to process: {len(MODELS_TO_PROCESS)}", flush=True)

def process_single_bag(model):
    sku = model["sku"]
    brand = model["brand"]
    barcode = model["barcode"]
    raw_ref = model["raw_ref"]
    is_draft = model["is_draft"]
    
    print(f"\n🔍 Processing {brand} {sku} (Barcode: {barcode})...", flush=True)
    
    # 1. Official Title search
    title = f"{brand} {sku} Bag"
    title_queries = []
    if barcode and len(barcode) >= 8 and not barcode.startswith("999"):
        title_queries.append(f"{brand} {barcode}")
    title_queries.append(f"{brand} {sku} bag")
    title_queries.append(f"{brand} {raw_ref} bag")
    
    for tq in title_queries:
        try:
            r_text = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"},
                json={"q": tq, "num": 3},
                timeout=8
            )
            if r_text.ok:
                org = r_text.json().get("organic", [])
                if org:
                    raw_title = org[0].get("title", "")
                    clean_title = re.sub(r'\s*[-|–]\s*(Amazon|eBay|JD Sports|Foot Locker|Zalando|ASOS|Under Armour|Nike|Michael Kors|Lacoste|Walmart|Target).*$', '', raw_title, flags=re.I).strip()
                    if clean_title and len(clean_title) > 6 and not any(bad in clean_title.lower() for bad in ['optical drive', 'bookcase', 'key holder', 'figurine']):
                        title = clean_title
                        break
        except Exception as e:
            pass
            
    if sku not in title:
        title = f"{title} | {sku}"
    print(f"  📝 Title: {title}", flush=True)
    
    # 2. Multi-angle images search
    uploaded_media = []
    seen_urls = set()
    
    image_queries = []
    if barcode and len(barcode) >= 8 and not barcode.startswith("999"):
        image_queries.append(f"{brand} {barcode}")
    image_queries.append(f"{brand} {sku} bag studio")
    image_queries.append(f"{brand} {sku} bag")
    if raw_ref != sku:
        image_queries.append(f"{brand} {raw_ref} bag")
        
    for iq in image_queries:
        if len(uploaded_media) >= 3:
            break
        try:
            r_img = requests.post(
                "https://google.serper.dev/images",
                headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"},
                json={"q": iq, "num": 12},
                timeout=8
            )
            if r_img.ok:
                for item in r_img.json().get("images", []):
                    u = enhance_img_url(item.get("imageUrl", ""))
                    if not u or u in seen_urls:
                        continue
                    seen_urls.add(u)
                    u_lower = u.lower()
                    if any(bad in u_lower for bad in ['poshmark', 'mercari', 'vinted', 'offerup', 'walmart.com/ip', 'target.scene7']):
                        continue
                    try:
                        r_dl = requests.get(u, headers=HEADERS, timeout=6)
                        if r_dl.ok and len(r_dl.content) > 10000:
                            img = Image.open(BytesIO(r_dl.content))
                            w, h = img.size
                            if w < 400 or h < 400:
                                continue
                            if img.mode in ('RGBA', 'P', 'LA'):
                                img = img.convert('RGB')
                            buf = BytesIO()
                            img.save(buf, format='JPEG', quality=95)
                            fn = f"{sku}_{len(uploaded_media)+1}.jpg"
                            mid = upload_local_jpeg(buf.getvalue(), fn)
                            if mid:
                                uploaded_media.append({"id": mid})
                                print(f"  ✅ Angle #{len(uploaded_media)} for {sku} ({w}x{h}) -> ID #{mid}", flush=True)
                            if len(uploaded_media) >= 3:
                                break
                    except Exception:
                        pass
        except Exception:
            pass
            
    # 3. Create or update product in WooCommerce
    payload = {
        "name": title,
        "type": "simple",
        "regular_price": model["price"],
        "sku": sku,
        "status": "draft" if is_draft else "publish",
        "manage_stock": True,
        "stock_quantity": model["articles_count"],
        "stock_status": "instock" if not is_draft else "outofstock",
        "categories": [{"id": 31, "name": "Bags"}],
        "attributes": [
            {
                "id": 0,
                "name": "Taille",
                "position": 0,
                "visible": True,
                "variation": False,
                "options": ["Taille Unique"]
            }
        ],
        "images": uploaded_media
    }
    
    res = requests.post(f"{cfg.WEB_API_URL}/products", auth=auth, verify=False, json=payload, timeout=20)
    if res.ok:
        prod_id = res.json().get("id")
        print(f"🎉 Created Product #{prod_id} for {sku} ({model['price']} MAD, {len(uploaded_media)} images, status: {payload['status']})!", flush=True)
        return {"sku": sku, "id": prod_id, "status": "success", "images": len(uploaded_media)}
    else:
        err = res.json() if res.status_code != 500 else res.text
        # Duplicate SKU fallback
        if isinstance(err, dict) and err.get('code') == 'product_invalid_sku':
            exist_id = err.get('data', {}).get('resource_id')
            if exist_id:
                up_res = requests.put(f"{cfg.WEB_API_URL}/products/{exist_id}", auth=auth, verify=False, json=payload, timeout=20)
                if up_res.ok:
                    print(f"🔄 Updated Existing Product #{exist_id} for {sku}!", flush=True)
                    return {"sku": sku, "id": exist_id, "status": "updated", "images": len(uploaded_media)}
        print(f"❌ Failed to create product for {sku}: {res.text}", flush=True)
        return {"sku": sku, "id": None, "status": "failed", "error": res.text}

# Run with 4 concurrent workers
t0 = time.time()
with ThreadPoolExecutor(max_workers=4) as executor:
    results = list(executor.map(process_single_bag, MODELS_TO_PROCESS))

print(f"\n[FINISHED] Processed {len(results)} models in {time.time() - t0:.2f} seconds!", flush=True)
successes = [r for r in results if r.get('id')]
print(f"Success rate: {len(successes)} / {len(results)} deployed successfully!", flush=True)
