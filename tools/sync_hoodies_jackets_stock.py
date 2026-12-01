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

def sort_size(sz):
    s = str(sz).strip().upper()
    order_map = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5, "XXL": 6, "2XL": 6, "3XL": 7, "TU": 999}
    if s in order_map:
        return (0, order_map[s], s)
    m = re.match(r'^(\d+(?:[.,]\d+)?)', s)
    if m:
        return (1, float(m.group(1).replace(',', '.')), s)
    return (2, 0, s)

def sync_category(cat_id, cat_name, stock_json):
    print(f"\n[*] Recuperation des {cat_name} sur WooCommerce (Category {cat_id})...")
    wc_prods = []
    page = 1
    while True:
        r = requests.get(f"{WC_URL}/products?category={cat_id}&per_page=100&page={page}&status=any", auth=AUTH, verify=False, timeout=25)
        if not r.ok or not r.json():
            break
        batch = r.json()
        wc_prods.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    print(f"    -> {len(wc_prods)} produits {cat_name} trouves.")
    updates = []
    seen_pub_norms = set()
    stats = {"publish_kept": 0, "republished": 0, "drafted": 0, "unchanged_draft": 0, "dups_drafted": 0, "sizes_updated": 0}

    for p in wc_prods:
        pid = p["id"]
        sku = (p.get("sku") or "").strip().upper()
        norm = re.sub(r'[^A-Z0-9]', '', sku)
        if norm.startswith("ART") and len(norm) > 6:
            norm = norm[3:]

        st_entry = stock_json.get(sku) or stock_json.get(norm)
        # Fallback for UA color codes stored with AVY/NXG in Caisse (e.g. 6003001-289 -> 6003001 AVY 289)
        if not st_entry and "-" in sku:
            parts = sku.split("-", 1)
            alt_avy = f"{parts[0]} AVY {parts[1]}"
            alt_nxg = f"{parts[0]} NXG {parts[1]}"
            st_entry = stock_json.get(alt_avy) or stock_json.get(alt_nxg)

        total_qty = st_entry["total_qty"] if st_entry else 0.0
        sizes_dict = st_entry["sizes"] if st_entry else {}
        curr_status = p.get("status", "publish")

        if total_qty >= 1.0:
            if norm in seen_pub_norms:
                stats["dups_drafted"] += 1
                if curr_status != "draft":
                    updates.append({"id": pid, "status": "draft"})
                continue

            seen_pub_norms.add(norm)
            if curr_status != "publish":
                stats["republished"] += 1
            else:
                stats["publish_kept"] += 1

            in_stock_sizes = [sz for sz, q in sizes_dict.items() if q >= 1.0 and sz != "Unique"]
            payload = {"id": pid, "status": "publish"}
            if in_stock_sizes:
                sorted_sizes = sorted(in_stock_sizes, key=sort_size)
                existing_attrs = p.get("attributes", [])
                attr_name = existing_attrs[0].get("name", "Size") if existing_attrs else "Size"
                payload["attributes"] = [{"name": attr_name, "visible": True, "options": sorted_sizes}]
                stats["sizes_updated"] += 1
            updates.append(payload)
        else:
            if curr_status != "draft":
                stats["drafted"] += 1
                updates.append({"id": pid, "status": "draft"})
            else:
                stats["unchanged_draft"] += 1

    for i in range(0, len(updates), 40):
        chunk = updates[i:i+40]
        r = requests.post(f"{WC_URL}/products/batch", auth=AUTH, json={"update": chunk}, verify=False, timeout=45)
        print(f"    -> Batch {i//40 + 1} ({cat_name}): {len(chunk)} produits (HTTP {r.status_code})")

    print(f"  === RESULTAT {cat_name} ===")
    print(f"    ✅ En ligne (PUBLISH, Stock >= 1) : {stats['publish_kept'] + stats['republished']} (dont {stats['republished']} republies)")
    print(f"    📦 Tailles filtrees sur stock >= 1: {stats['sizes_updated']}")
    print(f"    📝 Passes en DRAFT (Stock = 0)    : {stats['drafted']}")
    print(f"    🧹 Doublons mis en DRAFT          : {stats['dups_drafted']}")
    print(f"    ⏭️  Deja en DRAFT (Stock = 0)      : {stats['unchanged_draft']}")

def main():
    print("=" * 68)
    print("  🧥🧢 SYNCHRONISATION STOCK HOODIES & JACKETS (PUBLISH >= 1 / DRAFT 0)")
    print("=" * 68)

    stock_path = os.path.join(PROJECT_DIR, "frontend", "public", "caisse_stock.json")
    with open(stock_path, "r", encoding="utf-8") as f:
        stock_json = json.load(f)

    sync_category(20, "HOODIES", stock_json)
    sync_category(29, "JACKETS", stock_json)
    print("\n" + "=" * 68)
    print("  ✨ HOODIES & JACKETS MIS A JOUR SELON LE STOCK REEL CAISSE 100% !")
    print("=" * 68)

if __name__ == "__main__":
    main()

