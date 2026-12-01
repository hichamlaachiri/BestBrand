import sys, os, time, re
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

# 1. Update existing product #1622 (1380873)
p1622 = {
    "name": "Under Armour Men's UA Storm Insulated Vest | 1380873",
    "regular_price": "700",
    "status": "publish",
    "categories": [{"id": 29, "name": "Jackets & Vests"}],
    "attributes": [{"id": 0, "name": "Taille", "position": 0, "visible": True, "variation": False, "options": ["M"]}]
}
r1622 = requests.put(f"{cfg.WEB_API_URL}/products/1622", auth=auth, verify=False, json=p1622)
print("Updated Product #1622 (1380873):", r1622.ok)

# 2. Update existing product #721 (IM1436-010)
p721 = {
    "name": "Nike Sportswear Puffer Sleeveless Vest | IM1436-010",
    "regular_price": "750",
    "status": "publish",
    "categories": [{"id": 29, "name": "Jackets & Vests"}],
    "attributes": [{"id": 0, "name": "Taille", "position": 0, "visible": True, "variation": False, "options": ["L"]}]
}
r721 = requests.put(f"{cfg.WEB_API_URL}/products/721", auth=auth, verify=False, json=p721)
print("Updated Product #721 (IM1436-010):", r721.ok)

# 3. Models to scrape and create
NEW_MODELS = [
    {
        "sku": "OF620AVBUQ-BLK",
        "name": "Michael Kors Signature Logo Reversible Puffer Vest - Black | OF620AVBUQ",
        "price": "1600",
        "sizes": ["S", "M", "L"],
        "stock": 3,
        "query": "Michael Kors OF620AVBUQ black reversible vest studio",
        "articles": ["AR0001576", "AR0001578", "AR0001562"]
    },
    {
        "sku": "OF620AVBUQ-BLU",
        "name": "Michael Kors Signature Logo Reversible Puffer Vest - Blue | OF620AVBUQ",
        "price": "1600",
        "sizes": ["M"],
        "stock": 1,
        "query": "Michael Kors OF620AVBUQ blue reversible vest studio",
        "articles": ["AR0001577"]
    },
    {
        "sku": "FV7273-222",
        "name": "Jordan Flight Down Gilet Sleeveless Puffer Vest | FV7273-222",
        "price": "600",
        "sizes": ["S", "M"],
        "stock": 2,
        "query": "Jordan FV7273-222 down vest gilet studio",
        "articles": ["AR0000440", "AR0000441"]
    },
    {
        "sku": "1385838",
        "name": "Under Armour UA Legend Down Men's Puffer Vest | 1385838",
        "price": "750",
        "sizes": ["S", "M"],
        "stock": 2,
        "query": "Under Armour 1385838 legend down vest studio",
        "articles": ["AR0000142", "AR0000143"]
    },
    {
        "sku": "IM6582-010",
        "name": "Nike Therma-FIT Repel Miler Running Vest | IM6582-010",
        "price": "700",
        "sizes": ["XL"],
        "stock": 1,
        "query": "Nike IM6582-010 vest gilet running studio",
        "articles": ["AR0001813"]
    }
]

for m in NEW_MODELS:
    sku = m["sku"]
    print(f"\n🔍 Processing {sku} ({m['query']})...")
    
    # Check if already exists
    chk = requests.get(f"{cfg.WEB_API_URL}/products", auth=auth, verify=False, params={"search": sku})
    if chk.ok and chk.json():
        print(f"Product {sku} already exists: #{chk.json()[0]['id']}")
        continue

    # Search images
    s_res = requests.post(
        'https://google.serper.dev/images',
        headers={'X-API-KEY': cfg.SERPER_API_KEY, 'Content-Type': 'application/json'},
        json={'q': m['query'], 'num': 15}
    )

    uploaded_media = []
    if s_res.ok:
        for item in s_res.json().get('images', []):
            u = item.get('imageUrl')
            if not u: continue
            u_lower = u.lower()
            if any(bad in u_lower for bad in ['poshmark', 'mercari', 'vinted', 'offerup']): continue
            try:
                r = requests.get(u, headers=HEADERS, timeout=6)
                if r.status_code == 200 and len(r.content) > 8000:
                    img = Image.open(BytesIO(r.content))
                    w, h = img.size
                    if w < 300 or h < 300: continue
                    if img.mode in ('RGBA', 'P', 'LA'): img = img.convert('RGB')
                    buf = BytesIO()
                    img.save(buf, format='JPEG', quality=95)
                    fn = f"{sku}_{len(uploaded_media)+1}.jpg"
                    mid = upload_local_jpeg(buf.getvalue(), fn)
                    if mid:
                        uploaded_media.append({'id': mid})
                        print(f"  ✅ Uploaded Angle #{len(uploaded_media)} ({w}x{h}) -> ID #{mid}")
                    if len(uploaded_media) >= 3:
                        break
            except Exception:
                pass

    # Create in WooCommerce
    payload = {
        "name": m["name"],
        "type": "simple",
        "regular_price": m["price"],
        "sku": sku,
        "status": "publish",
        "manage_stock": True,
        "stock_quantity": m["stock"],
        "stock_status": "instock",
        "categories": [{"id": 29, "name": "Jackets & Vests"}],
        "attributes": [
            {
                "id": 0,
                "name": "Taille",
                "position": 0,
                "visible": True,
                "variation": False,
                "options": m["sizes"]
            }
        ],
        "images": uploaded_media
    }
    create_res = requests.post(f"{cfg.WEB_API_URL}/products", auth=auth, verify=False, json=payload, timeout=20)
    if create_res.ok:
        print(f"🎉 Created Product #{create_res.json().get('id')} for {sku} with {len(uploaded_media)} HD images!")
    else:
        print(f"❌ Failed to create {sku}: {create_res.text}")

print("\n[DONE] Vests deployed successfully!")
