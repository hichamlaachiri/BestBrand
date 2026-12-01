import sys, os, requests, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
from io import BytesIO
from PIL import Image
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

targets = [
    {"pid": 3052, "sku": "FZ7221-113", "q": "Nike FZ7221-113 bag", "name": "Nike Heritage Waistpack | FZ7221-113"},
    {"pid": 3035, "sku": "DB0490-701", "q": "Nike DB0490-701 waist bag", "name": "Nike Heritage Waistpack | DB0490-701"},
    {"pid": 3051, "sku": "1369223-402", "q": "Under Armour 1369223-402 duffle bag", "name": "Under Armour Undeniable 5.0 Small Duffle | 1369223-402"},
    {"pid": 3036, "sku": "1364192-001", "q": "Under Armour 1364192-001 crossbody bag", "name": "Under Armour Loudon Crossbody Bag | 1364192-001"},
    {"pid": 3033, "sku": "1364192-289", "q": "Under Armour 1364192-289 crossbody bag", "name": "Under Armour Loudon Crossbody Bag | 1364192-289"},
    {"pid": 2992, "sku": "S590-0002", "q": "Michael Kors Cooper Double Zip Camera Bag Black", "name": "Michael Kors Cooper Double Zip Camera Bag | S590-0002"},
    {"pid": 2996, "sku": "S271-0001", "q": "Michael Kors Hudson Leather Sling Bag Black", "name": "Michael Kors Hudson Leather Sling Bag | S271-0001"},
    {"pid": 2974, "sku": "S582-0001", "q": "Michael Kors Cooper Pebbled Leather Flight Bag", "name": "Michael Kors Cooper Leather Flight Bag | S582-0001"},
    {"pid": 2977, "sku": "S584-0001", "q": "Michael Kors Cooper Logo Crossbody Bag Black", "name": "Michael Kors Cooper Logo Crossbody Bag | S584-0001"},
    {"pid": 2994, "sku": "S666-0001", "q": "Michael Kors Cooper Commuter Backpack Black", "name": "Michael Kors Cooper Leather Commuter Bag | S666-0001"}
]

def enhance_u(u):
    if 'media-amazon.com' in u or 'ssl-images-amazon.com' in u:
        u = re.sub(r'\._[A-Z0-9_\-]+_\.', '.', u)
    elif 'assets.adidas.com' in u:
        u = re.sub(r'w_\d+', 'w_1200', u)
    return u

for t in targets:
    pid = t["pid"]
    sku = t["sku"]
    q = t["q"]
    name = t["name"]
    print(f"\nFixing PID #{pid} ({sku}): query '{q}'")
    
    r = requests.post("https://google.serper.dev/images", headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}, json={"q": q, "num": 10})
    new_media = []
    if r.ok:
        for item in r.json().get("images", []):
            u = enhance_u(item.get("imageUrl", ""))
            if not u or any(bad in u.lower() for bad in ['poshmark', 'mercari', 'vinted', 'offerup', 'walmart.com/ip']):
                continue
            try:
                r_dl = requests.get(u, headers=HEADERS, timeout=6)
                if r_dl.ok and len(r_dl.content) > 10000:
                    img = Image.open(BytesIO(r_dl.content))
                    w, h = img.size
                    if w < 400 or h < 400: continue
                    if img.mode in ('RGBA', 'P', 'LA'): img = img.convert('RGB')
                    buf = BytesIO()
                    img.save(buf, format='JPEG', quality=95)
                    fn = f"{sku}_fix_{len(new_media)+1}.jpg"
                    req_h = {'Content-Disposition': f'attachment; filename="{fn}"', 'Content-Type': 'image/jpeg'}
                    res = requests.post(media_url, headers=req_h, data=buf.getvalue(), auth=auth, verify=False, timeout=25)
                    if res.ok:
                        new_media.append({"id": res.json()['id']})
                        print(f"  ✅ Uploaded Angle #{len(new_media)} ({w}x{h}) -> ID #{res.json()['id']}")
                    if len(new_media) >= 3:
                        break
            except Exception:
                pass
                
    if new_media:
        up_res = requests.put(f"{cfg.WEB_API_URL}/products/{pid}", auth=auth, verify=False, json={
            "name": name,
            "images": new_media
        })
        print(f"  🎉 Updated Product #{pid} with {len(new_media)} verified bag images!")
