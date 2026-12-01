import sys, requests, re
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
    {"pid": 2979, "sku": "S415-0001", "q": "Michael Kors Cooper pebbled leather flight bag studio", "name": "Michael Kors Cooper Pebbled Leather Flight Bag | S415-0001"},
    {"pid": 2980, "sku": "S170-0002", "q": "Michael Kors Cooper logo flight bag black studio", "name": "Michael Kors Cooper Logo Flight Bag | S170-0002"}
]

for t in targets:
    pid = t["pid"]
    sku = t["sku"]
    q = t["q"]
    r = requests.post("https://google.serper.dev/images", headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}, json={"q": q, "num": 8})
    new_media = []
    if r.ok:
        for item in r.json().get("images", []):
            u = item.get("imageUrl", "")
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
                    fn = f"{sku}_clean_{len(new_media)+1}.jpg"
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
            "name": t["name"],
            "images": new_media
        })
        print(f"  🎉 Updated Product #{pid} with {len(new_media)} clean studio images!")
