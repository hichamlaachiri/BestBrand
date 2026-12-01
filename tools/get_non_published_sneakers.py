import openpyxl
import requests
import json
import os
import sys

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_DIR)
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

def main():
    # 1. Fetch WooCommerce products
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

    wc_published_skus = set()
    wc_draft_skus = set()
    wc_zero_price_skus = set()

    for p in all_wc:
        sku = (p.get('sku') or '').strip().upper()
        norm = ''.join(c for c in sku if c.isalnum())
        status = p.get('status')
        price = float(p.get('price') or 0)
        
        if status == 'publish':
            if price <= 0:
                wc_zero_price_skus.add(norm)
                if sku: wc_zero_price_skus.add(sku)
            else:
                wc_published_skus.add(norm)
                if sku: wc_published_skus.add(sku)
        elif status == 'draft':
            wc_draft_skus.add(norm)
            if sku: wc_draft_skus.add(sku)

    # 2. Read all sneakers from GestCaisse
    source_path = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    wb = openpyxl.load_workbook(source_path, data_only=True)
    ws = wb['08_SPERDINA (Sneakers)']

    models_dict = {}
    for r in ws.iter_rows(min_row=4, values_only=True):
        if not r or not r[1]:
            continue
        code_art = str(r[1] or '').strip()
        parent_sku = str(r[2] or '').strip().upper()
        ref = str(r[3] or '').strip()
        taille = str(r[4] or '').strip()
        barcode = str(r[5] or '').strip()
        prix = float(r[6]) if r[6] is not None and str(r[6]).replace('.', '', 1).isdigit() else 0.0
        
        norm = ''.join(c for c in parent_sku if c.isalnum())
        
        if parent_sku not in models_dict:
            models_dict[parent_sku] = {
                'sku': parent_sku,
                'norm': norm,
                'ref': ref,
                'prix': prix,
                'sizes': [],
                'barcodes': [],
                'codes_art': []
            }
        models_dict[parent_sku]['sizes'].append(taille)
        models_dict[parent_sku]['barcodes'].append(barcode)
        models_dict[parent_sku]['codes_art'].append(code_art)
        if prix > 0 and models_dict[parent_sku]['prix'] == 0:
            models_dict[parent_sku]['prix'] = prix

    not_published = []
    for sku, data in models_dict.items():
        norm = data['norm']
        if norm in wc_published_skus or sku in wc_published_skus:
            continue
            
        if norm in wc_zero_price_skus or sku in wc_zero_price_skus or data['prix'] == 0:
            reason = 'PRIX 0 DH (Masque)'
        elif norm in wc_draft_skus or sku in wc_draft_skus:
            reason = 'DRAFT (Brouillon Web)'
        else:
            reason = 'NON DEPLOYE (Local Caisse)'
            
        not_published.append({
            'sku': sku,
            'ref': data['ref'],
            'sizes': ', '.join(sorted(set(data['sizes']))),
            'barcodes': ', '.join(sorted(set(data['barcodes']))),
            'prix': data['prix'],
            'reason': reason
        })

    print(f"Total Modeles Sneakers en Caisse : {len(models_dict)}")
    print(f"Total Modeles NON PUBLIES / EN ATTENTE : {len(not_published)}")
    print("=" * 80)
    for idx, m in enumerate(not_published, 1):
        print(f"[{idx:02d}] SKU: {m['sku']:<18} | Prix: {m['prix']:>5.0f} DH | Statut: {m['reason']:<26} | Tailles: {m['sizes']:<16} | Ref: {m['ref'][:30]}")
    print("=" * 80)

if __name__ == '__main__':
    main()

