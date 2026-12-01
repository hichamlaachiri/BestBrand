import os, sys, re, json, time, requests
from io import BytesIO
from pathlib import Path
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

def try_ua_scene7(style: str, color: str):
    if not style or not color or len(style) != 7 or len(color) != 3:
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
            r = requests.get(pat, timeout=10)
            if r.ok and len(r.content) > 4000:
                found.append(r.content)
        except Exception:
            pass
    return found

def upload_studio(raw_bytes_list, sku, title, force_whiten=False):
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
            if force_whiten:
                sq = qa.hybrid_studio_whiten_pil(pil_img, target_size=1200, padding_ratio=0.90, force_rembg=True)
            else:
                sq = qa.fit_on_square_canvas(pil_img, target_size=1200, padding_ratio=0.86)
            out = BytesIO()
            sq.save(out, format='JPEG', quality=92, optimize=True)
            mid, _ = qa.upload_wp_media(out.getvalue(), f"bb_hd2_{slug}_{now_ts}_{len(uploaded)+1}.jpg", f"{title} #{len(uploaded)+1}")
            if mid:
                uploaded.append({'id': mid})
        except Exception:
            continue
    return uploaded

def norm_sku(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

def main():
    # 1. Whiten black-bg / black-bar slides (#10236, #10255, #10266)
    print("=== 1. FIXING DARK-BACKGROUND SLIDE THUMBNAILS (#10236, #10255, #10266) ===", flush=True)
    for pid in [10236, 10255, 10266]:
        p = requests.get(f"{WEB_API_URL}/products/{pid}", auth=AUTH, timeout=15).json()
        imgs = p.get('images', [])
        if not imgs:
            continue
        new_imgs = []
        for idx_i, im_obj in enumerate(imgs):
            raw = requests.get(im_obj['src'], timeout=12).content
            pil = Image.open(BytesIO(raw)).convert('RGB')
            arr = np.array(pil)
            # If borders/corners are dark (< 90 brightness), remove background with rembg -> crisp white studio!
            corners_mean = np.mean([arr[5, 5], arr[5, -6], arr[-6, 5], arr[-6, -6]])
            if corners_mean < 120:
                mids = upload_studio([raw], f"{p['sku']}_{idx_i}", p['name'], force_whiten=True)
                if mids:
                    new_imgs.append(mids[0])
                else:
                    new_imgs.append({'id': im_obj['id']})
            else:
                new_imgs.append({'id': im_obj['id']})
        # Put brightest/cleanest image first if #10266 has better angle at index 1/2
        if pid == 10266 and len(new_imgs) >= 2:
            new_imgs = new_imgs[1:] + [new_imgs[0]]
        r = requests.put(f"{WEB_API_URL}/products/{pid}", json={'images': new_imgs}, auth=AUTH, timeout=20)
        print(f"  Fixed #{pid} ({p['sku']}): {r.status_code}", flush=True)

    # 2. Clean Set titles (#10377..#10420)
    set_title_fixes = {
        10377: 'Under Armour UA Tech Jacquard Set | 1390444 AVY 402 XLB',
        10380: 'Under Armour UA Vanish Seamless Set | 6010603-338-',
        10384: "Nike Miler Run Energy Dri-FIT Set | HJ3564-010",
        10388: 'Adidas Train Essentials Set | JC5193',
        10392: 'Adidas Own The Run Set | JX2243',
        10396: 'Nike Dri-FIT Summer Set Royal Blue | ONOMBLE SAYFI 8',
        10400: 'Nike Dri-FIT Summer Set Midnight Blue | ONSBEL NIKE 550',
        10404: 'ASICS Sportswear Summer Set | ONSOMBLE ASICS 1',
        10408: 'New Balance Sportswear Summer Set | ONSOMBLE NEW BALNCE 1',
        10412: 'Lacoste Big Logo Summer Set | TH1218 IN 001',
        10416: 'Adidas Basic 3-Stripes Tracksuit Set | USN ADIDAS',
        10420: 'Under Armour Tech Textured Summer Set | USOBEL PROMO 650',
    }
    for pid, tit in set_title_fixes.items():
        r = requests.get(f"{WEB_API_URL}/products/{pid}", auth=AUTH, timeout=10)
        if r.ok:
            requests.put(f"{WEB_API_URL}/products/{pid}", json={'name': tit}, auth=AUTH, timeout=15)
            print(f"  Cleaned set title #{pid}", flush=True)

    # 3. Retry timed-out high-priority items (RC3014 000 Belt, 1390394 AVY 539 Shorts, 6001566-804 Set, MT51801-DY2 Set)
    acc = requests.get("https://serpapi.com/account.json", params={"api_key": qa.SERPAPI_KEY}, timeout=10).json()
    left = acc.get('plan_searches_left', 0)
    print(f"\n=== 2. SERPAPI RETRY (Remaining={left}) ===", flush=True)

    all_wc = []
    for pg in range(1, 25):
        d = requests.get(f"{WEB_API_URL}/products", params={'per_page': 100, 'page': pg, 'status': 'any'}, auth=AUTH, timeout=25).json()
        if not d or not isinstance(d, list): break
        all_wc.extend(d)
    wc_norms = {norm_sku(p.get('sku', '')): p for p in all_wc if p.get('sku')}

    retries = [
        ('RC3014 000', 30, 'Lacoste Men Engraved Plate Reversible Leather Belt | RC3014 000', 'Lacoste RC3014 belt', '400', ['TU'], ['3617070990734'], '19_SEMTA (Belts)'),
        ('1390394 AVY 539', 38, 'Under Armour UA Sportstyle Fleece Shorts | 1390394 AVY 539', 'Under Armour 1390394 539', '400', ['L'], ['197779868112'], '17_CHORT (Shorts)'),
        ('6001566-804', 37, 'Under Armour Boys Knit Tracksuit Set | 6001566-804', 'Under Armour 6001566 804', '750', ['S'], ['198633002031'], '16_ONSMBL SAYFI (Sets)'),
        ('MT51801-DY2', 37, 'New Balance Sport Short Sleeve Set | MT51801-DY2', 'New Balance MT51801', '650', ['S'], ['198689292288'], '16_ONSMBL SAYFI (Sets)'),
    ]
    for sku, cid, tit, q, price, sizes, bcs, sheet in retries:
        if norm_sku(sku) in wc_norms:
            continue
        raws = []
        if 'Under Armour' in tit:
            m_ua = re.search(r'(\d{7})[\s\-]*(\d{3})', q)
            if m_ua:
                raws = try_ua_scene7(m_ua.group(1), m_ua.group(2))
        if not raws and left > 0:
            try:
                rs = requests.get("https://serpapi.com/search.json", params={"engine": "google_images", "q": q, "api_key": qa.SERPAPI_KEY, "num": 12, "gl": "us", "hl": "en"}, timeout=35)
                if rs.ok:
                    left -= 1
                    for it in rs.json().get("images_results", [])[:10]:
                        if len(raws) >= 3: break
                        raw = qa.robust_download_image(it.get("original") or "", it.get("thumbnail") or "")
                        if raw: raws.append(raw)
            except Exception as e:
                print(f"  Retry err {sku}: {e}", flush=True)
        mids = upload_studio(raws, sku, tit)
        if mids:
            payload = {
                "name": tit, "type": "simple", "regular_price": price, "sku": sku,
                "status": "publish", "categories": [{"id": cid}],
                "attributes": [{"name": "Taille", "visible": True, "variation": False, "options": sizes}],
                "images": mids,
                "meta_data": [{"key": "_gestcaisse_barcodes", "value": ", ".join(bcs)}, {"key": "_gestcaisse_family", "value": sheet}]
            }
            pr = requests.post(f"{WEB_API_URL}/products", json=payload, auth=AUTH, timeout=25)
            print(f"  ✅ Retried {sku} -> #{pr.json().get('id')} imgs={len(mids)}", flush=True)
        else:
            print(f"  ❌ Retry skipped {sku} (no imgs)", flush=True)

    # 4. Deploy FREE Under Armour Scene7 Tracksuits (0 SerpApi credits!)
    print("\n=== 3. DEPLOYING FREE UNDER ARMOUR SCENE7 TRACKSUITS (01_CHANDAL COMPLI) ===", flush=True)
    local = get_local_catalog()
    by_raw = {(a.get('reference') or '').strip().upper(): a for a in local}
    wb = openpyxl.load_workbook(str(ROOT / 'GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx'), read_only=True, data_only=True)
    tr_models = {}
    for idx, r in enumerate(wb['01_CHANDAL COMPLI (Tracksuits)'].iter_rows(values_only=True)):
        if idx < 3 or not r or not isinstance(r[0], (int, float)): continue
        canon = str(r[2] or '').strip()
        desig = str(r[3] or '').strip().upper()
        a = by_raw.get(desig)
        if not a or float(a.get('stock_qty', 0)) < 1: continue
        p = float(a.get('price', 0) or r[6] or 0)
        if p <= 0: continue
        m = tr_models.setdefault(canon, {'price': 0.0, 'sizes': [], 'bcs': []})
        m['price'] = max(m['price'], p)
        sz = str(r[4] or 'TU').strip()
        bc = str(a.get('barcode') or r[5] or '').strip()
        if sz and sz not in m['sizes']: m['sizes'].append(sz)
        if bc and bc not in m['bcs']: m['bcs'].append(bc)

    ua_deployed = 0
    for canon, m in tr_models.items():
        if norm_sku(canon) in wc_norms:
            continue
        clean = re.sub(r'\b(AVY|NXG|XLBY?|MD|SM)\b', ' ', canon, flags=re.I)
        clean = clean.replace('1387372 0348', '1387372 348').replace('137694 025', '1376794 025')
        m_ua = re.search(r'(\d{7})[\s\-]*(\d{3})', clean)
        if not m_ua:
            continue
        st, col = m_ua.group(1), m_ua.group(2)
        if not st.startswith(('13', '600', '601')):
            continue
        raws = try_ua_scene7(st, col)
        if not raws:
            continue
        tit = f"Under Armour Sportswear Tracksuit | {canon}"
        mids = upload_studio(raws, canon, tit)
        if mids:
            payload = {
                "name": tit, "type": "simple", "regular_price": str(int(m['price'])), "sku": canon,
                "status": "publish", "categories": [{"id": 35}],
                "attributes": [{"name": "Taille", "visible": True, "variation": False, "options": m['sizes'] or ["TU"]}],
                "images": mids,
                "meta_data": [{"key": "_gestcaisse_barcodes", "value": ", ".join(m['bcs'])}, {"key": "_gestcaisse_family", "value": "01_CHANDAL COMPLI (Tracksuits)"}]
            }
            pr = requests.post(f"{WEB_API_URL}/products", json=payload, auth=AUTH, timeout=25)
            if pr.ok:
                ua_deployed += 1
                print(f"  ✅ Scene7 Tracksuit {canon} -> #{pr.json().get('id')} ({int(m['price'])}DH, imgs={len(mids)})", flush=True)
    print(f"Scene7 UA Tracksuits deployed: {ua_deployed}", flush=True)

if __name__ == "__main__":
    main()

