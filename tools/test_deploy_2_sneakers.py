import sys, os, requests, re, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
from PIL import Image
import numpy as np
from io import BytesIO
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
    except Exception as e:
        pass
    return None

def center_crop_shoe(im, target_size=1200):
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
    except Exception as e:
        print(f"Upload error: {e}")
    return None

test_models = [
    {
        "sku": "U1906RNB",
        "brand": "New Balance",
        "price": "1200",
        "sizes": ["40", "41", "42", "42.5", "43", "44"],
        "barcode": "9992026142443"
    },
    {
        "sku": "FN6958-102",
        "brand": "Nike",
        "price": "1000",
        "sizes": ["40", "41", "42"],
        "barcode": "197593657879"
    }
]

for m in test_models:
    sku = m["sku"]
    brand = m["brand"]
    price = m["price"]
    sizes = m["sizes"]
    print(f"\n👟 Testing {brand} {sku}...")
    
    # 1. Search title
    title = f"{brand} {sku} Sneaker"
    t_res = requests.post("https://google.serper.dev/search", headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}, json={"q": f"{brand} {sku} sneaker", "num": 3}, timeout=8)
    if t_res.ok:
        org = t_res.json().get("organic", [])
        if org:
            raw_t = org[0].get("title", "")
            clean_t = re.sub(r'\s*[-|–]\s*(Amazon|eBay|JD Sports|Foot Locker|Zalando|ASOS|Nike|New Balance).*$', '', raw_t, flags=re.I).strip()
            if len(clean_t) > 6:
                title = clean_t
    if sku not in title:
        title = f"{title} | {sku}"
    print(f"  Title: {title}")
    
    # 2. Search images
    im_res = requests.post("https://google.serper.dev/images", headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}, json={"q": f"{brand} {sku} shoes studio", "num": 8}, timeout=8)
    media_ids = []
    if im_res.ok:
        img_list = im_res.json().get("images", [])
        for i, img_obj in enumerate(img_list):
            u = img_obj.get("imageUrl")
            if not u or any(bad in u.lower() for bad in ['sock', 'hoodie', 'apparel', 'shirt']):
                continue
            im = download_img(u)
            if im:
                centered = center_crop_shoe(im)
                mid = upload_pillow_img(centered, f"{sku}_test_{len(media_ids)+1}.jpg")
                if mid:
                    media_ids.append({'id': mid})
                    print(f"    Uploaded image {len(media_ids)} -> Media #{mid}")
            if len(media_ids) >= 3:
                break
                
    # 3. Create WC product
    payload = {
        "name": title,
        "type": "simple",
        "regular_price": price,
        "sku": sku,
        "status": "publish",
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
    r = requests.post(f"{wc_url}/products", json=payload, auth=auth, verify=False, timeout=20)
    if r.ok:
        created_p = r.json()
        print(f"  ✨ Created Product #{created_p['id']} successfully!")
    else:
        print(f"  ❌ Error: {r.status_code} {r.text[:150]}")

print("\nTest completed.")
