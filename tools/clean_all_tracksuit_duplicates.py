import os, sys, json, requests
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD

AUTH = (WP_USER, WP_APP_PASSWORD)

with open('frontend/public/caisse_stock.json', 'r', encoding='utf-8') as f:
    caisse_stock = json.load(f)

with open('frontend/public/caisse_sku_map.json', 'r', encoding='utf-8') as f:
    caisse_sku_map = json.load(f)

with open('frontend/public/caisse_barcodes.json', 'r', encoding='utf-8') as f:
    caisse_barcodes = json.load(f)

# DEFINITION OF DUPLICATE GROUPS IN TRACKSUITS:
# master_id: product ID to keep and enrich
# trash_ids: duplicate product IDs to delete/trash
# merged_skus: all SKUs representing this product in caisse
# desired_title: clean human-readable title
# desired_price: price in MAD

MERGE_PLANS = [
    # 1. Lacoste Diamond Taffeta Tracksuit Navy
    {
        'master_id': 12374,
        'trash_ids': [12376, 11246, 11242, 11238],
        'base_sku': 'WH2574 IN 525',
        'merged_skus': ['WH2574 IN 525', 'WH2574 IN 525 4M', 'WH2574 IN 525 3S', 'WH2574 IN 525 5L', 'WH2574'],
        'title': "Lacoste Lightweight Diamond Taffeta Tracksuit Navy | WH2574 IN 525",
        'price': '1300',
        'donor_images_from': [12374, 11246, 11238]
    },
    # 2. Lacoste Logo Sport Tracksuit Men (WH8987 00 C5L)
    {
        'master_id': 11277,
        'trash_ids': [11282],
        'base_sku': 'WH8987 00 C5L',
        'merged_skus': ['WH8987 00 C5L', 'WH8987 00 C5L 3S'],
        'title': 'Lacoste Logo Sport Tracksuit Men | WH8987 00 C5L',
        'price': '1300',
        'donor_images_from': [11277, 11282]
    },
    # 3. adidas Essentials 3-Stripes Tiberio Junior Tracksuit (IY1795)
    {
        'master_id': 11097,
        'trash_ids': [11099],
        'base_sku': 'IY1795',
        'merged_skus': ['IY1795', 'IY1795 M NINO', 'IY1795 S KIDS'],
        'title': 'adidas Essentials 3-Stripes Tiberio Junior Tracksuit | IY1795',
        'price': '350',
        'donor_images_from': [11097, 11099]
    },
    # 4. Nike Tech Fleece Full-Zip Reflective Grade-School (IM9154-355)
    {
        'master_id': 11083,
        'trash_ids': [11082],
        'base_sku': 'IM9154-355',
        'merged_skus': ['IM9154-355', 'IM9154-355 S KIDS'],
        'title': 'Nike Tech Fleece Full-Zip Reflective Hoodie Grade-School | IM9154-355',
        'price': '1000',
        'donor_images_from': [11083, 11082]
    },
    # 5. Nike Club BB Neo Varsity Hoody Sequoia (HV0854-355)
    {
        'master_id': 11046,
        'trash_ids': [11047],
        'base_sku': 'HV0854-355',
        'merged_skus': ['HV0854-355', 'HV0854-3555'],
        'title': "Nike Club BB Neo Varsity Hoody - Men's - Sequoia | HV0854-355",
        'price': '1000',
        'donor_images_from': [11046, 11047]
    },
    # 6. UA Icon Fleece Men's Sleeveless Hoodie (1387372 0348)
    {
        'master_id': 10871,
        'trash_ids': [10883],
        'base_sku': '1387372 0348',
        'merged_skus': ['1387372 0348', '1387372 AVY 348 XLBY'],
        'title': "UA Icon Fleece Men's Sleeveless Hoodie | Under Armour | 1387372 0348",
        'price': '1000',
        'donor_images_from': [10871, 10883]
    },
    # 7. Under Armour Running Outrun The Storm - Gris (1376794 AVY 025)
    {
        'master_id': 10873,
        'trash_ids': [10872],
        'base_sku': '1376794 AVY 025',
        'merged_skus': ['1376794 AVY 025', '137694 AVY 025'],
        'title': 'Veste de survêtement Under Armour Running Outrun The Storm - Gris | 1376794 AVY 025',
        'price': '1450',
        'donor_images_from': [10873, 10872]
    },
    # 8. Under Armour Sportswear Tracksuit (6004967-035)
    {
        'master_id': 10464,
        'trash_ids': [10461],
        'base_sku': '6004967-035-MD',
        'merged_skus': ['6004967-035-MD', '6004967-035-'],
        'title': 'Under Armour Sportswear Tracksuit | 6004967-035',
        'price': '1300',
        'donor_images_from': [10464, 10461]
    },
    # 9. Under Armour Sportswear Tracksuit (6005897 001)
    {
        'master_id': 10470,
        'trash_ids': [10467],
        'base_sku': '6005897 AVY 001',
        'merged_skus': ['6005897 AVY 001', '6005897 001'],
        'title': 'Under Armour Sportswear Tracksuit | 6005897 001',
        'price': '1450',
        'donor_images_from': [10470, 10467]
    },
    # 10. ASICS Sport Full Zip Tracksuit Piedmont Grey (2031F251)
    {
        'master_id': 10895,
        'trash_ids': [842, 10898],
        'base_sku': '2031F251',
        'merged_skus': ['2031F251', '2031F251 020', '2031F251 020 XL k'],
        'title': 'ASICS Sport Full Zip Tracksuit Piedmont Grey Heather | 2031F251',
        'price': '1000',
        'donor_images_from': [10895, 842, 10898]
    }
]

print("=" * 80)
print("  EXECUTING TRACKSUIT DUPLICATE CLEANUP & MERGE")
print("=" * 80)

for plan in MERGE_PLANS:
    mid = plan['master_id']
    tids = plan['trash_ids']
    merged_skus = plan['merged_skus']
    title = plan['title']
    price = plan['price']
    
    print(f"\n[*] Processing Master ID #{mid} ({title[:40]})...")
    
    # 1. Gather all in-stock sizes and barcodes from caisse
    all_instock_sizes = set()
    all_bcs = set()
    for s in merged_skus:
        s_up = s.upper()
        s_norm = s_up.replace(' ', '').replace('-', '')
        stk_entry = caisse_stock.get(s_up) or caisse_stock.get(s_norm) or {}
        for sz, q in stk_entry.get('sizes', {}).items():
            if float(q) > 0 and sz != "Unique":
                all_instock_sizes.add(sz)
        
        map_entry = caisse_sku_map.get(s_up) or caisse_sku_map.get(s_norm) or {}
        for sz, sz_data in map_entry.get('sizes', {}).items():
            if float(sz_data.get('stock', 0)) > 0:
                all_instock_sizes.add(sz)
                if sz_data.get('barcode'):
                    all_bcs.add(sz_data['barcode'])
        
        if s_up in caisse_barcodes:
            all_bcs.update(caisse_barcodes[s_up])
        if s_norm in caisse_barcodes:
            all_bcs.update(caisse_barcodes[s_norm])

    # Sort sizes nicely
    order_map = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5, "XXL": 6, "2XL": 6, "3XL": 7, "3S": 8, "4M": 9, "5L": 10, "TU": 999}
    sorted_sizes = sorted(list(all_instock_sizes), key=lambda x: order_map.get(x.upper(), 50))
    if not sorted_sizes:
        sorted_sizes = ["TU"]

    # 2. Gather unique photos from master and donors
    donor_images = []
    seen_img_urls = set()
    for pid in plan.get('donor_images_from', [mid]):
        r_d = requests.get(f"{WEB_API_URL}/products/{pid}", auth=AUTH, timeout=15)
        if r_d.ok:
            p_data = r_d.json()
            for img in p_data.get('images', []):
                src = img.get('src')
                if src and src not in seen_img_urls:
                    seen_img_urls.add(src)
                    donor_images.append({'id': img['id'], 'src': src})

    print(f"    Sizes: {sorted_sizes} | Barcodes: {list(all_bcs)} | Images: {len(donor_images)}")

    # 3. Update Master Product
    payload = {
        "name": title,
        "regular_price": price,
        "sku": plan['base_sku'],
        "status": "publish",
        "stock_status": "instock",
        "images": donor_images,
        "attributes": [
            {
                "name": "Taille",
                "visible": True,
                "options": sorted_sizes
            }
        ],
        "meta_data": [
            {"key": "_merged_skus", "value": ",".join(merged_skus)},
            {"key": "_gestcaisse_all_skus", "value": ",".join(merged_skus)},
            {"key": "_gestcaisse_barcodes", "value": ",".join(list(all_bcs))},
            {"key": "_barcode", "value": list(all_bcs)[0] if all_bcs else ''}
        ]
    }

    up_r = requests.put(f"{WEB_API_URL}/products/{mid}", auth=AUTH, json=payload, timeout=20)
    if up_r.ok:
        print(f"    ✅ Master #{mid} successfully updated!")
    else:
        print(f"    ❌ Master #{mid} update failed: {up_r.text[:80]}")

    # 4. Trash duplicate products
    for tid in tids:
        del_r = requests.delete(f"{WEB_API_URL}/products/{tid}", auth=AUTH, params={'force': True}, timeout=20)
        if del_r.ok:
            print(f"    🗑️ Deleted duplicate #{tid} (Status: {del_r.status_code})")
        else:
            print(f"    ⚠️ Failed to delete duplicate #{tid}: {del_r.text[:80]}")

print("\n" + "=" * 80)
print("  ALL TRACKSUIT DUPLICATES CLEANED AND MERGED!")
print("=" * 80)
