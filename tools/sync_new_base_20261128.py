import os
import sys
import re
import json
import time
import hashlib
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
import requests
from PIL import Image
import numpy as np
import urllib3

urllib3.disable_warnings()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT, ".env"), override=True)

import backend.config as cfg

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL
WP_BASE = cfg.WEB_API_URL.replace("/wc/v3", "/wp/v2")
MEDIA_URL = f"{WP_BASE}/media"

SERPAPI_KEYS = [
    k for k in [
        os.getenv("SERPAPI_API_KEY", "").strip(),
        os.getenv("SERPAPI_API_KEY_BACKUP", "").strip(),
        "911a882692ce5feec231f78277b076d45e2f87aa5d0c06a9d77fab042496d3d1",
    ] if k
]
# Deduplicate preserving order
SERPAPI_KEYS = list(dict.fromkeys(SERPAPI_KEYS))

PRIORITY_DOMAINS = [
    "static.nike.com", "nike.com", "underarmour.scene7.com", "underarmour.com",
    "nb.scene7.com", "newbalance.com", "assets.adidas.com", "adidas.com",
    "images.asics.com", "asics.com", "zalando", "jdsports", "footlocker",
    "snipes", "bstn.com", "kickz.com", "top4running", "sportisimo",
    "stockx", "goat.com", "farfetch", "asos.com"
]
BAD_DOMAINS = [
    "ebay.", "poshmark.", "mercari.", "depop.", "grailed.", "etsy.",
    "pinterest.", "lookastic", "aliexpress", "dhgate", "shutterstock", "istock", "tiktok."
]

FAMILY_TO_WC_CAT = {
    1: 35,   # CHANDAL COMPLI -> Tracksuits
    2: 20,   # CAPOTCHA -> Hoodies
    3: 33,   # PANTALON -> Pants
    4: 31,   # SACK -> Bags
    5: 41,   # MALETA -> Suitcases
    6: 39,   # T9ACHAR -> Socks
    7: 27,   # TARBOCH -> Caps
    8: 19,   # SPERDINA -> Sneakers
    9: 29,   # KASSADORA -> Jackets
    10: 32,  # JELY -> Vests
    11: 22,  # TSHRT -> T-Shirts
    12: 36,  # PARFUM -> Perfumes
    13: 26,  # ONOS -> Underwear
    14: 34,  # CHANCLAS -> Chanclas & Slides
    15: 40,  # MAGANAT -> Watches
    16: 37,  # ONSMBL SAYFI -> Summer Sets
    17: 38,  # CHORT -> Shorts
    18: 28,  # SP KIDS -> Kids Shoes
    19: 30,  # SEMTA -> Belts
}


def norm_sku(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def sort_size(sz: str):
    s = str(sz).strip().upper()
    order_map = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5, "XXL": 6, "2XL": 6, "3XL": 7, "TU": 999, "UNIQUE": 999}
    if s in order_map:
        return (0, order_map[s], s)
    m = re.match(r"^(\d+(?:[.,]\d+)?)", s)
    if m:
        num = float(m.group(1).replace(",", "."))
        return (1, num, s)
    return (2, 0, s)


def infer_brand_and_query(sku: str, fam_id: int) -> tuple[str, list[str], str]:
    s = sku.strip().upper()
    fam_kw = {
        1: "tracksuit", 2: "hoodie", 3: "pants", 4: "bag", 5: "duffel bag",
        7: "cap", 8: "shoes", 9: "jacket", 10: "vest", 11: "t-shirt"
    }.get(fam_id, "")
    fam_label = {
        1: "Tracksuit", 2: "Hoodie", 3: "Pants", 4: "Bag", 5: "Bag",
        7: "Cap", 8: "Sneakers", 9: "Jacket", 10: "Vest", 11: "T-Shirt"
    }.get(fam_id, "Sportswear")

    brand = ""
    hyphen_sku = re.sub(r"\s+", "-", s)

    if re.match(r"^(600\d{4}|13\d{5})", s):
        brand = "Under Armour"
        parts = s.split()
        if len(parts) == 2:
            q_main = f"Under Armour {parts[0]}-{parts[1]}"
            q_alt = f"Under Armour {parts[0]} {fam_kw}".strip()
            return brand, [q_main, q_alt], f"Under Armour {fam_label} {parts[0]}-{parts[1]}"
    elif s.startswith("553558"):
        brand = "Jordan"
        return brand, [f"Air Jordan 1 Low {hyphen_sku}", f"Jordan {hyphen_sku}"], f"Air Jordan 1 Low {hyphen_sku}"
    elif re.match(r"^(U1906|M1906|U9060|U574|MT|MS|BB|NB)", s):
        brand = "New Balance"
        sub = "1906R" if "1906" in s else ("9060" if "9060" in s else "")
        return brand, [f"New Balance {sub} {s}".strip(), f"New Balance {s}"], f"New Balance {sub} {s}".strip()
    elif re.match(r"^(GT|GZ|IF|IG|IH0|IY|JI|JJ|HR)\d", s) and len(re.sub(r"[^A-Z0-9]", "", s)) == 6:
        brand = "Adidas"
        return brand, [f"Adidas {s} {fam_kw}".strip(), f"Adidas {s}"], f"Adidas {fam_label} {s}"
    elif re.match(r"^3M[EG]", s):
        brand = "On Running"
        return brand, [f"On Running {s}", f"{s} shoe"], f"On Cloud {s}"
    elif re.match(r"^(DD|DM|DR|DX|FB|FD|FJ|FN|FQ|FV|FZ|HF|HJ|HM|HQ|HV|IB|IH|IM|IO|IQ|IR|IZ)[0-9]{4}", s):
        brand = "Nike"
        return brand, [f"Nike {hyphen_sku}", f"Nike {hyphen_sku.split('-')[0]} {fam_kw}".strip()], f"Nike {fam_label} {hyphen_sku}"

    return brand, [f"{s} {fam_kw}".strip(), s], f"{brand} {fam_label} {s}".strip()


def clean_studio_image(raw_bytes: bytes, target_size: int = 1200) -> bytes | None:
    try:
        im = Image.open(BytesIO(raw_bytes))
        if im.width < 220 or im.height < 220:
            return None
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            rgba = im.convert("RGBA")
            white_bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            im = Image.alpha_composite(white_bg, rgba).convert("RGB")
        elif im.mode != "RGB":
            im = im.convert("RGB")

        arr = np.array(im)
        h, w, _ = arr.shape
        # Trim excess pure-white margins if present so product is nicely framed
        non_white = np.any(arr < 246, axis=2)
        if np.any(non_white):
            ys, xs = np.where(non_white)
            # Only crop if subject isn't tiny noise
            if (ys.max() - ys.min()) > h * 0.25 and (xs.max() - xs.min()) > w * 0.25:
                im = im.crop((int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)))

        cw, ch = im.size
        max_side = int(target_size * 0.88)
        scale = min(max_side / cw, max_side / ch)
        nw, nh = max(1, int(cw * scale)), max(1, int(ch * scale))
        resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (target_size, target_size), (255, 255, 255))
        canvas.paste(resized, ((target_size - nw) // 2, (target_size - nh) // 2))

        out = BytesIO()
        canvas.save(out, format="JPEG", quality=90, optimize=True)
        return out.getvalue()
    except Exception:
        return None


def download_image(url: str, thumb_url: str = "") -> bytes | None:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    }
    for candidate_url in [url, thumb_url]:
        if not candidate_url:
            continue
        try:
            r = requests.get(candidate_url, headers=headers, verify=False, timeout=12)
            if r.ok and len(r.content) > 3500:
                cleaned = clean_studio_image(r.content, target_size=1200)
                if cleaned:
                    return cleaned
        except Exception:
            pass
    return None


def serpapi_search_images(queries: list[str]) -> list[dict]:
    for q in queries:
        for key in SERPAPI_KEYS:
            try:
                r = requests.get(
                    "https://serpapi.com/search.json",
                    params={
                        "engine": "google_images",
                        "q": q,
                        "num": 15,
                        "gl": "us",
                        "hl": "en",
                        "api_key": key,
                    },
                    timeout=18,
                )
                if r.status_code in (401, 403, 429):
                    continue
                if r.ok:
                    data = r.json()
                    if "error" in data and not data.get("images_results"):
                        continue
                    imgs = data.get("images_results") or []
                    if imgs:
                        return imgs
            except Exception as e:
                print(f"    ⚠️ SerpApi error on '{q}': {e}")
    return []


def score_img_result(im: dict, brand: str, sku: str) -> int:
    u = (im.get("original") or "").lower()
    src = (im.get("source") or "").lower()
    t = (im.get("title") or "").lower()
    if not u or any(b in u or b in src for b in BAD_DOMAINS):
        return -999
    score = 0
    for d in PRIORITY_DOMAINS:
        if d in u or d in src:
            score += 50
            break
    if brand and (brand.lower() in t or brand.lower() in src or brand.lower() in u):
        score += 20
    sku_parts = [p.lower() for p in re.split(r"[\s\-_]+", sku) if len(p) >= 3]
    if sku_parts and sku_parts[0] in (t + " " + u):
        score += 35
    if len(sku_parts) > 1 and sku_parts[1] in (t + " " + u):
        score += 20
    w = int(im.get("original_width") or 0)
    h = int(im.get("original_height") or 0)
    if w >= 600 and h >= 600:
        score += 15
    return score


def clean_scraped_title(raw_title: str, fallback_title: str, brand: str, sku: str) -> str:
    t = re.sub(r"\s+", " ", str(raw_title or "")).strip()
    # Strip store suffixes after | or -
    t = re.split(r"\s+[\|–—]\s+|\s+-\s+(?:Buy|Shop|Official|JD|Zalando|Foot|ASOS|StockX|GOAT|eBay|Amazon)", t, flags=re.I)[0].strip()
    t = re.sub(r"(?i)(free shipping|official store|in stock|best price|buy online|at amazon|mens|men's)\s*", "", t).strip()
    if len(t) < 6 or len(t) > 85 or not any(c.isalpha() for c in t):
        return fallback_title
    if brand and brand.lower() not in t.lower():
        t = f"{brand} {t}"
    return t.strip(" -|•,.")


def upload_wp_media(img_bytes: bytes, filename: str, title: str):
    headers = {
        "Content-Type": "image/jpeg",
        "Content-Disposition": f'attachment; filename="{filename}"',
        "User-Agent": "Mozilla/5.0",
    }
    for attempt in range(2):
        try:
            r = requests.post(MEDIA_URL, auth=AUTH, headers=headers, data=img_bytes, verify=False, timeout=35)
            if r.status_code in (200, 201):
                m = r.json()
                return m["id"], m["source_url"]
        except Exception as e:
            if attempt == 1:
                print(f"      ⚠️ WP upload failed ({filename}): {e}")
            time.sleep(1)
    return None, None


def scrape_3_images_and_title(sku: str, fam_id: int) -> tuple[list[int], str]:
    brand, queries, fallback_title = infer_brand_and_query(sku, fam_id)
    results = serpapi_search_images(queries)
    scored = []
    for im in results:
        sc = score_img_result(im, brand, sku)
        if sc > -100:
            scored.append((sc, im))
    scored.sort(key=lambda x: -x[0])

    best_title = fallback_title
    for _, im in scored[:5]:
        cand_t = im.get("title") or ""
        if len(cand_t) >= 8:
            best_title = clean_scraped_title(cand_t, fallback_title, brand, sku)
            break

    chosen_bytes = []
    seen_hashes = set()
    seen_urls = set()
    for _, im in scored:
        if len(chosen_bytes) >= 3:
            break
        u = im.get("original") or ""
        th = im.get("thumbnail") or ""
        if u in seen_urls:
            continue
        seen_urls.add(u)
        b = download_image(u, th)
        if not b:
            continue
        # Visual deduplication by downscaled grayscale signature
        try:
            small = Image.open(BytesIO(b)).convert("L").resize((16, 16))
            sig = hashlib.md5(small.tobytes()).hexdigest()
        except Exception:
            sig = hashlib.md5(b).hexdigest()
        if sig in seen_hashes:
            continue
        seen_hashes.add(sig)
        chosen_bytes.append(b)

    media_ids = []
    safe_sku = re.sub(r"[^A-Za-z0-9]+", "_", sku).strip("_")
    for idx, img_b in enumerate(chosen_bytes[:3], 1):
        mid, _ = upload_wp_media(img_b, f"{safe_sku}_{idx}_{int(time.time())}.jpg", best_title)
        if mid:
            media_ids.append(mid)

    return media_ids, best_title


def main():
    t_start = time.time()
    print("=" * 72)
    print("  🚀 SYNCHRONISATION COMPLETE NEW BASE (28/11) + SERPAPI 3 IMAGES/MODEL")
    print("=" * 72)

    stock_map = json.load(open(os.path.join(ROOT, "frontend", "public", "caisse_stock.json"), "r", encoding="utf-8"))
    sku_map = json.load(open(os.path.join(ROOT, "frontend", "public", "caisse_sku_map.json"), "r", encoding="utf-8"))
    diff_data = json.load(open(r"C:\Users\Dell\.gemini\antigravity\brain\b12ad639-f4aa-4c69-9950-6495a903cecc\scratch\new_base_diff.json", "r", encoding="utf-8"))

    # Price changes map from NEW BASE diff (canonical model -> new price)
    price_updates_by_norm = {}
    for pc in diff_data.get("price_changes", []):
        if pc["new_price"] > 0:
            price_updates_by_norm[norm_sku(pc["model"])] = str(int(round(pc["new_price"])))

    anomalies_norms = set()
    anom_path = os.path.join(ROOT, "frontend", "public", "caisse_anomalies.json")
    if os.path.exists(anom_path):
        for a in json.load(open(anom_path, "r", encoding="utf-8")):
            if a.get("sku"):
                anomalies_norms.add(norm_sku(a["sku"]))

    # 1. Fetch all existing WooCommerce products
    print("[1/3] Chargement de tous les produits WooCommerce...")
    all_wc = []
    pg = 1
    while True:
        r = requests.get(f"{WC_URL}/products?per_page=100&page={pg}&status=any", auth=AUTH, verify=False, timeout=25)
        batch = r.json() if r.ok else []
        if not batch:
            break
        all_wc.extend(batch)
        if len(batch) < 100:
            break
        pg += 1
    print(f"  -> {len(all_wc)} produits chargés.")

    # Track NEW badge models strictly for this NEW BASE (28/11) arrival!
    brand_new_norms = {norm_sku(x["model"]) for x in diff_data["brand_new_models"] if x["total_qty"] >= 1}
    restocked_new_norms = {norm_sku(x["model"]) for x in diff_data["restocked_models"] if x["new_qty"] >= 1}
    new_badge_norms = brand_new_norms | restocked_new_norms

    new_arrivals_out = {}

    # Sync all existing WC products
    updates = []
    seen_pub_norms = set()
    covered_wc_norms = set()
    sync_stats = {"kept_pub": 0, "republished": 0, "drafted_rupture": 0, "sizes_updated": 0, "prices_updated": 0}

    for p in all_wc:
        pid = p["id"]
        sku = (p.get("sku") or "").strip().upper()
        n_sku = norm_sku(sku)
        if n_sku.startswith("ART") and len(n_sku) > 6:
            n_sku = n_sku[3:]

        meta_dict = {m.get("key"): m.get("value") for m in (p.get("meta_data") or []) if isinstance(m, dict)}
        merged_raw = meta_dict.get("_merged_skus", "")
        merged_list = [s.strip().upper() for s in str(merged_raw).split(",") if s.strip()]
        all_model_keys = list(dict.fromkeys([sku] + merged_list))

        for mk in all_model_keys:
            if norm_sku(mk):
                covered_wc_norms.add(norm_sku(mk))

        if any(norm_sku(mk) in anomalies_norms for mk in all_model_keys):
            if p.get("status") != "draft":
                updates.append({"id": pid, "status": "draft"})
            continue

        # Aggregate stock & sizes across canonical + merged SKUs (avoiding double counting same canonical)
        seen_canons = set()
        total_qty = 0.0
        merged_sizes_qty = {}
        for mk in all_model_keys:
            m_norm = norm_sku(mk)
            m_info = sku_map.get(mk) or sku_map.get(m_norm)
            canon_key = m_info["canonical_parent"] if m_info else m_norm
            if canon_key in seen_canons:
                continue
            seen_canons.add(canon_key)
            st = stock_map.get(mk) or stock_map.get(m_norm) or stock_map.get(canon_key)
            if st:
                total_qty += float(st.get("total_qty") or 0.0)
                for sz, q in (st.get("sizes") or {}).items():
                    merged_sizes_qty[sz] = merged_sizes_qty.get(sz, 0.0) + float(q or 0.0)

        curr_status = p.get("status", "publish")
        has_images = len(p.get("images") or []) >= 1

        if total_qty >= 1.0 and has_images:
            if n_sku in seen_pub_norms:
                if curr_status != "draft":
                    updates.append({"id": pid, "status": "draft"})
                continue
            seen_pub_norms.add(n_sku)

            payload = {"id": pid}
            changed = False

            if curr_status != "publish":
                payload["status"] = "publish"
                sync_stats["republished"] += 1
                changed = True
            else:
                sync_stats["kept_pub"] += 1

            in_stock_sizes = sorted(
                [sz for sz, q in merged_sizes_qty.items() if q >= 1.0 and sz.upper() not in ("UNIQUE", "")],
                key=sort_size,
            )
            existing_attrs = p.get("attributes") or []
            curr_opts = existing_attrs[0].get("options", []) if existing_attrs else []
            attr_name = existing_attrs[0].get("name", "Taille") if existing_attrs else "Taille"
            if in_stock_sizes and in_stock_sizes != curr_opts:
                payload["attributes"] = [{"name": attr_name, "visible": True, "options": in_stock_sizes}]
                sync_stats["sizes_updated"] += 1
                changed = True

            if n_sku in price_updates_by_norm:
                new_p = price_updates_by_norm[n_sku]
                if str(p.get("regular_price") or "") != new_p:
                    payload["regular_price"] = new_p
                    sync_stats["prices_updated"] += 1
                    changed = True

            if changed:
                updates.append(payload)

            if any(norm_sku(mk) in new_badge_norms for mk in all_model_keys):
                new_arrivals_out[str(pid)] = True
                new_arrivals_out[sku] = True
                new_arrivals_out[n_sku] = True
        else:
            if curr_status == "publish":
                updates.append({"id": pid, "status": "draft"})
                sync_stats["drafted_rupture"] += 1

    print(f"  -> Envoi de {len(updates)} mises à jour WooCommerce par lots...")
    for i in range(0, len(updates), 40):
        chunk = updates[i:i + 40]
        r = requests.post(f"{WC_URL}/products/batch", auth=AUTH, json={"update": chunk}, verify=False, timeout=45)
        print(f"     Lot {i // 40 + 1}: {len(chunk)} produits synchronisés (HTTP {r.status_code})")

    print(f"  📊 Bilan existants: {sync_stats}")

    # 2. Identify NEW BASE in-stock models NOT on WooCommerce yet -> Scrape 3 images via SerpApi & Create!
    # Collect the 13 brand-new in-stock models + newly restocked/sized missing models from NEW BASE
    candidates_to_create = []
    seen_cand = set()

    # Load raw NEW BASE articles for exact fam_id & price & sizes
    from scratch_helper import get_new_base_missing_models
    models_to_scrape = get_new_base_missing_models(covered_wc_norms, anomalies_norms, diff_data)

    print(f"\n[2/3] Scraping SerpApi (MAX 3 IMAGES / MODÈLE) pour {len(models_to_scrape)} nouveaux modèles...")
    created_count = 0
    for idx, m in enumerate(models_to_scrape, 1):
        sku = m["sku"]
        fam_id = m["fam_id"]
        price_val = m["price"]
        sizes_list = m["sizes"]
        barcodes = m["barcodes"]
        cat_id = FAMILY_TO_WC_CAT.get(fam_id, 19)

        print(f"  [{idx}/{len(models_to_scrape)}] 🔍 {sku} (Fam {fam_id} -> Cat {cat_id}, {price_val} DH, Tailles: {sizes_list})...")
        media_ids, clean_title = scrape_3_images_and_title(sku, fam_id)
        if not media_ids:
            print(f"     ⚠️ Aucune image valide trouvée pour {sku}, ignoré.")
            continue

        wc_payload = {
            "name": clean_title,
            "type": "simple",
            "status": "publish",
            "regular_price": str(int(round(price_val))) if price_val > 0 else "0",
            "sku": sku,
            "categories": [{"id": cat_id}],
            "images": [{"id": mid} for mid in media_ids[:3]],
            "meta_data": [
                {"key": "_is_new_arrival", "value": "yes"},
                {"key": "_gestcaisse_barcodes", "value": ",".join(barcodes)},
            ] + ([{"key": "_barcode", "value": barcodes[0]}] if barcodes else []),
        }
        if sizes_list:
            wc_payload["attributes"] = [{"name": "Taille", "visible": True, "options": sizes_list}]

        cr = requests.post(f"{WC_URL}/products", auth=AUTH, json=wc_payload, verify=False, timeout=35)
        if cr.status_code in (200, 201):
            new_prod = cr.json()
            npid = new_prod["id"]
            created_count += 1
            print(f"     ✅ Créé #{npid} | {clean_title} ({len(media_ids[:3])} photos HD)")
            new_arrivals_out[str(npid)] = True
            new_arrivals_out[sku.upper()] = True
            new_arrivals_out[norm_sku(sku)] = True
        else:
            print(f"     ❌ Erreur création WC ({sku}): {cr.status_code} {cr.text[:120]}")

    # 3. Save clean new_arrivals.json so ONLY new models display the small NEW badge
    na_path = os.path.join(ROOT, "frontend", "public", "new_arrivals.json")
    with open(na_path, "w", encoding="utf-8") as f:
        json.dump(new_arrivals_out, f, indent=2, ensure_ascii=False)
    print(f"\n[3/3] new_arrivals.json mis à jour ({created_count} nouveaux modèles créés, {len(new_arrivals_out)} clés NEW).")
    print(f"✨ Terminé en {round(time.time() - t_start, 1)}s !")


if __name__ == "__main__":
    main()
