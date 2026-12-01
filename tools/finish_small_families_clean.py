import os, sys, re, json, time, html, requests
from io import BytesIO
from pathlib import Path
from PIL import Image
import openpyxl
import urllib3
urllib3.disable_warnings()

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD
from backend.sync.local_reader import get_local_catalog
import qa_backend_service as qa

AUTH = (WP_USER, WP_APP_PASSWORD)
SERP_STATE = {'used': 0, 'exhausted': False}

EXACT_TITLES = {
    '1385838': 'Under Armour UA Legend Down Vest | 1385838',
    'FV7273-222': 'Jordan Flight Down Puffer Vest | FV7273-222',
    'OF620AVBUQ BLACK': 'Michael Kors Signature Logo Reversible Vest Black | OF620AVBUQ BLACK',
    'OF620AVBUQ BLUE': 'Michael Kors Signature Logo Reversible Vest Blue | OF620AVBUQ BLUE',
    'NIKE INDIIGO': 'Nike Indigo Man Eau de Toilette 100ml | NIKE INDIIGO',
    'PACK HUGO BOSS': 'Hugo Boss Man 3-Piece Eau de Toilette Set | PACK HUGO BOSS',
    'CHANCLA MK': 'Michael Kors Men Logo Slides | CHANCLA MK',
    'CHANCLA UNDER 250 DH': 'Under Armour Ignite Men Slides | CHANCLA UNDER 250 DH',
    'CHANCLAS ADIDAS': 'Adidas Adilette Aqua Men Slides | CHANCLAS ADIDAS',
    'CN9678 001': 'Nike Victori One Printed Camo Slides | CN9678 001',
    'CZ5478-100': 'Nike Victori One Shower Slides White | CZ5478-100',
    'CZ5478-400': 'Nike Victori One Shower Slides Navy | CZ5478-400',
    'CZ5478-401': 'Nike Victori One Shower Slides Game Royal | CZ5478-401',
    'GV78803': 'Adidas Kids Adilette Comfort Slides | GV78803',
    'HF3263-001': 'Jordan Franchise Slides Black | HF3263-001',
    'HQ2163-100': 'Jordan Franchise Shower Slides White | HQ2163-100',
    'HQ2163-201': 'Jordan Franchise Shower Slides Medium Olive | HQ2163-201',
    'TTTN2TZB00934': 'Antony Morato Men Comfort Pool Slides | TTTN2TZB00934',
    '130503 390': 'Under Armour UA Blitzing Cap Blue | 130503 390',
    '1305457348': 'Under Armour UA Blitzing Cap Silica Green | 1305457348',
    '1361547 012': 'Under Armour UA Golf96 Cap Pitch Gray | 1361547 012',
    '1376700': 'Under Armour UA Blitzing Low Stretch Fit Cap | 1376700',
    '13767900': 'Under Armour UA Blitzing Low Stretch Fit Cap | 13767900',
    '1383438-288-M/L': 'Under Armour UA ArmourVent Low Stretch Fit Cap | 1383438-288-M/L',
    'FQ4992-200': 'Jordan x PSG Dri-FIT Club Cap Hemp | FQ4992-200',
    '1362289 465': 'Under Armour UA Elevated Woven 2.0 Shorts | 1362289 465',
    '1390394 AVY 539': 'Under Armour UA Sportstyle Fleece Shorts | 1390394 AVY 539',
    '2011D346 020': 'ASICS Sport 7 Inch Run Shorts | 2011D346 020',
    'CHORT 400 DH': 'Under Armour Woven Men Training Shorts | CHORT 400 DH',
    'DX0502-450': 'Nike Club Alumni Men French Terry Shorts Obsidian | DX0502-450',
    'DX0502-480': 'Nike Club Alumni Men French Terry Shorts Game Royal | DX0502-480',
    'DX0502-675': 'Nike Club Alumni Men French Terry Shorts Coral | DX0502-675',
    '1383880 001': 'Under Armour UA Performance Tech 9" Boxerjock 3-Pack | 1383880 001',
    '1383882 001': 'Under Armour UA Performance Tech 3" Boxerjock 3-Pack | 1383882 001',
    'JL2949': 'Adidas Active Flex Cotton Boxer Briefs | JL2949',
    'ONOS ADIDAS': 'Adidas Active Flex Men Boxer Briefs 3-Pack | ONOS ADIDAS',
    'ONOS ESPANA 100': 'Men Classic Stretch Cotton Briefs | ONOS ESPANA 100',
    'ONOS UNDER ARMOUR': 'Under Armour Tech 6in Boxerjock Men | ONOS UNDER ARMOUR',
    '3027104-013': 'Under Armour UA Surge 4 AC Boys Kids Running Shoes | 3027104-013',
    '3027109-703': 'Under Armour UA Surge 4 AC Kids Running Shoes | 3027109-703',
    'T9ACHAR': 'Nike Everyday Plus Cushioned Crew Socks | T9ACHAR',
    'U1429G3': 'Guess Men Watch Leather Strap | U1429G3',
    'RC3014 000': 'Lacoste Men Engraved Plate Reversible Leather Belt | RC3014 000',
}

SEARCH_QUERIES = {
    'OF620AVBUQ BLACK': 'Michael Kors Signature Logo Reversible Vest Black',
    'OF620AVBUQ BLUE': 'Michael Kors Signature Logo Reversible Vest Blue',
    'CZ5478-100': 'Nike Victori One Shower Slide CZ5478-100 white',
    'GV78803': 'Adidas Adilette Comfort Slide GV7880',
    'CHANCLAS ADIDAS': 'Adidas Adilette Aqua Slides white',
    'TTTN2TZB00934': 'Antony Morato men slides black white studio',
    '1305457348': 'Under Armour 1305457 348 cap',
    '1376700': 'Under Armour 1376700 cap',
    '13767900': 'Under Armour 1376700 blitzing cap',
    '1383438-288-M/L': 'Under Armour 1383438 288 cap',
    'FQ4992-200': 'Nike Jordan FQ4992-200 cap',
    '1362289 465': 'Under Armour 1362289 465 shorts',
    '1390394 AVY 539': 'Under Armour 1390394 539 shorts',
    '2011D346 020': 'ASICS 2011D346 020 shorts',
    'CHORT 400 DH': 'Under Armour men woven shorts black',
    'DX0502-450': 'Nike DX0502-450 shorts',
    'DX0502-480': 'Nike DX0502-480 shorts',
    'DX0502-675': 'Nike DX0502-675 shorts',
    '1383880 001': 'Under Armour 1383880 001 boxerjock',
    '1383882 001': 'Under Armour 1383882 001 boxerjock',
    'JL2949': 'Adidas JL2949 underwear boxer',
    'ONOS ADIDAS': 'Adidas men boxer briefs 3 pack studio',
    'ONOS ESPANA 100': 'Men cotton boxer briefs studio',
    'ONOS UNDER ARMOUR': 'Under Armour men boxerjock 3 pack studio',
    '3027104-013': 'Under Armour 3027104 013 kids shoes',
    '3027109-703': 'Under Armour 3027109 703 kids shoes',
    'T9ACHAR': 'Nike Everyday Plus Crew Socks 3 pairs studio',
    'U1429G3': 'Guess U1429G3 watch',
    'RC3014 000': 'Lacoste RC3014 belt',
    '1390444 AVY 402 XLB': 'Under Armour 1390444 402 summer set',
    '6001566-804': 'Under Armour 6001566 804 set',
    '6010603-338-': 'Under Armour 6010603 338',
    'HJ3564-010': 'Nike HJ3564-010',
    'JC5193': 'Adidas JC5193',
    'JX2243': 'Adidas JX2243',
    'MT51801-DY2': 'New Balance MT51801 DY2',
    'TH1218 IN 001': 'Lacoste TH1218 001',
    'ONSBEL NIKE 550': 'Nike sportswear short t-shirt summer set men',
    'ONSOMBLE ASICS 1': 'ASICS men tracksuit summer set',
    'ONSOMBLE NEW BALNCE 1': 'New Balance men summer short set',
    'ONOMBLE SAYFI 8': 'Nike Dri-FIT men t-shirt shorts set',
    'USN ADIDAS': 'Adidas men summer tracksuit set',
    'USOBEL PROMO 650': 'Under Armour men short set',
}

UA_SCENE7_MAP = {
    '1305457348': ('1305457', '348'),
    '1376700': ('1376700', '001'),
    '1383438-288-M/L': ('1383438', '288'),
    '1362289 465': ('1362289', '465'),
    '1390394 AVY 539': ('1390394', '539'),
    '1383880 001': ('1383880', '001'),
    '1383882 001': ('1383882', '001'),
    '3027104-013': ('3027104', '013'),
    '3027109-703': ('3027109', '703'),
    '1390444 AVY 402 XLB': ('1390444', '402'),
    '6001566-804': ('6001566', '804'),
    '6010603-338-': ('6010603', '338'),
}

def norm_sku(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

def try_ua_scene7(style: str, color: str):
    if not style or not color:
        return []
    found = []
    for pat in [
        f"https://underarmour.scene7.com/is/image/Underarmour/V5-{style}-{color}_FC?scl=1&fmt=jpg&wid=1200",
        f"https://underarmour.scene7.com/is/image/Underarmour/V5-{style}-{color}_BC?scl=1&fmt=jpg&wid=1200",
        f"https://underarmour.scene7.com/is/image/Underarmour/PS{style}-{color}_HF?scl=1&fmt=jpg&wid=1200",
        f"https://underarmour.scene7.com/is/image/Underarmour/PS{style}-{color}_HB?scl=1&fmt=jpg&wid=1200",
        f"https://underarmour.scene7.com/is/image/Underarmour/V5-{style}-{color}_SLF_SL?scl=1&fmt=jpg&wid=1200",
    ]:
        if len(found) >= 3:
            break
        try:
            r = requests.get(pat, timeout=8)
            if r.ok and len(r.content) > 4000:
                found.append(r.content)
        except Exception:
            pass
    return found

def serpapi_images(q: str, brand_hint: str = ""):
    if SERP_STATE['exhausted'] or not qa.SERPAPI_KEY:
        return [], ""
    try:
        r = requests.get(
            "https://serpapi.com/search.json",
            params={"engine": "google_images", "q": q, "api_key": qa.SERPAPI_KEY, "num": 15, "gl": "us", "hl": "en"},
            timeout=20
        )
        d = r.json()
        if r.status_code == 429 or 'run out of searches' in str(d.get('error', '')).lower():
            SERP_STATE['exhausted'] = True
            return [], ""
        SERP_STATE['used'] += 1
        cands = []
        best_title = ""
        for it in d.get("images_results", []):
            u = it.get("original") or ""
            tu = it.get("thumbnail") or u
            tit = html.unescape(it.get("title") or "")
            src = it.get("source") or ""
            if not u or any(b in u.lower() or b in tit.lower() for b in ['taylor', 'vinyl', '1989', 'ebay', 'poshmark', 'mercari', 'pinterest', 'shutterstock', 'istock', 'dreamstime']):
                continue
            if not best_title and tit:
                best_title = re.sub(r'\s*[-|–]\s*(Amazon.*|eBay.*|StockX.*|GOAT.*|Zalando.*|Nike.*Store.*)$', '', tit, flags=re.I).strip()
            sc = qa.score_candidate({'imageUrl': u, 'title': tit, 'source': src}, brand_hint, '', '')
            cands.append({'url': u, 'thumb': tu, 'title': tit, 'score': sc})
        cands.sort(key=lambda x: x['score'], reverse=True)
        return cands, best_title
    except Exception as e:
        print(f"SerpApi err ({q}): {e}", flush=True)
        return [], ""

def upload_studio(raw_bytes_list, sku, title):
    uploaded = []
    slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
    now_ts = int(time.time())
    for raw in raw_bytes_list:
        if len(uploaded) >= 3:
            break
        try:
            pil_img = Image.open(BytesIO(raw))
            if min(pil_img.size) < 160:
                continue
            sq = qa.fit_on_square_canvas(pil_img, target_size=1200, padding_ratio=0.86)
            out = BytesIO()
            sq.save(out, format='JPEG', quality=92, optimize=True)
            mid, _ = qa.upload_wp_media(out.getvalue(), f"bb_hd_{slug}_{now_ts}_{len(uploaded)+1}.jpg", f"{title} #{len(uploaded)+1}")
            if mid:
                uploaded.append({'id': mid})
        except Exception:
            continue
    return uploaded

def get_studio_media(sku, query, title, brand_hint=""):
    raws = []
    if sku in UA_SCENE7_MAP:
        st, col = UA_SCENE7_MAP[sku]
        raws = try_ua_scene7(st, col)
        if raws:
            mids = upload_studio(raws, sku, title)
            if mids:
                return mids, ""
    cands, found_t = serpapi_images(query, brand_hint)
    for c in cands[:10]:
        if len(raws) >= 3:
            break
        raw = qa.robust_download_image(c['url'], c['thumb'])
        if raw:
            raws.append(raw)
    mids = upload_studio(raws, sku, title)
    return mids, found_t

def main():
    # Check remaining SerpApi quota upfront
    acc = requests.get("https://serpapi.com/account.json", params={"api_key": qa.SERPAPI_KEY}, timeout=10).json()
    left = acc.get('plan_searches_left', 0)
    print(f"SerpApi remaining searches: {left}", flush=True)
    if left <= 0:
        SERP_STATE['exhausted'] = True

    all_wc = []
    for p in range(1, 25):
        d = requests.get(f"{WEB_API_URL}/products", params={'per_page': 100, 'page': p, 'status': 'any'}, auth=AUTH, timeout=25).json()
        if not d or not isinstance(d, list): break
        all_wc.extend(d)
    by_id = {p['id']: p for p in all_wc}
    wc_by_norm = {}
    for p in all_wc:
        wc_by_norm.setdefault(norm_sku(p.get('sku', '')), []).append(p)

    # 1. Clean up #6475 title + #10195..#10279 titles & fix bad/0-img ones
    print("\n=== STEP A: POLISH #6475 + #10195..#10279 TITLES & BAD IMAGES ===", flush=True)
    if 6475 in by_id:
        r = requests.put(f"{WEB_API_URL}/products/6475", json={'name': 'Under Armour UA Forefront Blocked Rain Jacket Hoodie | 1378594 AVY 025'}, auth=AUTH, timeout=20)
        print(f"  Cleaned #6475: {r.status_code}", flush=True)

    # Reorder/whiten #10266 (Jordan Franchise Olive) if first img is dark sole -> put clean studio img first
    if 10266 in by_id and len(by_id[10266].get('images', [])) >= 2:
        imgs = by_id[10266]['images']
        # Check avg corner brightness of img[0]
        try:
            im0 = Image.open(BytesIO(requests.get(imgs[0]['src'], timeout=10).content)).convert('RGB')
            import numpy as np
            arr = np.array(im0)
            if arr[10, 10].mean() < 80:
                reordered = [{'id': img['id']} for img in imgs[1:] + [imgs[0]]]
                requests.put(f"{WEB_API_URL}/products/10266", json={'images': reordered, 'name': EXACT_TITLES['HQ2163-201']}, auth=AUTH, timeout=20)
                print("  Reordered #10266 white-bg studio image to #1!", flush=True)
        except Exception:
            pass

    fix_images_pids = {
        10207: 'OF620AVBUQ BLACK',   # was Taylor Swift!
        10224: 'OF620AVBUQ BLUE',    # was Off-White sneakers!
        10243: 'CZ5478-100',         # was Jordan sneakers!
        10255: 'GV78803',            # was Adidas golf shoe!
        10236: 'CHANCLAS ADIDAS',    # had black PNG bars!
        10275: '1305457348',         # had 0 images!
        10270: 'TTTN2TZB00934',      # had pool lifestyle pic!
    }
    for pid, sku in fix_images_pids.items():
        if pid not in by_id:
            continue
        title = EXACT_TITLES[sku]
        q = SEARCH_QUERIES[sku]
        mids, _ = get_studio_media(sku, q, title, title.split()[0])
        payload = {'name': title}
        if mids:
            payload['images'] = mids
        r = requests.put(f"{WEB_API_URL}/products/{pid}", json=payload, auth=AUTH, timeout=25)
        print(f"  Re-imaged #{pid} ({sku}) -> imgs={len(mids)} title='{title[:45]}': {r.status_code}", flush=True)

    # Update clean titles for remaining #10195..#10279 that already have good images
    for pid, p in sorted(by_id.items()):
        if pid < 10195 or pid in fix_images_pids:
            continue
        sku = p.get('sku', '')
        if sku in EXACT_TITLES and p.get('name') != EXACT_TITLES[sku]:
            r = requests.put(f"{WEB_API_URL}/products/{pid}", json={'name': EXACT_TITLES[sku]}, auth=AUTH, timeout=20)
            print(f"  Updated title #{pid} ({sku}) -> '{EXACT_TITLES[sku][:50]}': {r.status_code}", flush=True)

    # 2. Deploy remaining complete small families + 16_ONSMBL SAYFI (stopping cleanly if SerpApi exhausts)
    print("\n=== STEP B: DEPLOY CAPS, SHORTS, UNDERWEAR, KIDS SHOES, SOCKS, WATCHES, BELTS, SETS ===", flush=True)
    local = get_local_catalog()
    by_raw = {(a.get('reference') or '').strip().upper(): a for a in local}
    wb = openpyxl.load_workbook(str(ROOT / 'GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx'), read_only=True, data_only=True)

    PRIORITY_SHEETS = [
        ('07_TARBOCH (Caps)', 27, 'Cap'),
        ('17_CHORT (Shorts)', 38, 'Shorts'),
        ('13_ONOS (Underwear)', 26, 'Underwear'),
        ('18_SP KIDS (Kids Shoes)', 28, 'Kids Shoes'),
        ('06_T9ACHAR (Socks)', 39, 'Socks'),
        ('15_MAGANAT (Watches)', 40, 'Watch'),
        ('19_SEMTA (Belts)', 30, 'Belt'),
        ('16_ONSMBL SAYFI (Sets)', 37, 'Set'),
    ]

    for sheet_name, cat_id, fam_label in PRIORITY_SHEETS:
        ws = wb[sheet_name]
        models = {}
        for idx, r in enumerate(ws.iter_rows(values_only=True)):
            if idx < 3 or not r or not isinstance(r[0], (int, float)):
                continue
            canon = str(r[2] or '').strip()
            desig = str(r[3] or '').strip().upper()
            taille = str(r[4] or 'TU').strip()
            bc_ex = str(r[5] or '').strip()
            a = by_raw.get(desig)
            if not a or float(a.get('stock_qty', 0)) < 1:
                continue
            price = float(a.get('price', 0) or r[6] or 0)
            bc = str(a.get('barcode') or bc_ex or '').strip()
            m = models.setdefault(canon, {'canon': canon, 'max_price': 0.0, 'sizes': [], 'barcodes': []})
            m['max_price'] = max(m['max_price'], price)
            if taille and taille not in m['sizes']: m['sizes'].append(taille)
            if bc and bc not in m['barcodes']: m['barcodes'].append(bc)

        for canon, m in models.items():
            ns = norm_sku(canon)
            ex = wc_by_norm.get(ns, [])
            if ex:
                p0 = ex[0]
                p_cats = {c['id'] for c in p0.get('categories', [])}
                if p0.get('images') and (cat_id in p_cats or p_cats & {19, 31, 33, 29, 22, 20}):
                    continue

            # Special clone of 1376700 images if 13767900 avoids burning extra SerpApi if identical model
            title = EXACT_TITLES.get(canon, f"{canon}")
            q = SEARCH_QUERIES.get(canon, canon)
            brand_hint = title.split()[0] if canon in EXACT_TITLES else ""

            mids, found_t = get_studio_media(canon, q, title, brand_hint)
            if not mids:
                print(f"  [STOP/SKIP NO-IMG] {sheet_name[:12]} | {canon} (SerpApi exhausted={SERP_STATE['exhausted']})", flush=True)
                continue
            if canon not in EXACT_TITLES and found_t:
                title = f"{found_t} | {canon}" if canon.lower() not in found_t.lower() else found_t

            price_str = str(int(m['max_price'])) if m['max_price'] > 0 else "0"
            status = "publish" if m['max_price'] > 0 else "draft"
            payload = {
                "name": title,
                "type": "simple",
                "regular_price": price_str,
                "sku": canon,
                "status": status,
                "categories": [{"id": cat_id}],
                "attributes": [{"name": "Taille", "visible": True, "variation": False, "options": m['sizes'] or ["TU"]}],
                "images": mids,
                "meta_data": [
                    {"key": "_gestcaisse_barcodes", "value": ", ".join(m['barcodes'])},
                    {"key": "_gestcaisse_family", "value": sheet_name},
                ]
            }
            if ex:
                r = requests.put(f"{WEB_API_URL}/products/{ex[0]['id']}", json=payload, auth=AUTH, timeout=25)
                act = f"UPD #{ex[0]['id']}"
            else:
                r = requests.post(f"{WEB_API_URL}/products", json=payload, auth=AUTH, timeout=25)
                act = f"NEW #{r.json().get('id')}" if r.ok else f"ERR {r.status_code}"
            print(f"  ✅ [{sheet_name[:12]}] {canon} -> {act} | {status} {price_str}DH | imgs={len(mids)} | {title[:48]}", flush=True)

    print(f"\n=== COMPLETED! SerpApi calls used in this run: {SERP_STATE['used']} | Exhausted: {SERP_STATE['exhausted']} ===", flush=True)

if __name__ == "__main__":
    main()

