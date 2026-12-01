import sys, os, time, re, json, struct
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

import requests
from io import BytesIO
from PIL import Image
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed
import backend.config as cfg
from backend.sync.local_reader import get_local_catalog
from collections import defaultdict
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"}

def download_img(url):
    try:
        r = requests.get(url, headers=headers, timeout=12)
        if r.ok and len(r.content) > 3000:
            return Image.open(BytesIO(r.content)).convert('RGB')
    except Exception:
        pass
    return None

def center_crop_shoe(im, target_size=1200):
    try:
        arr = np.array(im)
        h, w, _ = arr.shape
        corner_bg = arr[0, 0].astype(int)
        diff = np.abs(arr.astype(int) - corner_bg).max(axis=2)
        mask = diff > 20
        
        rows = np.any(mask, axis=1)
        cols = np.any(mask, axis=0)
        if not np.any(rows) or not np.any(cols):
            return im.resize((target_size, target_size), Image.Resampling.LANCZOS)
        
        ymin, ymax = np.where(rows)[0][[0, -1]]
        xmin, xmax = np.where(cols)[0][[0, -1]]
        
        pad = 12
        ymin = max(0, ymin - pad)
        ymax = min(h, ymax + pad)
        xmin = max(0, xmin - pad)
        xmax = min(w, xmax + pad)
        
        obj = im.crop((xmin, ymin, xmax, ymax))
        ow, oh = obj.size
        
        max_side = int(target_size * 0.85)
        scale = min(max_side / ow, max_side / oh)
        nw, nh = int(ow * scale), int(oh * scale)
        obj_resized = obj.resize((nw, nh), Image.Resampling.LANCZOS)
        
        bg_tuple = tuple(int(c) for c in corner_bg)
        canvas = Image.new('RGB', (target_size, target_size), bg_tuple)
        px = (target_size - nw) // 2
        py = (target_size - nh) // 2
        canvas.paste(obj_resized, (px, py))
        return canvas
    except Exception:
        return im.resize((target_size, target_size), Image.Resampling.LANCZOS)

def upload_pillow_img(im, filename):
    buf = BytesIO()
    im.save(buf, format='JPEG', quality=92)
    data = buf.getvalue()
    try:
        req_headers = {
            'Content-Disposition': f'attachment; filename="{filename}"',
            'Content-Type': 'image/jpeg'
        }
        res = requests.post(media_url, headers=req_headers, data=data, auth=auth, verify=False, timeout=25)
        if res.ok:
            return res.json().get('id')
    except Exception:
        pass
    return None

def clean_shoe_parent(ref):
    r = ref.strip()
    r = re.sub(r'[\s,]+([1-4][0-9](?:[,.][0-9])?|[2-3][0-9])$', '', r)
    r = re.sub(r'^([A-Z0-9]+)\s+([A-Z0-9]{3,4})$', r'\1-\2', r)
    return r.strip().upper()

def detect_shoe_brand(p_sku):
    s = p_sku.upper()
    if any(s.startswith(k) for k in ['U1906', 'M1906', 'U9060', 'MR530', 'BB550', 'ML2002', 'MS327', 'WS327', 'U574', 'M2002', 'U530', 'U990', 'M990', 'W574']):
        return "New Balance"
    if any(s.startswith(k) for k in ['3M', '61.', '62.', '619', '629', '639', '649']):
        return "On Running"
    if any(s.startswith(k) for k in ['1201', '1202', '1203', '1011', '1012', '1191', 'GEL']):
        return "Asics"
    if any(s.startswith(k) for k in ['302']):
        return "Under Armour"
    if any(s.startswith(k) for k in ['46S', '45S', '44S', '43S', '42S', '41S', '47S', '48S', '40S']):
        return "Lacoste"
    if any(s.startswith(k) for k in [
        'ID', 'IF', 'IG', 'IH', 'IE', 'GW', 'HP', 'HQ', 'HR', 'GY', 'GX', 'GZ', 'JH', 'JI', 'JS', 'BB', 'B4', 'EG', 'EF', 'EE', 'FW', 'FV', 'FY', 'FZ'
    ]):
        return "Adidas"
    if any(s.startswith(k) for k in [
        'FN', 'HF', 'FQ', 'DV', 'DZ', 'FD', 'FB', 'FJ', 'HM', 'HV', 'IB', 'IM', 'CW', 'CD', 'DH', 'DJ', 'DM', 'DR', 'DQ', 'DN', 'DA', 'CZ', 'CT', 'CU', 'CI', 'CJ', 'CK', 'BQ', 'BV', 'AT', 'AQ', 'AR', 'AH', 'AJ', 'AO', 'AV', 'AA', 'CV', 'DB', 'DC', 'DD', 'DX'
    ]):
        return "Nike"
    return "Sportswear Sneaker"

# 1. Load active articles in Family 8
art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    art_data = f.read()

catalog = get_local_catalog()
cat_dict = {it['article_code']: it for it in catalog}

f8_articles = []
for m in re.finditer(rb'AR\d{7}', art_data):
    idx = m.start()
    code = m.group(0).decode()
    tombstone = art_data[idx-8:idx]
    if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
        continue
    fam_bytes = art_data[idx-16:idx-8]
    if len(fam_bytes) == 8 and struct.unpack('<Q', fam_bytes)[0] == 8:
        f8_articles.append(cat_dict.get(code, {'article_code': code}))

grouped = defaultdict(list)
for a in f8_articles:
    p_sku = clean_shoe_parent(a.get('reference', ''))
    grouped[p_sku].append(a)

print(f"Total Unique Sneaker Models in Caisse: {len(grouped)} (from {len(f8_articles)} articles)")

# 2. Get existing products in WooCommerce Category 19
existing_res = requests.get(f"{wc_url}/products?per_page=100&category=19", auth=auth, verify=False)
already_in_wc = {}
if existing_res.ok:
    for p in existing_res.json():
        if p.get('sku'):
            already_in_wc[p['sku'].upper()] = p['id']

print(f"Already in WooCommerce (Category 19): {len(already_in_wc)} models")

# Prepare models list
MODELS_TO_PROCESS = []
for p_sku, arts in grouped.items():
    if p_sku.upper() in already_in_wc:
        continue
    
    brand = detect_shoe_brand(p_sku)
    prices = [float(a.get('price', 0)) for a in arts if float(a.get('price', 0)) > 0]
    default_price = str(int(prices[0])) if prices else "0"
    is_draft = (default_price == "0")
    
    # Collect unique sizes
    sizes = []
    for a in arts:
        sz = str(a.get('size', '')).strip()
        if sz and sz not in sizes:
            sizes.append(sz)
    if not sizes:
        sizes = ["40", "41", "42", "43"]
        
    barcodes = [str(a.get('barcode')).strip() for a in arts if a.get('barcode')]
    first_bc = barcodes[0] if barcodes else ""
    
    MODELS_TO_PROCESS.append({
        "sku": p_sku,
        "brand": brand,
        "price": default_price,
        "is_draft": is_draft,
        "sizes": sizes,
        "barcode": first_bc,
        "articles": arts
    })

print(f"[*] Models remaining to deploy: {len(MODELS_TO_PROCESS)}\n", flush=True)

deployed_results = []

def process_single_shoe(model):
    sku = model["sku"]
    brand = model["brand"]
    price = model["price"]
    is_draft = model["is_draft"]
    sizes = model["sizes"]
    barcode = model["barcode"]
    
    # 1. Search official title
    title = f"{brand} {sku} Sneaker"
    t_queries = []
    if barcode and len(barcode) >= 8 and not barcode.startswith("999"):
        t_queries.append(f"{brand} {barcode}")
    t_queries.append(f"{brand} {sku} sneaker")
    t_queries.append(f"{brand} {sku}")
    
    for tq in t_queries:
        try:
            r_text = requests.post("https://google.serper.dev/search", headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}, json={"q": tq, "num": 3}, timeout=7)
            if r_text.ok:
                org = r_text.json().get("organic", [])
                if org:
                    raw_title = org[0].get("title", "")
                    clean_title = re.sub(r'\s*[-|–]\s*(Amazon|eBay|JD Sports|Foot Locker|Zalando|ASOS|Nike|New Balance|Adidas|On Running|Asics|StockX|GOAT|Flight Club).*$', '', raw_title, flags=re.I).strip()
                    if clean_title and len(clean_title) > 6 and not any(bad in clean_title.lower() for bad in ['sock', 'hoodie', 'apparel', 't-shirt', 'jacket']):
                        title = clean_title
                        break
        except Exception:
            pass
            
    if sku not in title:
        title = f"{title} | {sku}"
        
    # 2. Search images
    im_queries = []
    if barcode and len(barcode) >= 8 and not barcode.startswith("999"):
        im_queries.append(f"{brand} {barcode}")
    im_queries.append(f"{brand} {sku} shoes studio")
    im_queries.append(f"{brand} {sku} sneaker")
    
    media_ids = []
    seen_urls = set()
    for iq in im_queries:
        if len(media_ids) >= 3:
            break
        try:
            r_im = requests.post("https://google.serper.dev/images", headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}, json={"q": iq, "num": 6}, timeout=7)
            if r_im.ok:
                for img_obj in r_im.json().get("images", []):
                    u = img_obj.get("imageUrl")
                    if not u or u in seen_urls:
                        continue
                    seen_urls.add(u)
                    if any(bad in u.lower() for bad in ['sock', 'hoodie', 'apparel', 'shirt', 'jacket', 't-shirt']):
                        continue
                    im = download_img(u)
                    if im:
                        centered = center_crop_shoe(im)
                        mid = upload_pillow_img(centered, f"{sku}_{len(media_ids)+1}.jpg")
                        if mid:
                            media_ids.append({'id': mid})
                    if len(media_ids) >= 3:
                        break
        except Exception:
            pass
            
    # 3. Create WC Product
    payload = {
        "name": title,
        "type": "simple",
        "regular_price": price,
        "sku": sku,
        "status": "draft" if is_draft else "publish",
        "categories": [{"id": 19, "name": "Sneakers"}],
        "attributes": [
            {
                "name": "Taille",
                "visible": True,
                "variation": False,
                "options": sizes
            }
        ],
        "images": media_ids
    }
    
    try:
        r = requests.post(f"{wc_url}/products", json=payload, auth=auth, verify=False, timeout=20)
        if r.ok:
            prod_id = r.json().get('id')
            msg = f"✅ [{brand}] {sku} -> WC #{prod_id} ({price} MAD, {len(media_ids)} imgs, {len(sizes)} sizes: {', '.join(sizes[:4])})"
            print(msg, flush=True)
            return {"sku": sku, "id": prod_id, "title": title, "price": price, "images": len(media_ids), "sizes": sizes}
        else:
            print(f"❌ Failed {sku}: {r.status_code} {r.text[:80]}", flush=True)
    except Exception as e:
        print(f"❌ Error {sku}: {e}", flush=True)
    return None

# Run with ThreadPoolExecutor
print(f"🚀 Starting parallel turbo deployment of {len(MODELS_TO_PROCESS)} sneaker models with 6 workers...\n", flush=True)

success_count = 0
with ThreadPoolExecutor(max_workers=6) as executor:
    futures = {executor.submit(process_single_shoe, m): m for m in MODELS_TO_PROCESS}
    for fut in as_completed(futures):
        res = fut.result()
        if res:
            success_count += 1
            deployed_results.append(res)
            if success_count % 10 == 0:
                print(f"📊 Progress: {success_count}/{len(MODELS_TO_PROCESS)} sneakers deployed!", flush=True)

print(f"\n🎉 Finished deploying {success_count}/{len(MODELS_TO_PROCESS)} sneaker models!", flush=True)
