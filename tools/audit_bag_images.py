import sys, os, requests
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
r = requests.get(f"{cfg.WEB_API_URL}/products?category=31&per_page=100", auth=auth, verify=False)
prods = r.json()

for p in prods:
    pid = p['id']
    sku = p.get('sku', '')
    name = p.get('name', '')
    imgs = [i['src'] for i in p.get('images', [])]
    first_img = imgs[0] if imgs else ""
    print(f"{pid:4} | {sku:24} | {name[:45]:45} | {first_img}")
