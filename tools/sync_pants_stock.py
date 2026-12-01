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

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL

def main():
    print("=" * 68)
    print("  👖 SYNCHRONISATION STOCK PANTS : PUBLISH (>= 1) / DRAFT (0)")
    print("=" * 68)

    # 1. Load live caisse_stock.json
    stock_path = os.path.join(PROJECT_DIR, "frontend", "public", "caisse_stock.json")
    with open(stock_path, "r", encoding="utf-8") as f:
        stock_json = json.load(f)

    # Also build raw-SKU stock directly from Article.FIC so distinct hyphenated vs non-hyphenated (like 35-P1-3 vs 35P1-3) are checked accurately too
    from backend.sync.local_reader import get_local_catalog
    articles = get_local_catalog()
    raw_sku_stock = {}
    for a in articles:
        ps = (a.get("parent_sku") or "").strip().upper()
        sz = (a.get("size") or "").strip() or "Unique"
        qty = float(a.get("stock_qty", 0.0))
        if ps not in raw_sku_stock:
            raw_sku_stock[ps] = {"total_qty": 0.0, "sizes": {}}
        raw_sku_stock[ps]["total_qty"] += max(0.0, qty)
        raw_sku_stock[ps]["sizes"][sz] = raw_sku_stock[ps]["sizes"].get(sz, 0.0) + max(0.0, qty)

    # 2. Fetch WooCommerce Pants (Category 33)
    print("[1/3] Recuperation des Pants sur WooCommerce (Category 33)...")
    wc_pants = []
    page = 1
    while True:
        r = requests.get(f"{WC_URL}/products?category=33&per_page=100&page={page}&status=any", auth=AUTH, verify=False, timeout=25)
        if not r.ok or not r.json():
            break
        batch = r.json()
        wc_pants.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    print(f"      -> {len(wc_pants)} produits Pants trouves.")

    # 3. Classify & deduplicate
    print("[2/3] Calcul du stock et filtrage des tailles / doublons...")
    updates = []
    seen_pub_norms = set()
    stats = {"publish_kept": 0, "drafted": 0, "unchanged_draft": 0, "dups_drafted": 0, "sizes_updated": 0}
    kept_details = []

    for p in wc_pants:
        pid = p["id"]
        sku = (p.get("sku") or "").strip().upper()
        norm = re.sub(r'[^A-Z0-9]', '', sku)
        if norm.startswith("ART") and len(norm) > 6:
            norm = norm[3:]

        # Special rule for 35-P1-3 vs 35P1-3 which are two different articles in Caisse (one jacket/one boys pant)
        if sku in ["35-P1-3", "35P1-3"]:
            st_entry = raw_sku_stock.get(sku)
            dedup_key = sku
        else:
            st_entry = stock_json.get(sku) or stock_json.get(norm)
            dedup_key = norm

        total_qty = st_entry["total_qty"] if st_entry else 0.0
        sizes_dict = st_entry["sizes"] if st_entry else {}
        curr_status = p.get("status", "publish")

        if total_qty >= 1.0:
            if dedup_key in seen_pub_norms:
                # Duplicate alias already published (e.g. HV0959 365 vs HV0959-365) -> draft duplicate!
                stats["dups_drafted"] += 1
                if curr_status != "draft":
                    updates.append({"id": pid, "status": "draft"})
                continue

            seen_pub_norms.add(dedup_key)
            stats["publish_kept"] += 1
            in_stock_sizes = [sz for sz, q in sizes_dict.items() if q >= 1.0 and sz != "Unique"]
            payload = {"id": pid, "status": "publish"}
            if in_stock_sizes:
                order_map = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5, "XXL": 6, "2XL": 6, "3XL": 7}
                sorted_sizes = sorted(in_stock_sizes, key=lambda x: (order_map.get(x.upper(), 99), x))
                payload["attributes"] = [{"name": "Size", "visible": True, "options": sorted_sizes}]
                stats["sizes_updated"] += 1
            updates.append(payload)
            kept_details.append((pid, sku, total_qty, p.get("price"), in_stock_sizes))
        else:
            if curr_status != "draft":
                stats["drafted"] += 1
                updates.append({"id": pid, "status": "draft"})
            else:
                stats["unchanged_draft"] += 1

    # 4. Execute batch updates
    print(f"[3/3] Application des {len(updates)} mises a jour sur WooCommerce...")
    for i in range(0, len(updates), 40):
        chunk = updates[i:i+40]
        r = requests.post(f"{WC_URL}/products/batch", auth=AUTH, json={"update": chunk}, verify=False, timeout=45)
        print(f"      -> Batch {i//40 + 1}: {len(chunk)} produits (HTTP {r.status_code})")

    print("=" * 68)
    print(f"  ✅ PANTS RESTANT EN LIGNE (PUBLISH, Stock >= 1) : {stats['publish_kept']}")
    print(f"  📦 Tailles filtrees sur stock >= 1               : {stats['sizes_updated']}")
    print(f"  📝 Passes en DRAFT (Stock = 0)                   : {stats['drafted']}")
    print(f"  🧹 Doublon alias passe en DRAFT                  : {stats['dups_drafted']}")
    print(f"  ⏭️  Deja en DRAFT (Stock = 0)                     : {stats['unchanged_draft']}")
    print("=" * 68)
    print("Liste des Pants en ligne :")
    for x in kept_details:
        print(f"  [{x[0]}] {x[1]:18s} | Qty={x[2]:3.0f} | Prix={x[3]} | Tailles={x[4]}")

if __name__ == "__main__":
    main()

