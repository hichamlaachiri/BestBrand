import sys, requests, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

res = requests.get(f"{wc_url}/products/2835", auth=auth, verify=False)
p = res.json()
print("Product #2835:")
print(f"  Type: {p.get('type')}")
print(f"  Attributes: {p.get('attributes')}")
print(f"  Variations: {p.get('variations')}")
print(f"  Meta data count: {len(p.get('meta_data', []))}")
for m in p.get('meta_data', []):
    if any(k in m.get('key', '').lower() for k in ['size', 'barcode', 'caisse', 'taille']):
        print(f"    Meta {m.get('key')}: {m.get('value')}")
