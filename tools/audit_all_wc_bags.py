import sys, os, requests, json, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

res = requests.get(f"{wc_url}/products?per_page=100&category=31", auth=auth, verify=False)
products = res.json()
print(f"Total products in Bags (category 31): {len(products)}")

flagged = []
for p in products:
    pid = p['id']
    name = p['name']
    sku = p.get('sku', '')
    price = p.get('price', '')
    status = p.get('status', '')
    images = [img['src'] for img in p.get('images', [])]
    
    # Check if name contains non-bag keywords or suspicious things
    suspicious = False
    lower_name = name.lower()
    for bad in ['sunglasses', 'shoe', 'sneaker', 'jeans', 'pant', 'short', 't-shirt', 'tee', 'hoodie', 'jacket', 'coat', 'official website', 'glasses']:
        if bad in lower_name:
            suspicious = True
            break
            
    print(f"ID #{pid:4d} | SKU: {sku:22s} | Price: {price:6s} MAD | Status: {status:7s} | Imgs: {len(images)} | Name: {name}")
    if suspicious:
        flagged.append((pid, sku, name, images))

print(f"\nFlagged by name ({len(flagged)}):")
for f in flagged:
    print(f"{f[0]} | {f[1]} | {f[2]}", flush=True)
