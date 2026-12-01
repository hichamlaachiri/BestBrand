import sys, requests, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
from io import BytesIO
from PIL import Image
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

urls = [
    "https://underarmour.scene7.com/is/image/Underarmour/1360463-001_SLF_SL?wid=1200&hei=1500",
    "https://epicsports.cachefly.net/images/182481/600/under-armour-loudon-small-duffle-bag-1360463.jpg",
    "https://epicsports.cachefly.net/variants/182481/127470/500/under-armour-loudon-small-duffle-bag-1360463.jpg"
]

new_media = []
for i, u in enumerate(urls):
    r = requests.get(u, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
    if r.ok:
        img = Image.open(BytesIO(r.content)).convert('RGB')
        buf = BytesIO()
        img.save(buf, format='JPEG', quality=95)
        fn = f"1360463-377_bag_{i+1}.jpg"
        req_h = {'Content-Disposition': f'attachment; filename="{fn}"', 'Content-Type': 'image/jpeg'}
        res = requests.post(media_url, headers=req_h, data=buf.getvalue(), auth=auth, verify=False, timeout=25)
        if res.ok:
            new_media.append({'id': res.json()['id']})
            print('Uploaded', fn, '->', res.json()['id'])

if new_media:
    up = requests.put(f"{cfg.WEB_API_URL}/products/3151", auth=auth, verify=False, json={'images': new_media})
    print('Product 3151 updated:', up.status_code, len(up.json().get('images', [])))
