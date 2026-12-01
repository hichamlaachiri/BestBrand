import sys, requests
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

res = requests.get(f"{wc_url}/products?per_page=100&category=31", auth=auth, verify=False)
products = res.json()

target_ids = [2993, 3018, 3019, 3066, 3058, 2960, 3133, 3099, 3072, 3052, 3046, 3035]
for p in products:
    if p['id'] in target_ids:
        print(f"\n--- ID #{p['id']} | SKU: {p['sku']} | Name: {p['name']} ---")
        for i, img in enumerate(p.get('images', [])):
            print(f"  Img {i+1}: {img['src']}")
