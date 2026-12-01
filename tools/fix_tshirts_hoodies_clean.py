import os, sys, re, json, time, requests
from io import BytesIO
from pathlib import Path
from PIL import Image
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD
from backend.sync.local_reader import get_local_catalog
import qa_backend_service as qa

AUTH = (WP_USER, WP_APP_PASSWORD)

def clean_commercial_title(raw_title: str, brand: str, sku: str, family_hint: str = "") -> str:
    t = html_unescape(raw_title or "")
    # Remove store suffixes / junk
    t = re.sub(r'\s*[-|–|:]+\s*(Amazon.*|eBay.*|JD Sports.*|Foot Locker.*|Zalando.*|ASOS.*|KICKS CREW.*|GOAT.*|StockX.*|SHEIN.*|Foot-Store.*|AFEW.*|Sport Vision.*|FOOTY\.COM.*|Nike\s+\w+\s+Store.*|ASICS\s+.*Store.*|Under Armour®?\s+Official\s+Store.*|FREE\s+Shipping.*|Buy\s+Online.*)$', '', t, flags=re.I)
    t = re.sub(r'^(Buy\s+|Men\'s\s+adidas\s+)', '', t, flags=re.I)
    t = re.sub(r'\s*\|\s*' + re.escape(sku) + r'.*$', '', t, flags=re.I)
    t = re.sub(r'\s+', ' ', t).strip(" -|,.:")
    # Discard garbage / generic category titles
    bad_phrases = [
        'free shipping', 'official store', 'mens tops and t-shirts',
        "men's hoodies & sweatshirts", 'solaronics', 'ignition distributor',
        'diesel tractor', 'ford 221', 'bouncy tee', 'ανδρικό'
    ]
    if not t or len(t) < 6 or any(b in t.lower() for b in bad_phrases):
        base = f"{brand} {family_hint}".strip() if brand else (family_hint or "Apparel")
        return f"{base} | {sku}"
    if brand and brand.lower() not in t.lower() and not (brand == 'Jordan' and 'jordan' in t.lower()):
        t = f"{brand} {t}"
    if sku.lower() not in t.lower():
        t = f"{t} | {sku}"
    return t

def html_unescape(s):
    import html
    return html.unescape(s or '')

def serper_search_images_and_web(query: str, brand: str = "", style: str = "", color: str = ""):
    candidates = []
    web_title = ""
    # 1. Try Serper Web for clean title if needed
    if qa.SERPER_KEY:
        try:
            r_img = requests.post(
                "https://google.serper.dev/images",
                headers={"X-API-KEY": qa.SERPER_KEY, "Content-Type": "application/json"},
                json={"q": query, "num": 15, "gl": "us", "hl": "en"},
                timeout=15
            )
            if r_img.ok:
                for img in r_img.json().get("images", []):
                    u = img.get("imageUrl") or ""
                    tu = img.get("thumbnailUrl") or u
                    tit = img.get("title") or ""
                    src = img.get("source") or ""
                    if not u or any(b in u.lower() for b in qa.BAD_DOMAINS):
                        continue
                    sc = qa.score_candidate({'imageUrl': u, 'title': tit, 'source': src}, brand, style, color)
                    candidates.append({'url': u, 'thumb_url': tu, 'title': tit, 'source': src, 'score': sc})
        except Exception as e:
            print(f"  Serper image error ({query}): {e}")
    # 2. Fallback to SerpApi if Serper gave < 3 candidates
    if len(candidates) < 3 and qa.SERPAPI_KEY:
        try:
            r_s = requests.get(
                "https://serpapi.com/search.json",
                params={"engine": "google_images", "q": query, "api_key": qa.SERPAPI_KEY, "num": 15, "gl": "us", "hl": "en"},
                timeout=20
            )
            if r_s.ok:
                for img in r_s.json().get("images_results", []):
                    u = img.get("original") or ""
                    tu = img.get("thumbnail") or u
                    tit = img.get("title") or ""
                    src = img.get("source") or ""
                    if not u or any(b in u.lower() for b in qa.BAD_DOMAINS):
                        continue
                    sc = qa.score_candidate({'imageUrl': u, 'title': tit, 'source': src}, brand, style, color)
                    candidates.append({'url': u, 'thumb_url': tu, 'title': tit, 'source': src, 'score': sc})
        except Exception as e:
            print(f"  SerpApi error ({query}): {e}")
    candidates.sort(key=lambda x: x['score'], reverse=True)
    return candidates

def scrape_and_upload_studio_images(sku: str, query: str, brand: str, style: str = "", color: str = "", max_imgs: int = 3, title_hint: str = ""):
    cands = serper_search_images_and_web(query, brand, style, color)
    best_title = ""
    for c in cands:
        t = html_unescape(c.get('title', ''))
        if t and not any(b in t.lower() for b in ['free shipping', 'official store', 'solaronics', 'distributor', 'tractor', 'bouncy tee', 'ανδρικό']):
            best_title = t
            break

    uploaded = []
    slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
    now_ts = int(time.time())
    for c in cands[:10]:
        if len(uploaded) >= max_imgs:
            break
        raw = qa.robust_download_image(c['url'], c['thumb_url'])
        if not raw:
            continue
        try:
            pil_img = Image.open(BytesIO(raw))
            if min(pil_img.size) < 180:
                continue
            sq = qa.fit_on_square_canvas(pil_img, target_size=1200, padding_ratio=0.86)
            out = BytesIO()
            sq.save(out, format='JPEG', quality=92, optimize=True)
            mid, murl = qa.upload_wp_media(out.getvalue(), f"bb_fix_{slug}_{now_ts}_{len(uploaded)+1}.jpg", f"{title_hint or sku} #{len(uploaded)+1}")
            if mid:
                uploaded.append({'id': mid})
        except Exception:
            continue
    return uploaded, best_title

def main():
    print("=== FIXING T-SHIRTS (Cat 22) & HOODIES (Cat 20) + REMOVING SPORTSWEAR (21) ===")
    all_wc = []
    for page in range(1, 20):
        data = requests.get(f"{WEB_API_URL}/products", params={'per_page': 100, 'page': page, 'status': 'any'}, auth=AUTH, timeout=30).json()
        if not data or not isinstance(data, list):
            break
        all_wc.extend(data)
    by_id = {p['id']: p for p in all_wc}

    # 1. Strip Sportswear (21) from Pants (33) and valid Hoodies (20), keep only target category
    strip_sportswear_pants = [8549, 8493, 8486, 8472, 2413]
    for pid in strip_sportswear_pants:
        if pid in by_id:
            r = requests.put(f"{WEB_API_URL}/products/{pid}", json={'categories': [{'id': 33}]}, auth=AUTH, timeout=20)
            print(f"  Pants {pid} -> stripped Sportswear (21): {r.status_code}")

    # 2. Specific Hoodies (20) that only had extra Sportswear (21) or Underwear (26) -> keep strictly [20]
    tracksuit_ids = {7021, 842, 827, 770, 263}
    ss_top_ids = {6516, 6513, 6509}
    zero_stock_ids = {6551}  # 6003001-289 (q=0, p=0)

    for p in all_wc:
        pid = p['id']
        cat_ids = [c['id'] for c in p.get('categories', [])]
        if 20 in cat_ids and pid not in tracksuit_ids and pid not in ss_top_ids and pid not in zero_stock_ids:
            if len(cat_ids) > 1:
                r = requests.put(f"{WEB_API_URL}/products/{pid}", json={'categories': [{'id': 20}]}, auth=AUTH, timeout=20)
                print(f"  Hoodie {pid} ({p['sku']}) -> strictly Cat 20: {r.status_code}")

    # 3. Draft zero-stock 6551
    if 6551 in by_id and by_id[6551]['status'] == 'publish':
        r = requests.put(f"{WEB_API_URL}/products/6551", json={'status': 'draft'}, auth=AUTH, timeout=20)
        print(f"  Drafted zero-stock 6551 (6003001-289): {r.status_code}")

    # 4. Move 5 Tracksuits from Cat 20 -> Cat 35 (Tracksuits) & fix misbranded titles
    tracksuit_fixes = {
        7021: ("Nike Sportswear Tracksuit | HV6521-379", None),
        842:  ("ASICS Sport Full Zip Hoodie Jacket (Piedmont Grey Heather) | 2031F251 020", None),
        827:  ("ASICS Sport Full Zip Hoodie Jacket (Performance Black) | 2031F145 001", None),
        770:  ("Under Armour UA Twister Track Jacket | 1379875 AVY 044", None),
        263:  ("Nike Sportswear Tracktop Jacket | FN0257-437", None),
    }
    for pid, (new_name, _) in tracksuit_fixes.items():
        if pid in by_id:
            r = requests.put(f"{WEB_API_URL}/products/{pid}", json={'categories': [{'id': 35}], 'name': new_name}, auth=AUTH, timeout=20)
            print(f"  Moved Tracksuit {pid} -> Cat 35 + renamed '{new_name}': {r.status_code}")

    # 5. Move 3 ASICS Short Sleeve Tops from Cat 20 (Hoodies) -> Cat 22 (T-Shirts)
    ss_top_fixes = {
        6516: "ASICS Icon Short Sleeve Top | 2011D239 601",
        6513: "ASICS Icon Short Sleeve Top | 2011D239 402",
        6509: "ASICS Core Short Sleeve Top | 2011D221 600",
    }
    for pid, new_name in ss_top_fixes.items():
        if pid in by_id:
            r = requests.put(f"{WEB_API_URL}/products/{pid}", json={'categories': [{'id': 22}], 'name': new_name}, auth=AUTH, timeout=20)
            print(f"  Moved ASICS SS Top {pid} -> Cat 22 (T-Shirts): {r.status_code}")

    # 6. Fix ID=4526 (IB6480-006): Verify brand & keep only in Cat 20 (Hoodies)
    if 4526 in by_id:
        imgs_4526, tit_4526 = scrape_and_upload_studio_images("IB6480-006", "Nike IB6480-006", "Nike", "IB6480", "006", max_imgs=3, title_hint="Nike Fleece Sweatshirt IB6480-006")
        clean_t = clean_commercial_title(tit_4526, "Nike", "IB6480-006", "Sportswear Fleece Sweatshirt")
        payload = {'categories': [{'id': 20}], 'name': clean_t}
        if imgs_4526:
            payload['images'] = imgs_4526
        r = requests.put(f"{WEB_API_URL}/products/4526", json=payload, auth=AUTH, timeout=25)
        print(f"  Fixed 4526 (IB6480-006) -> Cat 20 '{clean_t}' imgs={len(imgs_4526)}: {r.status_code}")

    # 7. Fix ID=721 (IM1436-010): Move from Cat 22 (T-Shirts) -> Cat 32 (Vests) and scrape Vest photos/title
    if 721 in by_id:
        imgs_721, tit_721 = scrape_and_upload_studio_images("IM1436-010", "Nike IM1436-010 vest", "Nike", "IM1436", "010", max_imgs=3, title_hint="Nike Sportswear Vest IM1436-010")
        clean_t = clean_commercial_title(tit_721, "Nike", "IM1436-010", "Sportswear Sleeveless Vest")
        payload = {'categories': [{'id': 32}], 'name': clean_t, 'status': 'publish'}
        if imgs_721:
            payload['images'] = imgs_721
        r = requests.put(f"{WEB_API_URL}/products/721", json=payload, auth=AUTH, timeout=25)
        print(f"  Moved & fixed 721 (IM1436-010) -> Cat 32 (Vests) '{clean_t}' imgs={len(imgs_721)}: {r.status_code}")

    # 8. Fix typo/garbage scraped T-Shirts & Hoodies (re-scrape real images & clean commercial titles)
    rescrape_targets = [
        # (pid, sku, search_query, brand, fallback_family, force_reimage)
        (4843, "2011D3221-302", "ASICS 2011D221 302 t-shirt", "ASICS", "Core Short Sleeve Top", True),
        (4839, "2011D2390-601", "ASICS 2011D239 601 t-shirt", "ASICS", "Icon Short Sleeve Top", True),
        (4667, "132915-001", "Under Armour 1382915 001 t-shirt", "Under Armour", "Foundation Short Sleeve T-Shirt", True),
        (1874, "1321438", "Under Armour 1321438 jacket hoodie", "Under Armour", "Storm Fleece Hoodie Jacket", True),
        (6482, "138319AVY432", "Under Armour 1383119 432 hoodie", "Under Armour", "Fleece Hoodie", True),
        (6469, "13779761 410", "Under Armour 1379761 410 hoodie", "Under Armour", "Fleece Hoodie", True),
        (6405, "12379742 625", "Under Armour 1379742 625 hoodie", "Under Armour", "Fleece Hoodie", True),
        (6491, "1388544-035", "Under Armour 1388544 035 hoodie", "Under Armour", "Sportswear Hoodie", False),
        (6475, "1378594 AVY 025", "Under Armour 1378594 025 hoodie", "Under Armour", "Fleece Pullover Hoodie", False),
        (6445, "1376795-025", "Under Armour 1376795 025 hoodie", "Under Armour", "Sportswear Hoodie", False),
        (6431, "1376700-452", "Under Armour 1376700 452 hoodie", "Under Armour", "Rival Fleece Hoodie", False),
    ]
    for pid, sku, sq, brand, fam_hint, force_img in rescrape_targets:
        if pid not in by_id:
            continue
        imgs, found_t = scrape_and_upload_studio_images(sku, sq, brand, max_imgs=3, title_hint=f"{brand} {sku}")
        new_t = clean_commercial_title(found_t, brand, sku, fam_hint)
        payload = {'name': new_t}
        if imgs and (force_img or len(by_id[pid].get('images', [])) == 0):
            payload['images'] = imgs
        r = requests.put(f"{WEB_API_URL}/products/{pid}", json=payload, auth=AUTH, timeout=25)
        print(f"  Re-scraped {pid} ({sku}) -> '{new_t}' (imgs_updated={bool(payload.get('images'))}): {r.status_code}")

    # 9. Clean remaining dirty titles (keep existing images)
    title_cleanups = {
        6530: "ASICS Icon Jacket | 2011D456",
        1532: "Nike Sportswear City Pullover Hoodie | HJ7426-100",
        4866: "Jordan Brand Flight Graphic T-Shirt | HJ2929-091",
        4550: "Under Armour Evolution Logo Graphic T-Shirt | 1390165-001-SM",
        4329: "Under Armour Speed Stride Graphic T-Shirt | 1369743-840",
        4323: "Under Armour Logo Graphic T-Shirt | 13767781-847",
    }
    for pid, cname in title_cleanups.items():
        if pid in by_id:
            r = requests.put(f"{WEB_API_URL}/products/{pid}", json={'name': cname}, auth=AUTH, timeout=20)
            print(f"  Title cleaned {pid} -> '{cname}': {r.status_code}")

    print("=== DONE CLEANING T-SHIRTS & HOODIES ===")

if __name__ == "__main__":
    main()

