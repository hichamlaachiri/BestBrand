import sys, os, time, re, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

import requests
from io import BytesIO
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

def detect_brand(sku):
    s = sku.upper()
    if s.startswith(('CW', 'DX', 'FN', 'HF', 'FB', 'HV')):
        return "Nike"
    if s.startswith(('13', '16', '35')):
        return "Under Armour"
    if 'NB' in s:
        return "New Balance"
    if s.startswith(('MC', 'MM')):
        return "Antony Morato"
    return ""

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
        print(f"Error uploading {filename}: {e}")
    return None

# Load KASSADORA models from DB
from backend.sync.local_reader import get_local_catalog
import struct

art_path = os.path.join(cfg.DATA_DIR, 'Article.FIC')
with open(art_path, 'rb') as f:
    art_data = f.read()

catalog = get_local_catalog()
cat_dict = {it['article_code']: it for it in catalog}

family_9_articles = []
for m in re.finditer(rb'AR\d{7}', art_data):
    idx = m.start()
    code = m.group(0).decode()
    tombstone = art_data[idx-8:idx]
    if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
        continue
    fam_bytes = art_data[idx-16:idx-8]
    fam_id = struct.unpack('<Q', fam_bytes)[0] if len(fam_bytes) == 8 else 0
    if fam_id == 9:
        family_9_articles.append(cat_dict.get(code, {}))

# Group by parent SKU
grouped = {}
for info in family_9_articles:
    raw_parent = info.get('parent_sku') or info.get('reference', '')
    clean_parent = re.sub(r'[\s\.\-]+[X2-5]*[SML]+$', '', raw_parent.strip(), flags=re.I)
    clean_parent = re.sub(r'^(\d{7})\s+(\d{3})$', r'\1-\2', clean_parent)
    clean_parent = clean_parent.replace('NBMJ562 BK', 'NBMJ562-BK').replace('NBJM562-BK', 'NBMJ562-BK')
    grouped.setdefault(clean_parent, []).append(info)

# Filter out the 5 already published models
ALREADY_PUBLISHED = {'DX2038-410', 'HV0532-010', 'FB7331-340', 'FB8195-410', '1389182'}
MODELS_TO_PROCESS = []

for p_sku, arts in grouped.items():
    if p_sku.upper() in ALREADY_PUBLISHED:
        continue
    
    brand = detect_brand(p_sku)
    sizes = sorted(set(str(a.get('size')).strip().upper() for a in arts if a.get('size')))
    prices = [float(a.get('price', 0)) for a in arts if float(a.get('price', 0)) > 0]
    default_price = str(int(prices[0])) if prices else "900"
    
    barcodes = [str(a.get('barcode')).strip() for a in arts if a.get('barcode')]
    first_barcode = barcodes[0] if barcodes else ""
    
    MODELS_TO_PROCESS.append({
        "sku": p_sku,
        "brand": brand,
        "sizes": sizes,
        "price": default_price,
        "barcode": first_barcode,
        "articles_count": len(arts)
    })

print(f"[*] Total KASSADORA models to scrape & deploy: {len(MODELS_TO_PROCESS)}")

def process_single_model(model):
    sku = model["sku"]
    brand = model["brand"]
    barcode = model["barcode"]
    
    print(f"\n🔍 Processing {brand} {sku}...")
    
    # 1. Search official title
    query = f"{brand} {sku} jacket"
    if barcode and len(barcode) >= 8 and not barcode.startswith("999"):
        title_query = f"{brand} {barcode}"
    else:
        title_query = query
        
    title = f"{brand} {sku} Performance Jacket"
    try:
        r_text = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"},
            json={"q": title_query, "num": 3},
            timeout=8
        )
        if r_text.ok:
            organic = r_text.json().get("organic", [])
            if organic:
                raw_title = organic[0].get("title", "")
                clean_title = re.sub(r'\s*[-|–]\s*(Amazon|eBay|JD Sports|Foot Locker|Zalando|ASOS|Under Armour|Nike|New Balance).*$', '', raw_title, flags=re.I).strip()
                if clean_title and len(clean_title) > 5:
                    title = clean_title
    except Exception as e:
        print(f"Error fetching title for {sku}: {e}")

    # Ensure title contains SKU
    if sku not in title:
        title = f"{title} | {sku}"

    # 2. Search 3 HD multi-angle images
    uploaded_media = []
    try:
        r_img = requests.post(
            "https://google.serper.dev/images",
            headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"},
            json={"q": f"{brand} {sku} jacket studio", "num": 15},
            timeout=10
        )
        if r_img.ok:
            for item in r_img.json().get("images", []):
                u = item.get("imageUrl")
                if not u:
                    continue
                u_lower = u.lower()
                if any(bad in u_lower for bad in ['poshmark', 'mercari', 'vinted', 'offerup']):
                    continue
                try:
                    r_dl = requests.get(u, headers=HEADERS, timeout=6)
                    if r_dl.status_code == 200 and len(r_dl.content) > 10000:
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
                            print(f"  ✅ Angle #{len(uploaded_media)} for {sku} ({w}x{h}) -> ID #{mid}")
                        if len(uploaded_media) >= 3:
                            break
                except Exception:
                    pass
    except Exception as e:
        print(f"Error searching images for {sku}: {e}")

    # Fallback image search without "studio" if fewer than 2 images found
    if len(uploaded_media) < 2:
        try:
            r_fb = requests.post(
                "https://google.serper.dev/images",
                headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"},
                json={"q": f"{brand} {sku} doudoune", "num": 8},
                timeout=8
            )
            if r_fb.ok:
                for item in r_fb.json().get("images", []):
                    u = item.get("imageUrl")
                    if not u: continue
                    try:
                        r_dl = requests.get(u, headers=HEADERS, timeout=5)
                        if r_dl.status_code == 200 and len(r_dl.content) > 8000:
                            img = Image.open(BytesIO(r_dl.content))
                            if img.size[0] < 400 or img.size[1] < 400: continue
                            if img.mode in ('RGBA', 'P', 'LA'): img = img.convert('RGB')
                            buf = BytesIO()
                            img.save(buf, format='JPEG', quality=95)
                            fn = f"{sku}_{len(uploaded_media)+1}.jpg"
                            mid = upload_local_jpeg(buf.getvalue(), fn)
                            if mid:
                                uploaded_media.append({"id": mid})
                                print(f"  ✅ Fallback Angle #{len(uploaded_media)} for {sku} -> ID #{mid}")
                            if len(uploaded_media) >= 3: break
                    except: pass
        except: pass

    # 3. Create product in WooCommerce
    payload = {
        "name": title,
        "type": "simple",
        "regular_price": model["price"],
        "sku": sku,
        "status": "publish",
        "manage_stock": True,
        "stock_quantity": model["articles_count"],
        "stock_status": "instock",
        "categories": [{"id": 29, "name": "Jackets"}],
        "attributes": [
            {
                "id": 0,
                "name": "Taille",
                "position": 0,
                "visible": True,
                "variation": False,
                "options": model["sizes"]
            }
        ],
        "images": uploaded_media
    }
    
    res = requests.post(f"{cfg.WEB_API_URL}/products", auth=auth, verify=False, json=payload, timeout=20)
    if res.ok:
        prod_id = res.json().get("id")
        print(f"🎉 Created Product #{prod_id} for {sku} with {len(uploaded_media)} images!")
        return {"sku": sku, "id": prod_id, "status": "success", "images": len(uploaded_media)}
    else:
        print(f"❌ Failed to create product for {sku}: {res.text}")
        return {"sku": sku, "id": None, "status": "failed", "error": res.text}

# Run parallel scraping & upload (4 concurrent workers to avoid overloading WordPress Media API)
t0 = time.time()
with ThreadPoolExecutor(max_workers=4) as executor:
    results = list(executor.map(process_single_model, MODELS_TO_PROCESS))

print(f"\n[FINISHED] Processed {len(results)} models in {time.time() - t0:.2f} seconds!")
for r in results:
    print(f"  {r['sku']}: ID #{r.get('id')} ({r['status']}, {r.get('images', 0)} imgs)")
