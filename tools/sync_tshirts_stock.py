import os
import sys
import re
import json
import requests
import urllib3

urllib3.disable_warnings()
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)

import backend.config as cfg
from backend.sync.local_reader import get_local_catalog

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL

def main():
    print("=" * 68)
    print("  👕 SYNCHRONISATION STOCK LIVE : EXPORT CAISSE + FILTRE T-SHIRTS")
    print("=" * 68)

    # 1. Read all live articles and exact quantities from Article.FIC
    print("[1/4] Lecture des stocks reels depuis SMARTBASE-2026\\Article.FIC...")
    articles = get_local_catalog()
    print(f"      -> {len(articles)} articles actifs lus.")

    # Load caisse_sku_map.json for canonical aliases
    sku_map_path = os.path.join(PROJECT_DIR, "frontend", "public", "caisse_sku_map.json")
    sku_map = {}
    if os.path.exists(sku_map_path):
        with open(sku_map_path, "r", encoding="utf-8") as f:
            sku_map = json.load(f)

    # Group articles by normalized parent SKU & exact normalized ref
    grouped = {}
    for a in articles:
        p_sku = (a.get("parent_sku") or "").strip().upper()
        ref = (a.get("reference") or "").strip().upper()
        sz = (a.get("size") or "").strip()
        qty = float(a.get("stock_qty", 0.0))

        norm_p = re.sub(r'[^A-Z0-9]', '', p_sku)
        if norm_p.startswith("ART") and len(norm_p) > 6:
            norm_p = norm_p[3:]

        norm_ref = re.sub(r'[^A-Z0-9]', '', ref)

        # Determine canonical group key
        canon_key = norm_p
        if norm_p in sku_map:
            canon_parent = sku_map[norm_p].get("canonical_parent", p_sku)
            canon_key = re.sub(r'[^A-Z0-9]', '', canon_parent.upper())
            if canon_key.startswith("ART") and len(canon_key) > 6:
                canon_key = canon_key[3:]

        if canon_key not in grouped:
            grouped[canon_key] = {
                "aliases": set(),
                "sizes": {},
                "total_qty": 0.0
            }

        grouped[canon_key]["aliases"].add(p_sku)
        grouped[canon_key]["aliases"].add(norm_p)
        grouped[canon_key]["aliases"].add(norm_ref)
        if sz:
            grouped[canon_key]["sizes"][sz] = grouped[canon_key]["sizes"].get(sz, 0.0) + max(0.0, qty)
        else:
            grouped[canon_key]["sizes"]["Unique"] = grouped[canon_key]["sizes"].get("Unique", 0.0) + max(0.0, qty)
        grouped[canon_key]["total_qty"] += max(0.0, qty)

        # Also index by exact norm_ref for edge SKUs like TSHRT PROMO XS-S-M-L-XL
        if norm_ref and norm_ref != canon_key:
            if norm_ref not in grouped:
                grouped[norm_ref] = {
                    "aliases": {ref, norm_ref},
                    "sizes": {},
                    "total_qty": 0.0
                }
            k_sz = sz if sz else "Unique"
            grouped[norm_ref]["sizes"][k_sz] = grouped[norm_ref]["sizes"].get(k_sz, 0.0) + max(0.0, qty)
            grouped[norm_ref]["total_qty"] += max(0.0, qty)

    # Link all aliases from sku_map into grouped
    for k, v in sku_map.items():
        canon = v.get("canonical_parent", "")
        cnorm = re.sub(r'[^A-Z0-9]', '', canon.upper())
        if cnorm.startswith("ART") and len(cnorm) > 6:
            cnorm = cnorm[3:]
        if cnorm in grouped:
            for alt in v.get("all_parent_skus", []):
                grouped[cnorm]["aliases"].add(alt.upper())
                grouped[cnorm]["aliases"].add(re.sub(r'[^A-Z0-9]', '', alt.upper()))

    # 2. Build and save frontend/public/caisse_stock.json
    print("[2/4] Exportation de frontend/public/caisse_stock.json...")
    stock_json = {}
    for gkey, gval in grouped.items():
        obj = {
            "total_qty": round(gval["total_qty"], 2),
            "sizes": {k: round(v, 2) for k, v in gval["sizes"].items()}
        }
        stock_json[gkey] = obj
        for al in gval["aliases"]:
            if al:
                stock_json[al] = obj

    stock_out_path = os.path.join(PROJECT_DIR, "frontend", "public", "caisse_stock.json")
    with open(stock_out_path, "w", encoding="utf-8") as f:
        json.dump(stock_json, f, ensure_ascii=False)
    print(f"      -> {len(stock_json)} cles enregistrees dans caisse_stock.json !")

    # 3. Fetch WooCommerce T-Shirts (Cat 22 + 5 known T-shirts misplaced in Pants/Unmapped)
    print("[3/4] Recuperation de tous les T-Shirts sur WooCommerce...")
    wc_tshirts = {}
    page = 1
    while True:
        r = requests.get(f"{WC_URL}/products?category=22&per_page=100&page={page}&status=any", auth=AUTH, verify=False, timeout=25)
        if not r.ok or not r.json():
            break
        batch = r.json()
        for p in batch:
            wc_tshirts[p["id"]] = p
        if len(batch) < 100:
            break
        page += 1

    for extra_pid in [8347, 8359, 8343, 8339, 8335]:
        if extra_pid not in wc_tshirts:
            r = requests.get(f"{WC_URL}/products/{extra_pid}", auth=AUTH, verify=False, timeout=15)
            if r.ok:
                wc_tshirts[extra_pid] = r.json()

    print(f"      -> {len(wc_tshirts)} produits T-Shirts identifies.")

    # 4. Compute exact batch updates
    print("[4/4] Mise a jour WooCommerce (Stock >= 1 -> PUBLISH | Stock == 0 -> DRAFT)...")
    updates = []
    stats = {"publish_kept": 0, "drafted": 0, "unchanged_draft": 0, "sizes_updated": 0}

    for pid, p in wc_tshirts.items():
        sku = (p.get("sku") or "").strip().upper()
        norm = re.sub(r'[^A-Z0-9]', '', sku)
        if norm.startswith("ART") and len(norm) > 6:
            norm = norm[3:]

        st_entry = stock_json.get(sku) or stock_json.get(norm)
        total_qty = st_entry["total_qty"] if st_entry else 0.0
        sizes_dict = st_entry["sizes"] if st_entry else {}

        curr_status = p.get("status", "publish")
        curr_cats = [c["id"] for c in p.get("categories", [])]

        if total_qty >= 1.0:
            stats["publish_kept"] += 1
            target_status = "publish"
            # Determine in-stock sizes (exclude 'Unique' unless no other sizes exist)
            in_stock_sizes = [sz for sz, q in sizes_dict.items() if q >= 1.0 and sz != "Unique"]
            payload = {"id": pid, "status": target_status}
            if 22 not in curr_cats:
                payload["categories"] = [{"id": 22}]
            if in_stock_sizes:
                # Preserve order nicely (XS, S, M, L, XL, 2XL, 3XL or numeric)
                order_map = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5, "XXL": 6, "2XL": 6, "3XL": 7}
                sorted_sizes = sorted(in_stock_sizes, key=lambda x: (order_map.get(x.upper(), 99), x))
                payload["attributes"] = [{"name": "Size", "visible": True, "options": sorted_sizes}]
                stats["sizes_updated"] += 1
            updates.append(payload)
        else:
            if curr_status != "draft":
                stats["drafted"] += 1
                payload = {"id": pid, "status": "draft"}
                if 22 not in curr_cats:
                    payload["categories"] = [{"id": 22}]
                updates.append(payload)
            else:
                stats["unchanged_draft"] += 1

    # Send in batches of 40
    for i in range(0, len(updates), 40):
        chunk = updates[i:i+40]
        r = requests.post(f"{WC_URL}/products/batch", auth=AUTH, json={"update": chunk}, verify=False, timeout=45)
        print(f"      -> Batch {i//40 + 1}: {len(chunk)} produits traites (HTTP {r.status_code})")

    print("=" * 68)
    print(f"  ✅ T-SHIRTS RESTANT EN LIGNE (PUBLISH, Stock >= 1) : {stats['publish_kept']}")
    print(f"  📦 Tailles filtrees sur stock >= 1                : {stats['sizes_updated']}")
    print(f"  📝 Passes en DRAFT (Stock = 0)                    : {stats['drafted']}")
    print(f"  ⏭️  Deja en DRAFT (Stock = 0)                      : {stats['unchanged_draft']}")
    print("=" * 68)

if __name__ == "__main__":
    main()

