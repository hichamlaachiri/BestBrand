import sys, requests, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

all_sneakers = []
page = 1
while True:
    res = requests.get(f"{wc_url}/products?per_page=100&page={page}&category=19", auth=auth, verify=False)
    if not res.ok:
        break
    data = res.json()
    if not data:
        break
    all_sneakers.extend(data)
    if len(data) < 100:
        break
    page += 1

print(f"Total Sneakers in WooCommerce Category 19: {len(all_sneakers)}")

# Breakdown by status
published = [s for s in all_sneakers if s.get('status') == 'publish']
drafts = [s for s in all_sneakers if s.get('status') == 'draft']
print(f"  Published: {len(published)}")
print(f"  Drafts (0 MAD / review): {len(drafts)}")

# Sample 10
print("\nSample 10 deployed sneakers:")
for s in all_sneakers[:10]:
    sizes = [o for att in s.get('attributes', []) for o in att.get('options', [])]
    print(f"  ID #{s['id']:4d} | SKU: {s.get('sku', ''):20s} | Price: {s.get('price'):5s} MAD | Imgs: {len(s.get('images', []))} | Sizes ({len(sizes)}): {', '.join(sizes[:4])} | {s['name'][:40]}")
