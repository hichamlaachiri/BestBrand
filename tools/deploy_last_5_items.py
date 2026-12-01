import os, sys, re, json, time, requests
from io import BytesIO
from pathlib import Path
from PIL import Image
import numpy as np
import urllib3
urllib3.disable_warnings()

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import backend.config as cfg
from tools.publish_and_deploy_all_instock import (
    AUTH, WC_URL, MEDIA_URL, FAMILIES_INFO, norm_sku, sort_size,
    clean_product_image, upload_image_to_wp, search_serpapi
)

LAST_5 = [
    {
        'canon': 'CAPOCHA UNDER 1',
        'query': 'Under Armour Mens Rival Fleece Hoodie Black packshot',
        'fallback': 'Under Armour 1357092-001 Rival Fleece Hoodie Black',
        'title': 'Under Armour Rival Fleece Mens Hoodie Black | CAPOCHA UNDER 1',
        'fam': '02_CAPOTCHA (Hoodies)',
        'price': 850,
        'barcode': '9992026152515'
    },
    {
        'canon': '3026998_104',
        'query': 'Under Armour Charged Surge 4 White 3026998-104 shoe',
        'fallback': 'Under Armour Charged Surge 4 White',
        'title': 'Under Armour Charged Surge 4 Running Shoes White | 3026998_104',
        'fam': '08_SPERDINA (Sneakers)',
        'price': 650,
        'barcode': '9992026002546'
    },
    {
        'canon': '6005280_035',
        'query': 'Under Armour Charged Pursuit 3 Mod Grey White 3024878-101',
        'fallback': 'Under Armour Charged Pursuit 3 Grey Mens Shoes',
        'title': 'Under Armour Charged Pursuit 3 Shoes Grey | 6005280_035',
        'fam': '08_SPERDINA (Sneakers)',
        'price': 1000,
        'barcode': '9992026003721'
    },
    {
        'canon': 'DM0032_030',
        'query': 'Nike Air Max Terrascape 97 DM0032-030 studio packshot',
        'fallback': 'Nike DM0032-030 sneaker white',
        'title': 'Nike Air Max Terrascape 97 Shoes Black White | DM0032_030',
        'fam': '08_SPERDINA (Sneakers)',
        'price': 1200,
        'barcode': '9992026142743'
    },
    {
        'canon': 'TSHRT 1',
        'query': 'Under Armour HeatGear Compression Short Sleeve Black 1361518-001',
        'fallback': 'Under Armour HeatGear Mens Compression T-Shirt Black',
        'title': 'Under Armour HeatGear Mens Compression T-Shirt Black | TSHRT 1',
        'fam': '11_TSHRT (T-Shirts)',
        'price': 320,
        'barcode': '9992026131835'
    }
]

with open('frontend/public/caisse_stock.json', 'r', encoding='utf-8') as f:
    caisse_stock = json.load(f)

new_arrivals_file = 'frontend/public/new_arrivals.json'
new_arrivals = {}
if os.path.exists(new_arrivals_file):
    with open(new_arrivals_file, 'r', encoding='utf-8') as f:
        new_arrivals = json.load(f)

for item in LAST_5:
    canon = item['canon']
    query = item['query']
    fam_name = item['fam']
    fam_conf = FAMILIES_INFO.get(fam_name, {'cat_id': 19})
    cat_id = fam_conf['cat_id']
    price = item['price']
    barcode = item['barcode']
    title = item['title']

    print(f"\n[*] Processing {canon} -> {query}...")
    img_url, img_title = search_serpapi(query)
    if not img_url and 'fallback' in item:
        print(f"    ⚠️ Trying fallback query: {item['fallback']}")
        img_url, img_title = search_serpapi(item['fallback'])

    if not img_url:
        print(f"    ❌ No image found for {canon}")
        continue

    # Download image with robust headers
    try:
        r = requests.get(img_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}, timeout=20)
        if not r.ok or len(r.content) < 2000:
            print(f"    ⚠️ Failed downloading {img_url[:40]}, trying fallback image search...")
            if 'fallback' in item:
                img_url2, _ = search_serpapi(item['fallback'])
                if img_url2:
                    r = requests.get(img_url2, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        img_bytes = clean_product_image(r.content, target_size=1200)
    except Exception as e:
        print(f"    ❌ Image download/clean error: {e}")
        continue

    fname = f"{canon.replace(' ', '_').replace('/', '_')}_{int(time.time())}.jpg"
    mid, murl = upload_image_to_wp(img_bytes, fname, title)
    if not mid:
        print(f"    ❌ Failed WP upload for {canon}")
        continue

    st_entry = caisse_stock.get(canon) or caisse_stock.get(norm_sku(canon))
    sizes_dict = st_entry['sizes'] if st_entry else {}
    in_stock_sizes = [sz for sz, q in sizes_dict.items() if float(q) >= 1.0 and sz != "Unique"]
    sorted_sizes = sorted(in_stock_sizes, key=sort_size)
    if not sorted_sizes:
        sorted_sizes = ["TU"]

    prod_payload = {
        "name": title,
        "type": "simple",
        "status": "publish",
        "regular_price": str(int(price)),
        "sku": canon,
        "categories": [{"id": cat_id}],
        "images": [{"id": mid, "src": murl}],
        "attributes": [
            {
                "name": "Taille",
                "visible": True,
                "options": sorted_sizes
            }
        ],
        "meta_data": [
            {"key": "_barcode", "value": barcode},
            {"key": "_gestcaisse_barcode", "value": barcode},
            {"key": "_is_new_arrival", "value": "yes"}
        ]
    }

    cr_r = requests.post(f"{WC_URL}/products", auth=AUTH, json=prod_payload, verify=False, timeout=30)
    if cr_r.status_code in [200, 201]:
        created = cr_r.json()
        pid = created['id']
        print(f"    🎉 [PUBLISHED] #{pid} : {title} ({canon}) | Sizes: {sorted_sizes} | Price: {price} MAD")
        new_arrivals[str(pid)] = {
            "id": pid,
            "sku": canon,
            "name": title,
            "date_published": time.strftime("%Y-%m-%d %H:%M")
        }
        new_arrivals[norm_sku(canon)] = True
        new_arrivals[canon] = True
    else:
        print(f"    ❌ Failed WC create: {cr_r.text[:80]}")

with open(new_arrivals_file, 'w', encoding='utf-8') as f:
    json.dump(new_arrivals, f, indent=2, ensure_ascii=False)

print("\nDone publishing last 5!")
