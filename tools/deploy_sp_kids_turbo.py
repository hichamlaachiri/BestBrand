import os, sys, time, json, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

import urllib3
urllib3.disable_warnings()
import requests
from concurrent.futures import ThreadPoolExecutor
import backend.config as cfg

t0 = time.time()

# 1. Models to deploy from SP KIDS
MODELS = [
    {
        "parent_sku": "3027109-703",
        "search_query": "3027109-703 Under Armour Kids Pre School Surge 4 shoes",
        "sizes": ["27,5", "29,5", "33,5"],
        "price": "300",
        "articles": [
            {"code": "AR0001697", "size": "27,5", "barcode": "9992026181255"},
            {"code": "AR0001631", "size": "29,5", "barcode": "9992026160012"},
            {"code": "AR0001694", "size": "33,5", "barcode": "9992026175911"}
        ]
    },
    {
        "parent_sku": "3027104-013",
        "search_query": "3027104-013 Under Armour Surge 4 AC Kids Mod Grey shoes",
        "sizes": ["27,5"],
        "price": "300",
        "articles": [
            {"code": "AR0001668", "size": "27,5", "barcode": "9992026132049"}
        ]
    },
    {
        "parent_sku": "HP8961",
        "search_query": "HP8961 Adidas Breaknet 2.0 Kids Black White shoes",
        "sizes": ["35"],
        "price": "250",
        "articles": [
            {"code": "AR0000517", "size": "35", "barcode": "4066749442118"}
        ]
    },
    {
        "parent_sku": "IF1734",
        "search_query": "IF1734 Adidas Tensaur Hook & Loop Kids Navy shoes",
        "sizes": ["26"],
        "price": "250",
        "articles": [
            {"code": "AR0000832", "size": "26", "barcode": "4067888179361"}
        ]
    },
    {
        "parent_sku": "JI0910",
        "search_query": "JI0910 Adidas Little Kids Vin Casual Slip-on Water shoes",
        "sizes": ["27"],
        "price": "250",
        "articles": [
            {"code": "AR0001554", "size": "27", "barcode": "4067904516798"}
        ]
    },
    {
        "parent_sku": "HP5842",
        "search_query": "HP5842 Adidas Runfalcon 3.0 K Kids Running shoes Black",
        "sizes": ["31"],
        "price": "230",
        "articles": [
            {"code": "AR0001864", "size": "31", "barcode": "4066749913922"}
        ]
    }
]

print(f"[*] Starting Turbo Parallel Scraping for {len(MODELS)} models...")

def fetch_product_meta(model):
    sku = model["parent_sku"]
    query = model["search_query"]
    
    # 1. Fetch official title from Google Serper
    title = query
    try:
        url_text = "https://google.serper.dev/search"
        headers = {"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}
        r_text = requests.post(url_text, headers=headers, json={"q": query, "num": 3}, timeout=8)
        if r_text.ok:
            data = r_text.json()
            organic = data.get("organic", [])
            if organic:
                raw_title = organic[0].get("title", "")
                # Clean title
                clean_title = re.sub(r'\s*[-|–]\s*(Amazon|eBay|JD Sports|Foot Locker|Zalando|ASOS|Under Armour|Adidas).*$', '', raw_title, flags=re.I).strip()
                if clean_title:
                    title = clean_title
    except Exception as e:
        print(f"Error fetching text for {sku}: {e}")
        
    # 2. Fetch images from Google Serper Images
    images = []
    try:
        url_img = "https://google.serper.dev/images"
        headers = {"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}
        r_img = requests.post(url_img, headers=headers, json={"q": f"{sku} shoes official white background", "num": 5}, timeout=8)
        if r_img.ok:
            img_data = r_img.json().get("images", [])
            for im in img_data:
                src = im.get("imageUrl")
                if src and src.startswith("http") and not src.endswith(".svg"):
                    images.append({"src": src})
                if len(images) >= 3:
                    break
    except Exception as e:
        print(f"Error fetching images for {sku}: {e}")

    # Fallback image search if none found
    if not images:
        try:
            r_img2 = requests.post("https://google.serper.dev/images", headers=headers, json={"q": query, "num": 4}, timeout=8)
            if r_img2.ok:
                for im in r_img2.json().get("images", []):
                    src = im.get("imageUrl")
                    if src and src.startswith("http"):
                        images.append({"src": src})
                    if len(images) >= 2:
                        break
        except:
            pass

    return {
        "model": model,
        "title": title,
        "images": images
    }

# Execute parallel scraping
with ThreadPoolExecutor(max_workers=6) as executor:
    results = list(executor.map(fetch_product_meta, MODELS))

t1 = time.time()
print(f"[+] Scraping completed in {t1 - t0:.2f} seconds!")

# 2. Prepare WooCommerce Batch Payload
auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
create_payload = []

for r in results:
    m = r["model"]
    sku = m["parent_sku"]
    title = r["title"]
    # Ensure title contains SKU if not already present
    if sku not in title:
        title = f"{title} | {sku}"
        
    sizes = m["sizes"]
    price = m["price"]
    images = r["images"]
    
    barcodes_str = ", ".join([f"{a['size']}: {a['barcode']}" for a in m["articles"]])
    
    prod_data = {
        "name": title,
        "type": "simple",
        "regular_price": str(price),
        "sku": sku,
        "status": "publish",
        "manage_stock": True,
        "stock_quantity": len(m["articles"]),
        "stock_status": "instock",
        "categories": [
            {"id": 28, "name": "Kids Shoes"}
        ],
        "attributes": [
            {
                "id": 0,
                "name": "Taille",
                "position": 0,
                "visible": True,
                "variation": False,
                "options": sizes
            }
        ],
        "images": images,
        "meta_data": [
            {"key": "_caisse_model", "value": sku},
            {"key": "_caisse_family", "value": "SP KIDS"},
            {"key": "_caisse_barcodes", "value": barcodes_str}
        ]
    }
    create_payload.append(prod_data)
    print(f"Prepared: {sku} -> {title} (Sizes: {sizes}, Price: {price} MAD, Images: {len(images)})")

# 3. Batch Create via WooCommerce API
print("\n[*] Sending Batch Create Request to WooCommerce...")
batch_url = f"{cfg.WEB_API_URL}/products/batch"
t2 = time.time()
res = requests.post(batch_url, auth=auth, verify=False, json={"create": create_payload}, timeout=30)
t3 = time.time()

if res.ok:
    data = res.json()
    created = data.get("create", [])
    print(f"[+] Batch successfully created {len(created)} products in {t3 - t2:.2f} seconds!")
    for p in created:
        print(f"  -> ID #{p.get('id')} | SKU: {p.get('sku')} | Title: {p.get('name')}")
else:
    print(f"[-] Batch failed with code {res.status_code}: {res.text}")

print(f"\n[DONE] Total Pipeline Execution Time: {time.time() - t0:.2f} seconds!")
