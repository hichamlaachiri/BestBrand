import requests, os, sys, re, time
from io import BytesIO
from PIL import Image

PROJECT_DIR = os.getcwd()
sys.path.insert(0, PROJECT_DIR)
import backend.config as cfg
from tools.deploy_all_families_and_export_reports import place_on_studio_canvas, upload_image_to_wp

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL
SERPAPI_KEY = getattr(cfg, 'SERPAPI_API_KEY', '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685')

items = [
    {'sku': 'TSHRT 0', 'q': 'Under Armour Mens HeatGear Short Sleeve T-Shirt Black', 'cat_id': 22, 'price': '250'},
    {'sku': 'TSHRT 3', 'q': 'Lacoste Mens Classic Fit Pique Polo Shirt White', 'cat_id': 22, 'price': '380'}
]

for it in items:
    sku = it['sku']
    q = it['q']
    cat_id = it['cat_id']
    price = it['price']
    url = f"https://serpapi.com/search.json?engine=google_images&q={requests.utils.quote(q)}&num=10&api_key={SERPAPI_KEY}"
    r = requests.get(url, timeout=15)
    imgs = r.json().get('images_results', [])
    for im in imgs:
        orig = im.get('original', '')
        if not orig:
            continue
        try:
            ir = requests.get(orig, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
            if ir.ok and len(ir.content) > 3000:
                pimg = Image.open(BytesIO(ir.content)).convert('RGB')
                canvas = place_on_studio_canvas(pimg, target_size=1200)
                out = BytesIO()
                canvas.save(out, format='JPEG', quality=92)
                title = im.get('title', sku)
                clean_title = re.sub(r'\s+', ' ', title).strip()
                clean_title = f"{clean_title} | {sku}"
                mid, murl = upload_image_to_wp(out.getvalue(), f"{sku.replace(' ', '_')}_{int(time.time())}.jpg", clean_title)
                if mid:
                    prod_payload = {
                        'name': clean_title,
                        'type': 'simple',
                        'status': 'publish',
                        'regular_price': price,
                        'sku': sku,
                        'categories': [{'id': cat_id}],
                        'images': [{'id': mid, 'src': murl}],
                        'attributes': [{'name': 'Taille', 'visible': True, 'options': ['TU']}],
                        'meta_data': [{'key': '_is_new_arrival', 'value': 'yes'}]
                    }
                    cr = requests.post(f"{WC_URL}/products", auth=AUTH, json=prod_payload, verify=False, timeout=25)
                    print(f"Successfully created and published {sku}: {cr.status_code}")
                    break
        except Exception as e:
            continue

