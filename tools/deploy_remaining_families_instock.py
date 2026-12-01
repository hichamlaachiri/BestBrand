import os, sys, re, json, time, html, base64, requests
from io import BytesIO
from pathlib import Path
from PIL import Image
import openpyxl
import urllib3
from playwright.sync_api import sync_playwright

urllib3.disable_warnings()

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD
from backend.sync.local_reader import get_local_catalog
import qa_backend_service as qa

AUTH = (WP_USER, WP_APP_PASSWORD)

# Remaining families ONLY (excludes Sneakers 19, Bags 31, Pants 33, Jackets 29, T-Shirts 22, Hoodies 20)
TARGET_FAMILIES = [
    ('10_JELY (Vests)', 32, 'vest gilet'),
    ('14_CHANCLAS (Slides)', 34, 'slides sandals'),
    ('07_TARBOCH (Caps)', 27, 'cap'),
    ('17_CHORT (Shorts)', 38, 'shorts'),
    ('13_ONOS (Underwear)', 26, 'boxer briefs'),
    ('18_SP KIDS (Kids Shoes)', 28, 'kids shoes'),
    ('06_T9ACHAR (Socks)', 39, 'socks'),
    ('15_MAGANAT (Watches)', 40, 'watch'),
    ('19_SEMTA (Belts)', 30, 'belt'),
    ('12_PARFUM (Perfumes)', 36, 'perfume'),
    ('16_ONSMBL SAYFI (Sets)', 37, 'summer tracksuit set'),
    ('01_CHANDAL COMPLI (Tracksuits)', 35, 'tracksuit'),
]

EXISTING_DONE_CATS = {19, 31, 33, 29, 22, 20}

CUSTOM_QUERY_OVERRIDES = {
    'T9ACHAR': ('Nike', 'Nike Everyday Plus Crew Socks'),
    'NIKE INDIIGO': ('Nike', 'Nike Indigo Man Eau de Toilette'),
    'PACK HUGO BOSS': ('Hugo Boss', 'Hugo Boss Gift Set Cologne'),
    '52110 RIO DE JANIRO': ('Zara', 'Zara Rio de Janeiro perfume bottle'),
    '52680 BLUE SPIRIT': ('Zara', 'Zara Blue Spirit Eau de Toilette'),
    '552112 SILVER': ('Zara', 'Zara Silver Eau de Toilette'),
    '5297 HUGO': ('Hugo Boss', 'Hugo Boss Man Eau de Toilette'),
    '6120 HUGO': ('Hugo Boss', 'Hugo Boss The Scent Eau de Toilette'),
    'JEAN PAUL LES MALES': ('Jean Paul Gaultier', 'Jean Paul Gaultier Le Male Eau de Toilette'),
    'CK IN2U': ('Calvin Klein', 'Calvin Klein CK IN2U Him Eau de Toilette'),
    'NIGHTFALL': ('Nike', 'Nike Nightfall Man Eau de Toilette'),
    'NIKE EDITION': ('Nike', 'Nike Edition Man Eau de Toilette'),
    'NIKE NIGHTMODE': ('Nike', 'Nike Nightmode Eau de Toilette'),
    'Nike on fire': ('Nike', 'Nike On Fire Eau de Toilette'),
    'SUN WOOD': ('Nike', 'Nike Sun Wood Man Eau de Toilette'),
    'TRUQUOISEVIBES': ('Nike', 'Nike Turquoise Vibes Eau de Toilette'),
    'ULTRA BLUE': ('Nike', 'Nike Ultra Blue Man Eau de Toilette'),
    'ULTRA GREEN': ('Nike', 'Nike Ultra Green Man Eau de Toilette'),
    'ONOS ADIDAS': ('Adidas', 'Adidas Boxer Briefs 3 Pack'),
    'ONOS UNDER ARMOUR': ('Under Armour', 'Under Armour Tech 6in Boxerjock'),
    'ONOS ESPANA 100': ('Adidas', 'Spain Men Boxer Underwear'),
    'CHANCLA UNDER 250 DH': ('Under Armour', 'Under Armour Ignite Men Slides'),
    'CHANCLAS ADIDAS': ('Adidas', 'Adidas Adilette Aqua Slides'),
    'CHANCLA MK': ('Michael Kors', 'Michael Kors Men Slides'),
    'U1429G3': ('Guess', 'Guess U1429G3 Watch'),
    'TTTN2TZB00934': ('', 'TTTN2TZB00934 slides'),
    'GV78803': ('Adidas', 'Adidas GV7880'),
    'ONSBEL NIKE 550': ('Nike', 'Nike Sportswear Men Tracksuit Set'),
    'ONSOMBLE ASICS 1': ('ASICS', 'ASICS Men Tracksuit Set'),
    'ONSOMBLE NEW BALNCE 1': ('New Balance', 'New Balance Men Tracksuit Set'),
    'ONOMBLE SAYFI 8': ('Nike', 'Nike Men Short Sleeve Tracksuit'),
    'USN ADIDAS': ('Adidas', 'Adidas Men Tracksuit Set'),
    'USOBEL PROMO 650': ('Nike', 'Nike Men Summer Tracksuit'),
    'CHORT 400 DH': ('Under Armour', 'Under Armour Men Woven Shorts'),
    'RC3014 000': ('Lacoste', 'Lacoste RC3014 Belt'),
}

BAD_TERMS = [
    'tractor', 'diesel', 'distributor', 'ignition', 'solaronics', 'pelotas',
    'thinkpad', 'plugger', 'whatsapp', 'facebook', 'instagram', 'youtube',
    'tiktok', 'pinterest', 'aliexpress', 'temu', 'lookastic', 'shutterstock',
    'istock', 'favicons.search.brave.com', 'official store', 'free shipping',
    'store locator', 'yahoo', 'ebay', 'cake', 'cupcake', 'topper', 'toddler shoes'
]

def norm_sku(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

def decode_brave_img(u: str):
    if '/g:ce/' in u:
        b64 = u.split('/g:ce/', 1)[1].replace('/', '')
        pad = '=' * (-len(b64) % 4)
        for fn in (base64.urlsafe_b64decode, base64.b64decode):
            try:
                dec = fn(b64 + pad).decode('utf-8', errors='ignore')
                if dec.startswith('http'):
                    return dec
            except Exception:
                pass
    return u

class BraveBrowser:
    def __init__(self):
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(channel="msedge", headless=True)
        self.ctx = self.browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
        self.page = self.ctx.new_page()

    def search_web_title(self, query: str) -> str:
        try:
            self.page.goto(
                f"https://search.brave.com/search?q={requests.utils.quote(query)}",
                wait_until="domcontentloaded",
                timeout=15000
            )
            self.page.wait_for_timeout(850)
            titles = self.page.evaluate(
                """() => Array.from(document.querySelectorAll('a .title, .snippet-title')).map(el => el.innerText.trim()).filter(Boolean).slice(0, 6)"""
            )
            for raw_t in titles:
                t = html.unescape(raw_t)
                if any(b in t.lower() for b in BAD_TERMS):
                    continue
                t = re.sub(r'\s*[-|–|:]+\s*(Amazon.*|eBay.*|JD Sports.*|Foot Locker.*|Zalando.*|ASOS.*|KICKS CREW.*|GOAT.*|StockX.*|SHEIN.*|Sportano.*|Tenniszon.*|eBay.*|dm\.\w+.*)$', '', t, flags=re.I).strip(" -|,.:")
                if len(t) >= 8 and not re.search(r'[\u4e00-\u9fff\u0400-\u04ff]', t):
                    return t
            # Allow non-English clean strip fallback if Latin
            for raw_t in titles:
                t = html.unescape(raw_t)
                if any(b in t.lower() for b in BAD_TERMS):
                    continue
                if len(t) >= 8 and not re.search(r'[\u4e00-\u9fff]', t):
                    return re.sub(r'\s*[-|–]\s*[^-|–]+$', '', t).strip()
        except Exception:
            pass
        return ""

    def search_images(self, query: str, brand: str = "", style: str = "", color: str = ""):
        cands = []
        try:
            self.page.goto(
                f"https://search.brave.com/images?q={requests.utils.quote(query)}",
                wait_until="domcontentloaded",
                timeout=15000
            )
            self.page.wait_for_timeout(1100)
            imgs = self.page.evaluate(
                """() => Array.from(document.querySelectorAll('img')).map(im => ({src: im.src || im.getAttribute('data-src') || '', alt: im.alt || ''})).filter(x => x.src.includes('imgs.search.brave.com'))"""
            )
            seen = set()
            for im in imgs:
                raw_url = decode_brave_img(im['src'])
                alt = html.unescape(im.get('alt', ''))
                if not raw_url.startswith('http') or raw_url in seen:
                    continue
                low_u = raw_url.lower()
                low_a = alt.lower()
                if any(b in low_u or b in low_a for b in BAD_TERMS + qa.BAD_DOMAINS):
                    continue
                if any(low_u.endswith(ext) for ext in ['.svg', '.gif', '.ico']):
                    continue
                seen.add(raw_url)
                sc = qa.score_candidate({'imageUrl': raw_url, 'title': alt, 'source': ''}, brand, style, color)
                cands.append({'url': raw_url, 'thumb': im['src'], 'title': alt, 'score': sc})
            cands.sort(key=lambda x: x['score'], reverse=True)
        except Exception:
            pass
        return cands

    def close(self):
        try:
            self.browser.close()
            self.pw.stop()
        except Exception:
            pass

def detect_brand_and_code(sku: str, barcode: str, family_hint: str):
    bc = str(barcode or '').strip()
    for k, v in CUSTOM_QUERY_OVERRIDES.items():
        if k.upper() == sku.upper():
            return (v[0], v[1], '', '')

    # Adidas code stored in barcode (0V9001 -> HK7309, 3HM001 -> IR9205, 26N001 -> JC6501)
    m_bc_sku = re.search(r'\b([A-Z]{2}\d{4})\b', bc.upper())
    if m_bc_sku:
        rc = m_bc_sku.group(1)
        return ('Adidas', f'Adidas {rc}', rc, '')

    clean = re.sub(r'\b(AVY|NXG|XLBY?|MD|SM|L-XL|PROMO|CH\s*COMP|XL\s*k|S\s*KIDS|M\s*NINO|S\s*GRI)\b', ' ', sku, flags=re.I)
    clean = re.sub(r'[-_\s]+$', '', clean)
    clean = re.sub(r'\s+', ' ', clean).strip()

    typo_fixes = {
        '1305457348': '1305457 348',
        '13767900': '1376700',
        '1387372 0348': '1387372 348',
        '137694 025': '1376794 025',
        'HHV3993': 'HV3993',
        'Sh129900IKO': 'SH1299',
        'MI43904': 'MJ43904',
        'MP43904AAR': 'MP43904',
        'OF552QJ5MF': 'OMFF552 Off-White',
        'OF620AVBUQ': 'OMEL020 Off-White',
    }
    for bad, good in typo_fixes.items():
        if bad.lower() in clean.lower():
            clean = re.sub(re.escape(bad), good, clean, flags=re.I)

    brand = qa.infer_brand(sku) or qa.infer_brand(clean)
    s_up = clean.upper()
    if not brand:
        if re.match(r'^(JC|JX|JL|JM|JF|HR|GV|HK|IR|BR|GS|IC|IW|IY|JD|JE|JZ|HS)\d{4}', s_up):
            brand = 'Adidas'
        elif bc.startswith(('406405', '406542', '406675', '406789', '406790', '406880', '406881')):
            brand = 'Adidas'
        elif re.match(r'^(SH|WH|PH|TH|CH|KF|RC|NU)\d{4}', s_up) or bc.startswith('361707'):
            brand = 'Lacoste'
        elif bc.startswith(('361422', '361630')):
            brand = 'Hugo Boss'
        elif re.match(r'^695\d', s_up) or bc.startswith('407003'):
            brand = 'Puma'
        elif re.match(r'^(M[IJPT]|NB)\d', s_up):
            brand = 'New Balance'
        elif s_up.startswith('MM'):
            brand = 'Antony Morato'
        elif s_up.startswith(('OF5', 'OF6')) or 'OFF-WHITE' in s_up:
            brand = 'Off-White'
        elif bc.startswith('091661'):
            brand = 'Guess'
        elif bc.startswith('8414135'):
            brand = 'Nike'
        elif bc.startswith(('4066447', '4068134')):
            return ('', bc, bc, '')
        elif re.match(r'^(CN|CZ|HF|HQ|FV|HJ|IM|DX|DQ|FN|FB|HV|FD|DD|DV|CW|IB|HM)\d', s_up):
            brand = 'Nike'
        elif s_up.startswith(('A138', '13', '600', '601', '302')):
            brand = 'Under Armour'

    # Clean Lacoste glued suffixes like WH756700IS4 -> WH7567
    if brand == 'Lacoste':
        m_lac = re.match(r'^([A-Z]{2}\d{4})', s_up)
        if m_lac:
            st = m_lac.group(1)
            return ('Lacoste', f'Lacoste {st}', st, '')

    # Clean Puma glued 69526204 -> 695262 04
    if brand == 'Puma':
        m_pm = re.match(r'^(695\d{3})\s*(\d{2})?', s_up)
        if m_pm:
            st, col = m_pm.group(1), m_pm.group(2) or ''
            return ('Puma', f'Puma {st} {col}'.strip(), st, col)

    m_ua = re.search(r'(\d{7})[\s\-]*(\d{3})?', clean)
    if brand == 'Under Armour' and m_ua:
        st, col = m_ua.group(1), m_ua.group(2) or ''
        return (brand, f"{brand} {st} {col}".strip(), st, col)

    m_nike = re.search(r'([A-Z]{2}\d{4})[\s\-]*(\d{3})', clean, re.I)
    if m_nike:
        st, col = m_nike.group(1).upper(), m_nike.group(2)
        return (brand or 'Nike', f"{brand or 'Nike'} {st}-{col}", st, col)

    q = f"{brand} {clean}".strip() if brand and not clean.upper().startswith(brand.upper()) else clean
    return (brand, q, clean.split()[0] if clean else '', '')

def fetch_ua_scene7_images(style: str, color: str):
    if not style or not color or len(style) != 7 or len(color) != 3:
        return []
    found = []
    candidates = [
        f"https://underarmour.scene7.com/is/image/Underarmour/V5-{style}-{color}_FC?scl=1&fmt=jpg&wid=1200",
        f"https://underarmour.scene7.com/is/image/Underarmour/V5-{style}-{color}_BC?scl=1&fmt=jpg&wid=1200",
        f"https://underarmour.scene7.com/is/image/Underarmour/PS{style}-{color}_HF?scl=1&fmt=jpg&wid=1200",
        f"https://underarmour.scene7.com/is/image/Underarmour/PS{style}-{color}_HB?scl=1&fmt=jpg&wid=1200",
        f"https://underarmour.scene7.com/is/image/Underarmour/V5-{style}-{color}_SLF_SL?scl=1&fmt=jpg&wid=1200",
    ]
    for u in candidates:
        if len(found) >= 3:
            break
        try:
            r = requests.get(u, timeout=8)
            if r.ok and len(r.content) > 4000:
                found.append(r.content)
        except Exception:
            pass
    return found

def process_and_upload_bytes(raw_list: list, sku: str, title: str):
    uploaded = []
    slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
    now_ts = int(time.time())
    for raw in raw_list:
        if len(uploaded) >= 3:
            break
        try:
            pil_img = Image.open(BytesIO(raw))
            if min(pil_img.size) < 160:
                continue
            sq = qa.fit_on_square_canvas(pil_img, target_size=1200, padding_ratio=0.86)
            out = BytesIO()
            sq.save(out, format='JPEG', quality=92, optimize=True)
            mid, _ = qa.upload_wp_media(out.getvalue(), f"bb_st_{slug}_{now_ts}_{len(uploaded)+1}.jpg", f"{title} #{len(uploaded)+1}")
            if mid:
                uploaded.append({'id': mid})
        except Exception:
            continue
    return uploaded

def scrape_best_product_assets(brave: BraveBrowser, sku: str, brand: str, query: str, style: str, color: str, fam_hint: str, barcode: str = "", force_new_imgs: bool = True):
    # 1. Official title via Brave Web Search
    web_q = query if not (barcode and barcode.startswith(('4066447', '4068134'))) else barcode
    found_t = brave.search_web_title(web_q)
    if found_t and barcode and barcode.startswith(('4066447', '4068134')):
        # Use resolved German drugstore product name for image search too!
        img_query = found_t
    else:
        img_query = query

    if found_t:
        title = found_t
        if brand and brand.lower() not in title.lower():
            title = f"{brand} {title}"
        if sku.lower() not in title.lower():
            title = f"{title} | {sku}"
    else:
        base = f"{brand} {fam_hint.title()}".strip() if brand else fam_hint.title()
        title = f"{base} | {sku}"

    if not force_new_imgs:
        return title, []

    # 2. Try Under Armour Scene7 CDN first if UA style+color
    if brand == 'Under Armour' and style and color:
        s7_bytes = fetch_ua_scene7_images(style, color)
        if s7_bytes:
            mids = process_and_upload_bytes(s7_bytes, sku, title)
            if mids:
                return title, mids

    # 3. Try Brave Images (Edge Playwright)
    cands = brave.search_images(img_query, brand, style, color)
    if len(cands) < 3 and img_query != f"{img_query} {fam_hint}".strip() and fam_hint:
        cands.extend(brave.search_images(f"{img_query} {fam_hint}".strip(), brand, style, color))

    # 4. Fallback to SerpApi ONLY if Brave found < 2 usable candidates
    if len(cands) < 2 and qa.SERPAPI_KEY:
        try:
            r_s = requests.get(
                "https://serpapi.com/search.json",
                params={"engine": "google_images", "q": img_query, "api_key": qa.SERPAPI_KEY, "num": 10, "gl": "us", "hl": "en"},
                timeout=18
            )
            if r_s.ok:
                for img in r_s.json().get("images_results", []):
                    u = img.get("original") or ""
                    tit = img.get("title") or ""
                    if not u or any(b in u.lower() or b in tit.lower() for b in BAD_TERMS + qa.BAD_DOMAINS):
                        continue
                    cands.append({
                        'url': u,
                        'thumb': img.get("thumbnail") or u,
                        'title': tit,
                        'score': qa.score_candidate({'imageUrl': u, 'title': tit, 'source': img.get('source', '')}, brand, style, color)
                    })
                cands.sort(key=lambda x: x['score'], reverse=True)
        except Exception:
            pass

    raw_list = []
    for c in cands[:12]:
        if len(raw_list) >= 4:
            break
        raw = qa.robust_download_image(c['url'], c['thumb'])
        if raw:
            raw_list.append(raw)
    mids = process_and_upload_bytes(raw_list[:3], sku, title)
    return title, mids

def main():
    brave = BraveBrowser()
    try:
        print("=== LOADING WOOCOMMERCE PRODUCTS ===", flush=True)
        all_wc = []
        for page in range(1, 25):
            data = requests.get(f"{WEB_API_URL}/products", params={'per_page': 100, 'page': page, 'status': 'any'}, auth=AUTH, timeout=30).json()
            if not data or not isinstance(data, list):
                break
            all_wc.extend(data)
        by_id = {p['id']: p for p in all_wc}
        wc_by_norm = {}
        for p in all_wc:
            k = norm_sku(p.get('sku', ''))
            if k:
                wc_by_norm.setdefault(k, []).append(p)
        print(f"Loaded {len(all_wc)} existing WC products.", flush=True)

        # PASS 1: Finish T-Shirt / Hoodie / Slide / Test Vests polish
        print("\n=== PASS 1: POLISHING REMAINING T-SHIRT / HOODIE / VEST / SLIDE ITEMS ===", flush=True)
        title_only_fixes = {
            6530: "ASICS Icon Jacket | 2011D456",
            1532: "Nike Sportswear City Pullover Hoodie | HJ7426-100",
            4866: "Jordan Brand Flight Graphic T-Shirt | HJ2929-091",
            4550: "Under Armour Evolution Logo Graphic T-Shirt | 1390165-001-SM",
            4329: "Under Armour Speed Stride Graphic T-Shirt | 1369743-840",
            4323: "Under Armour Logo Graphic T-Shirt | 13767781-847",
        }
        for pid, new_n in title_only_fixes.items():
            if pid in by_id and by_id[pid].get('name') != new_n:
                r = requests.put(f"{WEB_API_URL}/products/{pid}", json={'name': new_n}, auth=AUTH, timeout=20)
                print(f"  Cleaned title #{pid}: {r.status_code}", flush=True)

        # Re-fix the 4 UA Hoodies still showing "Official Store" + the 3 test Vests (#10195, #10201, #10202)
        rescrape_hoodie_vest = [
            (6491, "1388544-035", "Under Armour", "Under Armour 1388544-035", "1388544", "035", "hoodie", False),
            (6475, "1378594 AVY 025", "Under Armour", "Under Armour 1378594 025", "1378594", "025", "hoodie", False),
            (6445, "1376795-025", "Under Armour", "Under Armour 1376795-025", "1376795", "025", "hoodie", False),
            (6431, "1376700-452", "Under Armour", "Under Armour 1376700-452", "1376700", "452", "hoodie", False),
            (10195, "1385838", "Under Armour", "Under Armour 1385838 vest", "1385838", "", "vest", True),
            (10201, "NIKE INDIIGO", "Nike", "Nike Indigo Man Eau de Toilette", "", "", "perfume", True),
            (10202, "FV7273-222", "Jordan", "Nike Jordan FV7273-222 vest", "FV7273", "222", "vest", True),
        ]
        for pid, sku, brand, q, st, col, fh, f_img in rescrape_hoodie_vest:
            if pid not in by_id:
                continue
            tit, mids = scrape_best_product_assets(brave, sku, brand, q, st, col, fh, force_new_imgs=f_img)
            payload = {'name': tit}
            if mids:
                payload['images'] = mids
            r = requests.put(f"{WEB_API_URL}/products/{pid}", json=payload, auth=AUTH, timeout=25)
            print(f"  Fixed #{pid} ({sku}) -> '{tit[:55]}' imgs={len(mids) if mids else 'kept'}: {r.status_code}", flush=True)

        # Move #7753 (CN9675-600 Nike Victori One Slide) from draft Cat 33 -> publish Cat 34 (300 MAD)
        if 7753 in by_id:
            r = requests.put(
                f"{WEB_API_URL}/products/7753",
                json={'categories': [{'id': 34}], 'status': 'publish', 'regular_price': '300', 'attributes': [{'name': 'Taille', 'visible': True, 'variation': False, 'options': ['41']}]},
                auth=AUTH, timeout=20
            )
            print(f"  Moved #7753 (CN9675-600 Slide) -> Cat 34 publish 300 MAD: {r.status_code}", flush=True)

        # PASS 2: Queue all remaining families Stock>=1 models
        print("\n=== PASS 2: SCRAPING & DEPLOYING REMAINING STOCK >= 1 FAMILIES ===", flush=True)
        local = get_local_catalog()
        by_raw = {(a.get('reference') or '').strip().upper(): a for a in local}
        wb = openpyxl.load_workbook(str(ROOT / 'GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx'), read_only=True, data_only=True)

        tasks = []
        for sheet_name, cat_id, fam_hint in TARGET_FAMILIES:
            ws = wb[sheet_name]
            models = {}
            for idx, r in enumerate(ws.iter_rows(values_only=True)):
                if idx < 3 or not r or not isinstance(r[0], (int, float)):
                    continue
                canon = str(r[2] or '').strip()
                desig = str(r[3] or '').strip().upper()
                taille = str(r[4] or 'TU').strip()
                bc_excel = str(r[5] or '').strip()
                a = by_raw.get(desig)
                if not a:
                    continue
                qty = float(a.get('stock_qty', 0))
                if qty < 1:
                    continue
                price = float(a.get('price', 0) or r[6] or 0)
                bc = str(a.get('barcode') or bc_excel or '').strip()

                m = models.setdefault(canon, {
                    'sheet': sheet_name,
                    'cat_id': cat_id,
                    'fam_hint': fam_hint,
                    'canon': canon,
                    'total_qty': 0.0,
                    'max_price': 0.0,
                    'sizes': [],
                    'barcodes': [],
                })
                m['total_qty'] += qty
                if price > m['max_price']:
                    m['max_price'] = price
                if taille and taille not in m['sizes']:
                    m['sizes'].append(taille)
                if bc and bc not in m['barcodes']:
                    m['barcodes'].append(bc)

            for canon, m in models.items():
                ns = norm_sku(canon)
                existing = wc_by_norm.get(ns, [])
                if existing:
                    p0 = existing[0]
                    p_cats = {c['id'] for c in p0.get('categories', [])}
                    if p_cats & EXISTING_DONE_CATS:
                        print(f"  [SKIP DONE-CAT] {canon} already on WC #{p0['id']} cats={p_cats}", flush=True)
                        continue
                    if cat_id in p_cats and p0.get('images') and p0.get('status') == ('publish' if m['max_price'] > 0 else 'draft') and not any(b in (p0.get('name') or '').lower() for b in BAD_TERMS):
                        print(f"  [ALREADY OK] {canon} (#{p0['id']}) in Cat {cat_id}", flush=True)
                        continue
                    m['existing_id'] = p0['id']
                    m['has_images'] = len(p0.get('images', [])) > 0
                else:
                    m['existing_id'] = None
                    m['has_images'] = False
                tasks.append(m)

        print(f"[*] Remaining models to deploy/update: {len(tasks)}", flush=True)
        ok = 0
        for i, m in enumerate(tasks, 1):
            sku = m['canon']
            cat_id = m['cat_id']
            fam_hint = m['fam_hint']
            price = str(int(m['max_price'])) if m['max_price'] > 0 else "0"
            status = "publish" if m['max_price'] > 0 else "draft"
            sizes = m['sizes'] or ["TU"]
            barcodes = m['barcodes']
            main_bc = barcodes[0] if barcodes else ""

            brand, primary_q, st, col = detect_brand_and_code(sku, main_bc, fam_hint)
            tit, mids = scrape_best_product_assets(brave, sku, brand, primary_q, st, col, fam_hint, barcode=main_bc, force_new_imgs=(not m['has_images']))

            payload = {
                "name": tit,
                "type": "simple",
                "regular_price": price,
                "sku": sku,
                "status": status,
                "categories": [{"id": cat_id}],
                "attributes": [{"name": "Taille", "visible": True, "variation": False, "options": sizes}],
                "meta_data": [
                    {"key": "_gestcaisse_barcodes", "value": ", ".join(barcodes)},
                    {"key": "_gestcaisse_family", "value": m['sheet']},
                ]
            }
            if mids:
                payload["images"] = mids

            if m['existing_id']:
                r = requests.put(f"{WEB_API_URL}/products/{m['existing_id']}", json=payload, auth=AUTH, verify=False, timeout=25)
                act = f"UPD #{m['existing_id']}"
            else:
                r = requests.post(f"{WEB_API_URL}/products", json=payload, auth=AUTH, verify=False, timeout=25)
                if r.status_code == 400 and 'product_invalid_sku' in r.text:
                    ex_r = requests.get(f"{WEB_API_URL}/products", params={'sku': sku, 'status': 'any'}, auth=AUTH, verify=False, timeout=15)
                    if ex_r.ok and ex_r.json():
                        ex_id = ex_r.json()[0]['id']
                        r = requests.put(f"{WEB_API_URL}/products/{ex_id}", json=payload, auth=AUTH, verify=False, timeout=25)
                        act = f"UPD #{ex_id}"
                    else:
                        act = "ERR"
                else:
                    act = f"NEW #{r.json().get('id')}" if r.ok else "ERR"

            if r.ok:
                ok += 1
                print(f"  [{i}/{len(tasks)}] ✅ {m['sheet'][:10]} | {sku} -> {act} | {status} {price}DH | imgs={len(mids) if mids else 'kept'} | {tit[:48]}", flush=True)
            else:
                print(f"  [{i}/{len(tasks)}] ❌ {sku}: {r.status_code} {r.text[:100]}", flush=True)

        print(f"\n=== FINISHED ALL REMAINING FAMILIES: {ok}/{len(tasks)} ===", flush=True)
    finally:
        brave.close()

if __name__ == "__main__":
    main()
