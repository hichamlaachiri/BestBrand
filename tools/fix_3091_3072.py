import sys, requests, re
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
from io import BytesIO
from PIL import Image
import numpy as np
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f"{wp_base}/media"

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

def center_bag_image(img):
    img_rgb = img.convert('RGB')
    arr = np.array(img_rgb)
    corner_colors = [arr[5, 5], arr[5, -6], arr[-6, 5], arr[-6, -6]]
    bg = np.median(corner_colors, axis=0).astype(int)
    diff = np.abs(arr.astype(int) - bg).sum(axis=2)
    mask = diff > 22
    y_indices, x_indices = np.where(mask)
    if len(y_indices) < 100: return img_rgb
    ymin, ymax = y_indices.min(), y_indices.max()
    xmin, xmax = x_indices.min(), x_indices.max()
    cropped = img_rgb.crop((max(0, xmin-2), max(0, ymin-2), min(img.width, xmax+2), min(img.height, ymax+2)))
    w, h = cropped.size
    target_dim = max(w, h)
    padding = int(target_dim * 0.08)
    canvas_size = target_dim + (padding * 2)
    canvas = Image.new('RGB', (canvas_size, canvas_size), tuple(bg))
    canvas.paste(cropped, ((canvas_size - w) // 2, (canvas_size - h) // 2))
    return canvas.resize((1200, 1200), Image.Resampling.LANCZOS)

fixes = [
    {"pid": 3091, "sku": "37S5LCOC5B", "q": "Michael Kors 37S5LCOC5B Cooper Flight Bag Admiral"},
    {"pid": 3072, "sku": "137338957361", "q": "Tommy Hilfiger Men's Elevated Crossbody Bag Black"}
]

for item in fixes:
    pid = item["pid"]
    sku = item["sku"]
    q = item["q"]
    r = requests.post("https://google.serper.dev/images", headers={"X-API-KEY": cfg.SERPER_API_KEY, "Content-Type": "application/json"}, json={"q": q, "num": 10})
    new_ids = []
    if r.ok:
        for it in r.json().get("images", []):
            u = it.get("imageUrl", "")
            if not u or any(bad in u.lower() for bad in ['poshmark', 'mercari', 'vinted', 'offerup', 'walmart.com/ip']):
                continue
            try:
                r_dl = requests.get(u, headers=HEADERS, timeout=6)
                if r_dl.ok and len(r_dl.content) > 10000:
                    raw_im = Image.open(BytesIO(r_dl.content))
                    centered = center_bag_image(raw_im)
                    buf = BytesIO()
                    centered.save(buf, format='JPEG', quality=95)
                    fn = f"{sku}_centered_fix_{len(new_ids)+1}.jpg"
                    req_h = {'Content-Disposition': f'attachment; filename="{fn}"', 'Content-Type': 'image/jpeg'}
                    res = requests.post(media_url, headers=req_h, data=buf.getvalue(), auth=auth, verify=False, timeout=25)
                    if res.ok:
                        new_ids.append({'id': res.json()['id']})
                        print(f"  Uploaded angle #{len(new_ids)} for #{pid}")
                    if len(new_ids) >= 3:
                        break
            except Exception:
                pass
                
    if len(new_ids) >= 2:
        up = requests.put(f"{cfg.WEB_API_URL}/products/{pid}", auth=auth, verify=False, json={'images': new_ids})
        print(f"Updated product #{pid} ({sku}): {up.status_code}")
