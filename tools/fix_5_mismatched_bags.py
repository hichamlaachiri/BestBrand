import sys, os, requests, re, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
from PIL import Image
import numpy as np
from io import BytesIO
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"}

def download_img(url):
    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.ok and len(r.content) > 3000:
            return Image.open(BytesIO(r.content)).convert('RGB')
    except Exception as e:
        print(f"Error downloading {url}: {e}")
    return None

def center_crop_bag(im, target_size=1200):
    arr = np.array(im)
    h, w, _ = arr.shape
    corner_bg = arr[0, 0].astype(int)
    diff = np.abs(arr.astype(int) - corner_bg).max(axis=2)
    mask = diff > 20
    
    rows = np.any(mask, axis=1)
    cols = np.any(mask, axis=0)
    if not np.any(rows) or not np.any(cols):
        return im.resize((target_size, target_size), Image.Resampling.LANCZOS)
    
    ymin, ymax = np.where(rows)[0][[0, -1]]
    xmin, xmax = np.where(cols)[0][[0, -1]]
    
    pad = 12
    ymin = max(0, ymin - pad)
    ymax = min(h, ymax + pad)
    xmin = max(0, xmin - pad)
    xmax = min(w, xmax + pad)
    
    obj = im.crop((xmin, ymin, xmax, ymax))
    ow, oh = obj.size
    
    max_side = int(target_size * 0.84)
    scale = min(max_side / ow, max_side / oh)
    nw, nh = int(ow * scale), int(oh * scale)
    obj_resized = obj.resize((nw, nh), Image.Resampling.LANCZOS)
    
    bg_tuple = tuple(int(c) for c in corner_bg)
    canvas = Image.new('RGB', (target_size, target_size), bg_tuple)
    px = (target_size - nw) // 2
    py = (target_size - nh) // 2
    canvas.paste(obj_resized, (px, py))
    return canvas

def upload_pillow_img(im, filename):
    buf = BytesIO()
    im.save(buf, format='JPEG', quality=93)
    data = buf.getvalue()
    try:
        req_headers = {
            'Content-Disposition': f'attachment; filename="{filename}"',
            'Content-Type': 'image/jpeg'
        }
        res = requests.post(media_url, headers=req_headers, data=data, auth=auth, verify=False, timeout=25)
        if res.ok:
            return res.json().get('id')
        else:
            print(f"Failed upload {filename}: {res.status_code} {res.text[:100]}")
    except Exception as e:
        print(f"Error upload {filename}: {e}")
    return None

FIXES = [
    {
        "id": 2993,
        "sku": "MMAB00171-FA21004S",
        "name": "Antony Morato Messenger Crossbody Bag",
        "images": [
            "https://cdn.antonymorato.com.filoblu.com/rx/ofmt_webp/media/catalog/product/m/e/messengerinecopellecontaschiniportacellulare_borse_antonymorato_mmab00171-fa210045-9000_01.jpg",
            "https://cdn.antonymorato.com.filoblu.com/rx/ofmt_webp/media/catalog/product/m/e/messengerinecopellecontaschiniportacellulare_borse_antonymorato_mmab00171-fa210045-9000_02.jpg",
            "https://cdn.antonymorato.com.filoblu.com/rx/ofmt_webp/media/catalog/product/m/e/messengerinecopellecontaschiniportacellulare_borse_antonymorato_mmab00171-fa210045-9000_03.jpg"
        ]
    },
    {
        "id": 3018,
        "sku": "1364190-390",
        "name": "Under Armour UA Flex Waist Bag Marine OD Green",
        "images": [
            "https://e-carpediem.gr/wp-content/uploads/17000_54226_1364190-390-1-1000x1000-1.jpg",
            "https://i.ebayimg.com/images/g/smkAAOSwSZNnl8ZT/s-l1200.png",
            "https://underarmour.scene7.com/is/image/Underarmour/1364190-002_SLF_SL?rp=standard-0pad|grid&qlt=85&bgc=f0f0f0&wid=800&hei=800"
        ]
    },
    {
        "id": 3019,
        "sku": "1364190-840",
        "name": "Under Armour UA Flex Waist Bag Earthen Orange",
        "images": [
            "https://epicsports.cachefly.net/variants/182537/126779/500/under-armour-flex-waist-bag-1364190.jpg",
            "https://i.ebayimg.com/images/g/l24AAOSwuuNmfafX/s-l1200.png",
            "https://epicsports.cachefly.net/variants/182537/126934/500/under-armour-flex-waist-bag-1364190.jpg"
        ]
    },
    {
        "id": 3066,
        "sku": "Fz7221-440",
        "name": "Nike Heritage Waistpack Glacier Blue",
        "images": [
            "https://i.ebayimg.com/images/g/CjMAAOSwWLRnLbTU/s-l1200.jpg",
            "https://i.ebayimg.com/images/g/TOoAAOSwm91nLbTQ/s-l1200.jpg",
            "https://i.ebayimg.com/images/g/4F8AAOSwcxFoCV2L/s-l1200.png"
        ]
    },
    {
        "id": 3058,
        "sku": "137338957641",
        "name": "Calvin Klein Jeans EO Mono Soft Reporter Crossover Bag",
        "images": [
            "https://i.ebayimg.com/images/g/wRkAAOSwxq5mcEdg/s-l1200.jpg",
            "https://i.ebayimg.com/images/g/qiAAAOSw6odmcEdh/s-l1200.jpg",
            "https://images.modeherz.de/item/images/389625/full/Calvin-Klein-Umhaengetasche-CKJ-Mono-Logo-Reporter-18-Black-389625.jpg"
        ]
    }
]

for item in FIXES:
    pid = item['id']
    name = f"{item['name']} | {item['sku']}"
    print(f"\n🚀 Processing ID #{pid}: {name}")
    
    media_ids = []
    for idx, u in enumerate(item['images']):
        im = download_img(u)
        if im:
            centered = center_crop_bag(im)
            mid = upload_pillow_img(centered, f"{item['sku']}_fixed_{idx+1}.jpg")
            if mid:
                media_ids.append({'id': mid})
                print(f"  ✅ Uploaded image {idx+1} -> Media #{mid}")
                
    if media_ids:
        payload = {
            "name": name,
            "images": media_ids
        }
        r = requests.put(f"{wc_url}/products/{pid}", json=payload, auth=auth, verify=False, timeout=20)
        if r.ok:
            print(f"✨ Successfully updated Product #{pid} with {len(media_ids)} centered images!")
        else:
            print(f"❌ Failed to update Product #{pid}: {r.status_code} {r.text[:100]}")
    else:
        print(f"⚠️ No media uploaded for Product #{pid}")

print("\nDone fixing all 5 mismatched bags!")
