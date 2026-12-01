import sys, os, requests, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
from io import BytesIO
from PIL import Image
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

u = "https://images-na.ssl-images-amazon.com/images/I/71X+UvyQxuL.jpg"
r = requests.get(u, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}, timeout=10)
print('Status:', r.status_code, len(r.content))
img = Image.open(BytesIO(r.content)).convert('RGB')
print('Size:', img.size)
buf = BytesIO()
img.save(buf, format='JPEG', quality=95)

req_headers = {'Content-Disposition': 'attachment; filename="NH2349UT000_3.jpg"', 'Content-Type': 'image/jpeg'}
res = requests.post(media_url, headers=req_headers, data=buf.getvalue(), auth=auth, verify=False, timeout=25)
mid = res.json()['id']
print('Uploaded 3rd angle mid:', mid)

cur = requests.get(f"{cfg.WEB_API_URL}/products/3014", auth=auth, verify=False).json()
imgs = cur.get('images', [])
imgs.append({'id': mid})

up_res = requests.put(f"{cfg.WEB_API_URL}/products/3014", auth=auth, verify=False, json={
    'name': "Lacoste Men's Classic Petit Piqué Flat Crossover Bag | NH2349UT000",
    'images': imgs
})
print('Product 3014 updated:', up_res.status_code, len(up_res.json().get('images', [])))
