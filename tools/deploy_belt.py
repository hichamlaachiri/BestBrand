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

# Search images on Serper
print("[*] Searching HD images for Lacoste RC3014 000 belt...")
s_res = requests.post(
    'https://google.serper.dev/images',
    headers={'X-API-KEY': cfg.SERPER_API_KEY, 'Content-Type': 'application/json'},
    json={'q': 'Lacoste RC3014 000 leather belt studio', 'num': 15}
)

uploaded_media = []
if s_res.ok:
    for item in s_res.json().get('images', []):
        u = item.get('imageUrl')
        if not u: continue
        try:
            r = requests.get(u, headers=HEADERS, timeout=6)
            if r.status_code == 200 and len(r.content) > 8000:
                img = Image.open(BytesIO(r.content))
                w, h = img.size
                if w < 400 or h < 400: continue
                if img.mode in ('RGBA', 'P', 'LA'):
                    img = img.convert('RGB')
                buf = BytesIO()
                img.save(buf, format='JPEG', quality=95)
                fn = f"RC3014_000_{len(uploaded_media)+1}.jpg"
                mid = upload_local_jpeg(buf.getvalue(), fn)
                if mid:
                    uploaded_media.append({'id': mid})
                    print(f"  ✅ Uploaded Angle #{len(uploaded_media)} ({w}x{h}) -> ID #{mid}")
                if len(uploaded_media) >= 3:
                    break
        except Exception as e:
            pass

# Create product
payload = {
    "name": "Lacoste Men's L.12.12 Signature Leather Belt | RC3014-000",
    "type": "simple",
    "regular_price": "400",
    "sku": "RC3014-000",
    "status": "publish",
    "manage_stock": True,
    "stock_quantity": 1,
    "stock_status": "instock",
    "categories": [{"id": 30, "name": "Belts"}],
    "attributes": [
        {
            "id": 0,
            "name": "Taille",
            "position": 0,
            "visible": True,
            "variation": False,
            "options": ["Taille Unique (Ajustable)"]
        }
    ],
    "images": uploaded_media,
    "meta_data": [
        {"key": "_caisse_model", "value": "RC3014 000"},
        {"key": "_caisse_family", "value": "SEMTA"},
        {"key": "_caisse_barcode", "value": "3617070990734"}
    ]
}

res = requests.post(f"{cfg.WEB_API_URL}/products", auth=auth, verify=False, json=payload, timeout=20)
if res.ok:
    p_data = res.json()
    print(f"🎉 Created Belt Product #{p_data.get('id')} with {len(uploaded_media)} HD images!")
else:
    print("Failed to create product:", res.text)
