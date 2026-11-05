from backend.sync.ecommerce_client import WooCommerceBridgeClient
import time

client = WooCommerceBridgeClient()
print("Fetching all draft products from WooCommerce...")

draft_ids = []
for page in range(1, 10):
    res = client.session.get(f"{client.base_url}/products", params={"per_page": 100, "page": page, "status": "draft"})
    if res.status_code != 200:
        break
    items = res.json()
    if not items:
        break
    for p in items:
        draft_ids.append(p["id"])

print(f"Found {len(draft_ids)} products in DRAFT.")

# Batch update them to 'publish' (up to 100 per request)
batch_size = 50
total_published = 0

for i in range(0, len(draft_ids), batch_size):
    chunk = draft_ids[i:i + batch_size]
    update_list = [{"id": pid, "status": "publish"} for pid in chunk]
    
    url = f"{client.base_url}/products/batch"
    res = client.session.post(url, json={"update": update_list}, timeout=30)
    if res.status_code in (200, 201):
        total_published += len(chunk)
        print(f"  Published batch {i // batch_size + 1}: {len(chunk)} products now live!")
    else:
        print(f"  Warning on batch {i // batch_size + 1}: HTTP {res.status_code}")
    time.sleep(1)

print(f"\nFinished! Total products switched from DRAFT to PUBLISHED: {total_published}")
