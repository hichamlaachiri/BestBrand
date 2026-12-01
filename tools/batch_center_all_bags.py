import sys, os, time, re, requests
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
from io import BytesIO
from PIL import Image
import numpy as np
from concurrent.futures import ThreadPoolExecutor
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
    
    # Estimate background color from top corners
    corner_colors = [arr[5, 5], arr[5, -6], arr[-6, 5], arr[-6, -6]]
    bg = np.median(corner_colors, axis=0).astype(int)
    
    # Identify non-background pixels
    diff = np.abs(arr.astype(int) - bg).sum(axis=2)
    mask = diff > 22
    y_indices, x_indices = np.where(mask)
    
    if len(y_indices) < 100:
        return img_rgb
        
    ymin, ymax = y_indices.min(), y_indices.max()
    xmin, xmax = x_indices.min(), x_indices.max()
    
    # Add a tiny 2px safety margin to crop
    ymin = max(0, ymin - 2)
    ymax = min(img.height, ymax + 2)
    xmin = max(0, xmin - 2)
    xmax = min(img.width, xmax + 2)
    
    cropped = img_rgb.crop((xmin, ymin, xmax, ymax))
    w, h = cropped.size
    
    target_dim = max(w, h)
    padding = int(target_dim * 0.08) # 8% balanced padding around
    canvas_size = target_dim + (padding * 2)
    
    canvas = Image.new('RGB', (canvas_size, canvas_size), tuple(bg))
    paste_x = (canvas_size - w) // 2
    paste_y = (canvas_size - h) // 2
    canvas.paste(cropped, (paste_x, paste_y))
    
    return canvas.resize((1200, 1200), Image.Resampling.LANCZOS)

def process_product_images(p):
    pid = p['id']
    sku = p.get('sku', '')
    name = p.get('name', '')
    current_images = p.get('images', [])
    
    if not current_images:
        return
        
    new_media_ids = []
    print(f"\nCentering images for Product #{pid} ({sku})...", flush=True)
    
    for idx, img_obj in enumerate(current_images):
        src = img_obj.get('src')
        if not src:
            continue
        try:
            r = requests.get(src, headers=HEADERS, timeout=12)
            if r.ok and len(r.content) > 5000:
                raw_img = Image.open(BytesIO(r.content))
                centered = center_bag_image(raw_img)
                
                buf = BytesIO()
                centered.save(buf, format='JPEG', quality=95)
                
                fn = f"{sku}_centered_{idx+1}.jpg"
                req_h = {'Content-Disposition': f'attachment; filename="{fn}"', 'Content-Type': 'image/jpeg'}
                res = requests.post(media_url, headers=req_h, data=buf.getvalue(), auth=auth, verify=False, timeout=25)
                if res.ok:
                    mid = res.json().get('id')
                    new_media_ids.append({'id': mid})
        except Exception as e:
            print(f"  Error on image {idx+1} for #{pid}: {e}", flush=True)
            
    if len(new_media_ids) == len(current_images):
        up_res = requests.put(f"{cfg.WEB_API_URL}/products/{pid}", auth=auth, verify=False, json={'images': new_media_ids})
        if up_res.ok:
            print(f"🎉 Product #{pid} ({sku}) updated with {len(new_media_ids)} perfectly centered images!", flush=True)
        else:
            print(f"❌ Failed to update product #{pid}: {up_res.text}", flush=True)

# Fetch all bags in category 31
r = requests.get(f"{cfg.WEB_API_URL}/products?category=31&per_page=100", auth=auth, verify=False)
bags = r.json()
print(f"[*] Found {len(bags)} bags to auto-center!", flush=True)

t0 = time.time()
with ThreadPoolExecutor(max_workers=4) as executor:
    list(executor.map(process_product_images, bags))

print(f"\n[ALL DONE] Auto-centered {len(bags)} bags in {time.time() - t0:.2f} seconds!", flush=True)
