import sys, os
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import requests, re
from io import BytesIO
from PIL import Image
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

u = "https://imagena1.lacoste.com/dw/image/v2/AAUP_PRD/on/demandware.static/-/Sites-master/default/dw29514651/NH2349UT_000_32.jpg?imwidth=1200"
r = requests.get(u, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
img = Image.open(BytesIO(r.content)).convert('RGB')
buf = BytesIO()
img.save(buf, format='JPEG', quality=95)

req_headers = {'Content-Disposition': 'attachment; filename="NH2349UT000_3.jpg"', 'Content-Type': 'image/jpeg'}
res = requests.post(media_url, headers=req_headers, data=buf.getvalue(), auth=auth, verify=False, timeout=25)
mid = res.json()['id']
print('Uploaded 3rd angle mid:', mid)

# Update product 3014
cur = requests.get(f"{cfg.WEB_API_URL}/products/3014", auth=auth, verify=False).json()
imgs = cur.get('images', [])
imgs.append({'id': mid})

up_res = requests.put(f"{cfg.WEB_API_URL}/products/3014", auth=auth, verify=False, json={
    'name': "Lacoste Men's Classic Petit Piqué Flat Crossover Bag | NH2349UT000",
    'images': imgs
})
print('Product 3014 updated:', up_res.status_code, len(up_res.json().get('images', [])))
