import sys, os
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
    req_headers = {
        'Content-Disposition': f'attachment; filename="{filename}"',
        'Content-Type': 'image/jpeg'
    }
    res = requests.post(media_url, headers=req_headers, data=image_bytes, auth=auth, verify=False, timeout=25)
    if res.ok:
        return res.json().get('id')
    return None

urls = [
    'https://cdn11.bigcommerce.com/s-tz6xv0ocgq/images/stencil/original/products/58135/69357/UA13808731__27633.1735248160.jpg?c=1',
    'https://storage.googleapis.com/tradeinn-images/web/products_image/14004/original/140047761_4.jpg',
    'https://cdn.shopify.com/s/files/1/0603/3031/1875/files/1_a5bbf94f-c3b0-4cf5-bce2-050862e8b2d9.jpg?v=1712124715'
]

uploaded_media = []
for i, u in enumerate(urls):
    r = requests.get(u, headers=HEADERS, timeout=8)
    if r.status_code == 200:
        img = Image.open(BytesIO(r.content))
        if img.mode in ('RGBA', 'P', 'LA'):
            img = img.convert('RGB')
        buf = BytesIO()
        img.save(buf, format='JPEG', quality=95)
        fn = f"UA_1380873_studio_{i+1}.jpg"
        mid = upload_local_jpeg(buf.getvalue(), fn)
        if mid:
            uploaded_media.append({'id': mid})
            print(f"  ✅ Uploaded Studio Angle #{i+1} ({img.size[0]}x{img.size[1]}) -> Media ID #{mid}")

if uploaded_media:
    # Update product #1622 with clean official images & title
    payload = {
        "name": "Under Armour Men's UA Storm Insulated Vest | 1380873",
        "images": uploaded_media
    }
    up_res = requests.put(f"{cfg.WEB_API_URL}/products/1622", auth=auth, verify=False, json=payload)
    print(f"🎉 Updated Product #1622 with clean studio images: {up_res.ok}")
