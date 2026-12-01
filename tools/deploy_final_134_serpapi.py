import os, sys, re, json, time, html, cv2, requests
from io import BytesIO
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image
import numpy as np
import openpyxl
import urllib3
urllib3.disable_warnings()

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD
from backend.sync.local_reader import get_local_catalog
import qa_backend_service as qa

AUTH = (WP_USER, WP_APP_PASSWORD)
ACTIVE_SERPAPI_KEY = os.getenv('SERPAPI_API_KEY', qa.SERPAPI_KEY)

TARGET_SHEETS = [
    ('19_SEMTA (Belts)', 30, 'belt'),
    ('17_CHORT (Shorts)', 38, 'shorts'),
    ('16_ONSMBL SAYFI (Sets)', 37, 'summer tracksuit set'),
    ('12_PARFUM (Perfumes)', 36, 'perfume'),
    ('01_CHANDAL COMPLI (Tracksuits)', 35, 'tracksuit'),
]

DONE_CATS = {19, 31, 33, 29, 22, 20}

EXACT_MAP = {
    'RC3014 000': ('Lacoste', 'Lacoste Men Engraved Plate Reversible Leather Belt | RC3014 000', 'Lacoste RC3014 belt'),
    '1390394 AVY 539': ('Under Armour', 'Under Armour UA Sportstyle Fleece Shorts | 1390394 AVY 539', 'Under Armour 1390394 539 shorts'),
    '6001566-804': ('Under Armour', 'Under Armour Boys Knit Tracksuit Set | 6001566-804', 'Under Armour 6001566 804'),
    'MT51801-DY2': ('New Balance', 'New Balance Sport Short Sleeve Set | MT51801-DY2', 'New Balance MT51801 DY2'),
    # 12_PARFUM exact mappings from barcodes & SKUs
    '52110 RIO DE JANIRO': ('Zara', 'Zara Rio de Janeiro Eau de Toilette 100ml | 52110 RIO DE JANIRO', 'Zara Rio de Janeiro eau de toilette perfume bottle'),
    '52680 BLUE SPIRIT': ('Zara', 'Zara Blue Spirit Eau de Toilette 100ml | 52680 BLUE SPIRIT', 'Zara Blue Spirit perfume bottle'),
    '552112 SILVER': ('Zara', 'Zara Silver Eau de Toilette 100ml | 552112 SILVER', 'Zara Silver eau de toilette bottle'),
    '5297 HUGO': ('Hugo Boss', 'Hugo Boss Man Eau de Toilette | 5297 HUGO', 'Hugo Boss Man 3614229823776'),
    '6120 HUGO': ('Hugo Boss', 'Hugo Boss The Scent Eau de Toilette | 6120 HUGO', 'Hugo Boss 3616304062490'),
    'JEAN PAUL LES MALES': ('Jean Paul Gaultier', 'Jean Paul Gaultier Le Male Eau de Toilette | JEAN PAUL LES MALES', 'Jean Paul Gaultier Le Male Eau de Toilette bottle'),
    'CK IN2U': ('Calvin Klein', 'Calvin Klein CK IN2U Him Eau de Toilette | CK IN2U', 'Calvin Klein CK IN2U Him bottle'),
    'HR5344': ('Adidas', 'Adidas Essentials Linear Bag | HR5344', 'Adidas HR5344'),
    'NIGHTFALL': ('Nike', 'Nike Nightfall Man Eau de Toilette | NIGHTFALL', 'Nike Nightfall Man Eau de Toilette bottle'),
    'NIKE EDITION': ('Nike', 'Nike Edition Man Eau de Toilette | NIKE EDITION', 'Nike Edition Man Eau de Toilette bottle'),
    'NIKE NIGHTMODE': ('Nike', 'Nike Nightmode Man Eau de Toilette | NIKE NIGHTMODE', 'Nike Nightmode Eau de Toilette bottle'),
    'Nike on fire': ('Nike', 'Nike On Fire Eau de Toilette | Nike on fire', 'Nike On Fire Eau de Toilette bottle'),
    'SUN WOOD': ('Nike', 'Nike Sun Wood Man Eau de Toilette | SUN WOOD', 'Nike Sun Wood Man Eau de Toilette bottle'),
    'TRUQUOISEVIBES': ('Nike', 'Nike Turquoise Vibes Eau de Toilette | TRUQUOISEVIBES', 'Nike Turquoise Vibes Eau de Toilette bottle'),
    'ULTRA BLUE': ('Nike', 'Nike Ultra Blue Man Eau de Toilette | ULTRA BLUE', 'Nike Ultra Blue Man Eau de Toilette bottle'),
    'ULTRA GREEN': ('Nike', 'Nike Ultra Green Man Eau de Toilette | ULTRA GREEN', 'Nike Ultra Green Man Eau de Toilette bottle'),
    '5sin -': ('Balea', 'Balea 5in1 Protection Anti-Transpirant Roll-On 50ml | 5sin -', 'Balea 5in1 Protection Deo Roll-On 4066447365283'),
    'Extra dry': ('Balea', 'Balea Extra Dry Anti-Transpirant Spray 200ml | Extra dry', 'Balea Extra Dry Deo Spray 200ml 4066447410488'),
    'Extra dry -': ('Balea', 'Balea Extra Dry Deo Roll-On 50ml | Extra dry -', 'Balea Extra Dry Deo Roll-On 4066447467611'),
    'In51': ('Balea', 'Balea 5in1 Protection Anti-Transpirant Spray 200ml | In51', 'Balea 5in1 Protection Spray 200ml 4066447410525'),
    'Sesitive -': ('Balea', 'Balea Sensitive Deo Roll-On 50ml | Sesitive -', 'Balea Sensitive Deo Roll-On 4066447365245'),
    'Soft -': ('Balea', 'Balea Soft Flower Deo Roll-On 50ml | Soft -', 'Balea Soft Flower Deo Roll-On 4066447365320'),
    'CARBON BOOST': ('Isana', 'Isana Men Carbon Boost Shower & Deodorant | CARBON BOOST', 'Isana Men Carbon Boost 4068134111548'),
    'Isan energy': ('Isana', 'Isana Men Energy Refresh Shower Gel | Isan energy', 'Isana Men Energy 4068134147097'),
    # Ambiguous Tracksuit codes resolved via barcode / search
    '0V9001': ('Adidas', '', 'Adidas HK7309 tracksuit hoodie'),
    '26N001': ('Adidas', '', 'Adidas JC6501 tracksuit'),
    '3HM001': ('Adidas', '', 'Adidas IR9205 tracksuit'),
    'OF552QJ5MF': ('Michael Kors', 'Michael Kors Embossed Logo Tracksuit Hoodie | OF552QJ5MF', 'Michael Kors OF552QJ5MF'),
    'HS3617': ('Adidas', 'Adidas Tiro 23 Club Training Top Tracksuit | HS3617', 'Adidas HS3617'),
    'MMFL00937': ('Antony Morato', 'Antony Morato Men Jacket Tracksuit | MMFL00937', 'Antony Morato MMFL00937'),
    'A138 AVY 035': ('Under Armour', 'Under Armour Knit Tracksuit Grey | A138 AVY 035', 'Under Armour tracksuit grey men 035'),
}

BAD_TITLE_WORDS = [
    'amazon', 'ebay', 'official store', 'free shipping', 'poshmark', 'mercari',
    'shein', 'aliexpress', 'temu', 'pinterest', 'shutterstock', 'istock',
    'dreamstime', 'upcitemdb', 'barcodelookup', 'tractor', 'diesel', 'distributor',
    'solaronics', 'deporvillage', 'stockx', 'goat', 'kicks crew', 'foot locker'
]

def norm_sku(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

def build_tracksuit_query(sku: str, bc: str):
    if sku in EXACT_MAP:
        b, tit, q = EXACT_MAP[sku]
        return b, q, tit
    for k, v in EXACT_MAP.items():
        if k.upper() == sku.upper():
            return v[0], v[2], v[1]

    # Check if barcode holds Adidas code
    m_bc = re.search(r'\b([A-Z]{2}\d{4})\b', str(bc or '').upper())
    if m_bc:
        return 'Adidas', f'Adidas {m_bc.group(1)}', ''

    clean = re.sub(r'\b(AVY|NXG|XLBY?|MD|SM|CH\s*COMP|XL\s*k|S\s*KIDS|M\s*NINO|S\s*GRI)\b', ' ', sku, flags=re.I)
    clean = re.sub(r'[-_\s]+$', '', clean)
    clean = re.sub(r'\s+', ' ', clean).strip()

    typos = {
        '1387372 0348': '1387372 348',
        '137694 025': '1376794 025',
        'HHV3993': 'HV3993',
        'HV0854-3555': 'HV0854-355',
        'Sh129900IKO': 'SH1299',
        'MI43904': 'MJ43904',
        'MP43904AAR': 'MP43904',
    }
    for bad, good in typos.items():
        if bad.lower() in clean.lower():
            clean = re.sub(re.escape(bad), good, clean, flags=re.I)

    s_up = clean.upper()
    brand = qa.infer_brand(sku) or qa.infer_brand(clean)
    if not brand:
        if re.match(r'^(JC|JX|JL|JM|JF|HR|GV|HK|IR|BR|GS|IC|IW|IY|JD|JE|JZ|HS)\d{4}', s_up):
            brand = 'Adidas'
        elif bc.startswith(('406405', '406542', '406675', '406789', '406790', '406880', '406881')):
            brand = 'Adidas'
        elif re.match(r'^(SH|WH|PH|TH|CH|KF|RC|NU)\d{4}', s_up) or bc.startswith('361707'):
            brand = 'Lacoste'
        elif re.match(r'^695\d', s_up) or bc.startswith('407003'):
            brand = 'Puma'
        elif re.match(r'^(M[IJPT]|NB)\d', s_up):
            brand = 'New Balance'
        elif s_up.startswith('MM'):
            brand = 'Antony Morato'
        elif re.match(r'^(CW|DD|DV|FB|FD|FN|FZ|HM|HQ|HV|IB|IM|HJ|FV|DQ)\d', s_up):
            brand = 'Nike'
        elif s_up.startswith(('13', '600', '601')):
            brand = 'Under Armour'

    if brand == 'Lacoste':
        m_lac = re.match(r'^([A-Z]{2}\d{4})', s_up)
        if m_lac:
            return 'Lacoste', f'Lacoste {m_lac.group(1)} tracksuit', ''
    if brand == 'Puma':
        m_pm = re.match(r'^(695\d{3})\s*(\d{2})?', s_up)
        if m_pm:
            return 'Puma', f"Puma {m_pm.group(1)} {m_pm.group(2) or ''}".strip(), ''
    m_ua = re.search(r'(\d{7})[\s\-]*(\d{3})?', clean)
    if brand == 'Under Armour' and m_ua:
        return 'Under Armour', f"Under Armour {m_ua.group(1)} {m_ua.group(2) or ''}".strip(), ''
    m_nk = re.search(r'([A-Z]{2}\d{4})[\s\-]*(\d{3})', clean, re.I)
    if m_nk:
        return (brand or 'Nike'), f"{brand or 'Nike'} {m_nk.group(1).upper()}-{m_nk.group(2)}", ''

    q = f"{brand} {clean}".strip() if brand and not clean.upper().startswith(brand.upper()) else clean
    return brand, q, ''

def clean_title(raw_t: str, brand: str, sku: str, fam_hint: str) -> str:
    t = html.unescape(raw_t or '')
    t = re.sub(r'\s*[-|–|:]+\s*(Amazon.*|eBay.*|JD Sports.*|Foot Locker.*|Zalando.*|ASOS.*|KICKS CREW.*|GOAT.*|StockX.*|SHEIN.*|Deporvillage.*|Nike\s+\w+\s+Store.*|ASICS\s+.*Store.*|Under Armour®?\s+Official\s+Store.*|Buy\s+Online.*)$', '', t, flags=re.I)
    t = re.sub(r'^(Buy\s+|Shop\s+|Order\s+)', '', t, flags=re.I)
    t = re.sub(r'\s+', ' ', t).strip(' -|,.:')
    if not t or len(t) < 6 or any(b in t.lower() for b in BAD_TITLE_WORDS) or re.search(r'[\u4e00-\u9fff\u0400-\u04ff]', t):
        base = f"{brand} {fam_hint.title()}".strip() if brand else fam_hint.title()
        return f"{base} | {sku}"
    if brand and brand.lower() not in t.lower():
        t = f"{brand} {t}"
    if sku.lower() not in t.lower():
        t = f"{t} | {sku}"
    return t

def process_studio_image(raw_bytes: bytes) -> bytes | None:
    try:
        pil = Image.open(BytesIO(raw_bytes))
        if min(pil.size) < 160:
            return None
        # Handle transparency properly -> white
        if pil.mode in ('RGBA', 'LA') or (pil.mode == 'P' and 'transparency' in pil.info):
            rgba = pil.convert('RGBA')
            white = Image.new('RGBA', rgba.size, (255, 255, 255, 255))
            pil = Image.alpha_composite(white, rgba).convert('RGB')
        elif pil.mode != 'RGB':
            pil = pil.convert('RGB')

        # Floodfill pure dark corners (< 50) to white before fit_on_square_canvas
        arr = np.array(pil)
        h, w, _ = arr.shape
        if np.mean([arr[3,3], arr[3,-4], arr[-4,3], arr[-4,-4]]) < 55:
            img_cv = arr.copy()
            mask = np.zeros((h + 2, w + 2), np.uint8)
            for seed in [(0,0), (w-1,0), (0,h-1), (w-1,h-1), (w//2, 0), (w//2, h-1)]:
                if np.mean(img_cv[seed[1], seed[0]]) < 55:
                    cv2.floodFill(img_cv, mask, seed, (255, 255, 255), (28, 28, 28), (28, 28, 28), cv2.FLOODFILL_FIXED_RANGE)
            pil = Image.fromarray(img_cv)

        sq = qa.fit_on_square_canvas(pil, target_size=1200, padding_ratio=0.86)
        out = BytesIO()
        sq.save(out, format='JPEG', quality=92, optimize=True)
        return out.getvalue()
    except Exception:
        return None

def main():
    acc = requests.get("https://serpapi.com/account.json", params={"api_key": ACTIVE_SERPAPI_KEY}, timeout=10).json()
    print(f"SerpApi Active Account: {acc.get('account_email')} | Remaining Searches: {acc.get('plan_searches_left')}", flush=True)

    local = get_local_catalog()
    by_raw = {(a.get('reference') or '').strip().upper(): a for a in local}
    wb = openpyxl.load_workbook(str(ROOT / 'GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx'), read_only=True, data_only=True)

    all_wc = []
    for p in range(1, 30):
        d = requests.get(f"{WEB_API_URL}/products", params={'per_page': 100, 'page': p, 'status': 'any'}, auth=AUTH, timeout=25).json()
        if not d or not isinstance(d, list): break
        all_wc.extend(d)
    wc_by_norm = {}
    for prod in all_wc:
        k = norm_sku(prod.get('sku', ''))
        if k:
            wc_by_norm.setdefault(k, []).append(prod)
    print(f"Existing WC products: {len(all_wc)}", flush=True)

    tasks = []
    for sheet_name, cat_id, fam_hint in TARGET_SHEETS:
        ws = wb[sheet_name]
        models = {}
        for idx, r in enumerate(ws.iter_rows(values_only=True)):
            if idx < 3 or not r or not isinstance(r[0], (int, float)): continue
            canon = str(r[2] or '').strip()
            desig = str(r[3] or '').strip().upper()
            taille = str(r[4] or 'TU').strip()
            bc_ex = str(r[5] or '').strip()
            a = by_raw.get(desig)
            if not a or float(a.get('stock_qty', 0)) < 1:
                continue
            price = float(a.get('price', 0) or r[6] or 0)
            bc = str(a.get('barcode') or bc_ex or '').strip()
            m = models.setdefault(canon, {'sheet': sheet_name, 'cat_id': cat_id, 'fam_hint': fam_hint, 'canon': canon, 'max_price': 0.0, 'sizes': [], 'barcodes': []})
            m['max_price'] = max(m['max_price'], price)
            if taille and taille not in m['sizes']: m['sizes'].append(taille)
            if bc and bc not in m['barcodes']: m['barcodes'].append(bc)

        for canon, m in models.items():
            ns = norm_sku(canon)
            ex = wc_by_norm.get(ns, [])
            if ex:
                p0 = ex[0]
                p_cats = {c['id'] for c in p0.get('categories', [])}
                if (cat_id in p_cats and p0.get('images')) or (p_cats & DONE_CATS):
                    continue
                m['existing_id'] = p0['id']
            else:
                m['existing_id'] = None
            tasks.append(m)

    print(f"[*] Remaining Stock>=1 models to deploy: {len(tasks)}", flush=True)

    def deploy_one(m):
        sku = m['canon']
        cat_id = m['cat_id']
        fam_hint = m['fam_hint']
        main_bc = m['barcodes'][0] if m['barcodes'] else ''
        price_str = str(int(m['max_price'])) if m['max_price'] > 0 else "0"
        status = "publish" if m['max_price'] > 0 else "draft"

        brand, q, preset_title = build_tracksuit_query(sku, main_bc)
        try:
            r_s = requests.get(
                "https://serpapi.com/search.json",
                params={"engine": "google_images", "q": q, "api_key": ACTIVE_SERPAPI_KEY, "num": 15, "gl": "us", "hl": "en"},
                timeout=30
            )
            data = r_s.json()
            if 'run out of searches' in str(data.get('error', '')).lower():
                print(f"  [!] SerpApi quota hit at {sku}", flush=True)
                return False
            cands = []
            raw_tit = ""
            for it in data.get("images_results", []):
                u = it.get("original") or ""
                tu = it.get("thumbnail") or u
                tit = html.unescape(it.get("title") or "")
                src = it.get("source") or ""
                if not u or any(b in u.lower() or b in tit.lower() for b in ['pinterest', 'shutterstock', 'istock', 'dreamstime', 'aliexpress', 'temu', 'ebay']):
                    continue
                if not raw_tit and tit and not any(b in tit.lower() for b in BAD_TITLE_WORDS):
                    raw_tit = tit
                sc = qa.score_candidate({'imageUrl': u, 'title': tit, 'source': src}, brand, '', '')
                cands.append({'url': u, 'thumb': tu, 'score': sc})
            cands.sort(key=lambda x: x['score'], reverse=True)
        except Exception as e:
            print(f"  ❌ SerpApi error on {sku}: {e}", flush=True)
            return False

        title = preset_title if preset_title else clean_title(raw_tit, brand, sku, fam_hint)
        mids = []
        slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
        now_ts = int(time.time())
        for c in cands[:12]:
            if len(mids) >= 3:
                break
            raw = qa.robust_download_image(c['url'], c['thumb'])
            if not raw:
                continue
            proc = process_studio_image(raw)
            if not proc:
                continue
            mid, _ = qa.upload_wp_media(proc, f"bb_fin_{slug}_{now_ts}_{len(mids)+1}.jpg", f"{title} #{len(mids)+1}")
            if mid:
                mids.append({'id': mid})

        if not mids:
            print(f"  ⚠️ No clean image uploaded for {sku} (query='{q}')", flush=True)
            return False

        payload = {
            "name": title,
            "type": "simple",
            "regular_price": price_str,
            "sku": sku,
            "status": status,
            "categories": [{"id": cat_id}],
            "attributes": [{"name": "Taille", "visible": True, "variation": False, "options": m['sizes'] or ["TU"]}],
            "images": mids,
            "meta_data": [
                {"key": "_gestcaisse_barcodes", "value": ", ".join(m['barcodes'])},
                {"key": "_gestcaisse_family", "value": m['sheet']},
            ]
        }
        if m['existing_id']:
            rw = requests.put(f"{WEB_API_URL}/products/{m['existing_id']}", json=payload, auth=AUTH, timeout=25)
            act = f"UPD #{m['existing_id']}"
        else:
            rw = requests.post(f"{WEB_API_URL}/products", json=payload, auth=AUTH, timeout=25)
            if rw.status_code == 400 and 'product_invalid_sku' in rw.text:
                ex_r = requests.get(f"{WEB_API_URL}/products", params={'sku': sku, 'status': 'any'}, auth=AUTH, timeout=15)
                if ex_r.ok and ex_r.json():
                    eid = ex_r.json()[0]['id']
                    rw = requests.put(f"{WEB_API_URL}/products/{eid}", json=payload, auth=AUTH, timeout=25)
                    act = f"UPD #{eid}"
                else:
                    act = "ERR"
            else:
                act = f"NEW #{rw.json().get('id')}" if rw.ok else f"ERR {rw.status_code}"

        if rw.ok:
            print(f"  ✅ [{m['sheet'][:12]}] {sku} -> {act} | {status} {price_str}DH | imgs={len(mids)} | {title[:45]}", flush=True)
            return True
        else:
            print(f"  ❌ [{m['sheet'][:12]}] {sku}: {rw.status_code} {rw.text[:100]}", flush=True)
            return False

    ok = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(deploy_one, m) for m in tasks]
        for fut in as_completed(futs):
            if fut.result():
                ok += 1

    print(f"\n=== FINISHED ALL REMAINING 134 MODELS: {ok}/{len(tasks)} DEPLOYED ===", flush=True)

if __name__ == "__main__":
    main()

