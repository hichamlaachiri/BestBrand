import requests
import json
import sys
import os

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_DIR)
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

def get_products():
    all_wc = []
    page = 1
    while True:
        r = requests.get(f'{wc_url}/products?per_page=100&page={page}&status=any', auth=auth, verify=False, timeout=25)
        if not r.ok or not r.json():
            break
        data = r.json()
        all_wc.extend(data)
        if len(data) < 100:
            break
        page += 1
    return all_wc

ALLOWED_CAT_SLUGS = {'sneakers', 'bags', 'pants', 'hoodies', 'jackets', 't-shirts'}
ALLOWED_CAT_IDS = {19, 31, 33, 20, 29, 22}

def main(dry_run=True):
    print("=" * 65)
    mode = "DRY RUN (TEST SEULEMENT)" if dry_run else "EXECUTION REELLE DE SUPPRESSION"
    print(f"  NETTOYAGE DU CATALOGUE WOOCOMMERCE - {mode}")
    print("  Categories autorisees : Sneakers, Bags, Pants, Hoodies, Jackets, T-Shirts")
    print("=" * 65)

    products = get_products()
    print(f"Total produits sur WooCommerce : {len(products)}")

    to_keep = []
    to_delete = []

    for p in products:
        cat_ids = {c['id'] for c in p.get('categories', [])}
        cat_slugs = {c['slug'].lower() for c in p.get('categories', [])}
        is_allowed = bool(cat_ids & ALLOWED_CAT_IDS) or bool(cat_slugs & ALLOWED_CAT_SLUGS)

        if is_allowed:
            to_keep.append(p)
        else:
            to_delete.append(p)

    print(f"Produits a CONSERVER : {len(to_keep)}")
    print(f"Produits a SUPPRIMER  : {len(to_delete)}")

    by_cat = {}
    for p in to_delete:
        c_names = ', '.join(c['name'] for c in p.get('categories', [])) or 'Sans Categorie'
        by_cat[c_names] = by_cat.get(c_names, 0) + 1

    print("\nRepartition des produits a supprimer :")
    for cat_name, cnt in sorted(by_cat.items(), key=lambda x: -x[1]):
        print(f"  - {cat_name}: {cnt} produits")

    if dry_run:
        print("\n[INFO] Mode DRY RUN termine. Aucune suppression n'a ete effectuee.")
        return

    # Real batch deletion
    print(f"\n[ACTION] Lancement de la suppression de {len(to_delete)} produits via WooCommerce Batch API...")
    ids_to_delete = [p['id'] for p in to_delete]
    
    # Process in batches of 50
    batch_size = 50
    deleted_total = 0
    for i in range(0, len(ids_to_delete), batch_size):
        chunk = ids_to_delete[i:i + batch_size]
        payload = {"delete": chunk}
        res = requests.post(
            f"{wc_url}/products/batch",
            auth=auth,
            json=payload,
            params={"force": True}, # permanently delete or remove from store
            verify=False,
            timeout=35
        )
        if res.ok:
            deleted_total += len(chunk)
            print(f"  -> Batch [{i+1}-{min(i+batch_size, len(ids_to_delete))}/{len(ids_to_delete)}] supprime avec succes.")
        else:
            print(f"  -> Erreur batch [{i+1}-{min(i+batch_size, len(ids_to_delete))}] : {res.status_code} {res.text}")

    print(f"\n✨ Nettoyage termine ! {deleted_total} produits supprimes de WooCommerce.")
    print("Seules les 6 categories autorisees (Sneakers, Bags, Pants, Hoodies, Jackets, T-Shirts) restent en ligne.")

if __name__ == '__main__':
    dry_run = '--confirm' not in sys.argv
    main(dry_run=dry_run)

