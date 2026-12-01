import sys, os, time, re, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

import requests
from io import BytesIO
from PIL import Image
import backend.config as cfg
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
    # Amazon master image
    if 'media-amazon.com' in u or 'ssl-images-amazon.com' in u:
        u = re.sub(r'\._[A-Z0-9_\-]+_\.', '.', u)
    # Lacoste high res
    elif 'imagena1.lacoste.com' in u:
        u = re.sub(r'imwidth=\d+', 'imwidth=1200', u)
    # Underarmour Scene7
    elif 'underarmour.scene7.com' in u:
        u = re.sub(r'wid=\d+', 'wid=1200', u)
        u = re.sub(r'hei=\d+', 'hei=1500', u)
    # Adidas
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
        print(f"Error uploading {filename}: {e}")
    return None

test_models = [
    {"sku": "1364190-002", "brand": "Under Armour", "price": "300", "barcode": "195250924265"},
    {"sku": "37F4LCOM1B", "brand": "Michael Kors", "price": "1200", "barcode": "197853053533"}
]

for m in test_models:
    sku = m["sku"]
    brand = m["brand"]
    bc = m["barcode"]
    price = m["price"]
    print(f"\n--- Testing {brand} {sku} ---")
    
    # 1. Title
    title = f"{brand} {sku} Bag"
    r_text = requests.post(
        "https://google.serper.dev/search",
        headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"},
        json={"q": f"{brand} {sku} bag", "num": 3},
        timeout=8
    )
    if r_text.ok:
        org = r_text.json().get("organic", [])
        if org:
            raw_title = org[0].get("title", "")
            clean = re.sub(r'\s*[-|–]\s*(Amazon|eBay|JD Sports|Foot Locker|Zalando|ASOS|Under Armour|Nike|Michael Kors|Lacoste).*$', '', raw_title, flags=re.I).strip()
            if clean and len(clean) > 5:
                title = clean
    if sku not in title:
        title = f"{title} | {sku}"
    print(f"Title: {title}")
    
    # 2. Images
    uploaded = []
    r_img = requests.post(
        "https://google.serper.dev/images",
        headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"},
        json={"q": f"{brand} {sku} bag studio", "num": 10},
        timeout=8
    )
    if r_img.ok:
        for item in r_img.json().get("images", []):
            u = enhance_img_url(item.get("imageUrl", ""))
            if not u or any(bad in u.lower() for bad in ['poshmark', 'mercari', 'vinted', 'offerup']):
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
                    fn = f"{sku}_{len(uploaded)+1}.jpg"
                    mid = upload_local_jpeg(buf.getvalue(), fn)
                    if mid:
                        uploaded.append({"id": mid})
                        print(f"  Angle #{len(uploaded)} ({w}x{h}) -> ID #{mid}")
                    if len(uploaded) >= 3:
                        break
            except Exception as e:
                pass
                
    # 3. Create WC product
    payload = {
        "name": title,
        "type": "simple",
        "regular_price": price,
        "sku": sku,
        "status": "publish",
        "manage_stock": True,
        "stock_quantity": 1,
        "stock_status": "instock",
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
        "images": uploaded
    }
    res = requests.post(f"{cfg.WEB_API_URL}/products", auth=auth, verify=False, json=payload, timeout=20)
    if res.ok:
        pid = res.json().get("id")
        print(f" SUCCESS: Created WC Product #{pid} with {len(uploaded)} images!")
    else:
        print(f" FAILED: {res.text}")
