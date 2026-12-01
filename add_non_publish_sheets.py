import openpyxl
import requests
import json
import os
import re
import shutil
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

PROJECT_DIR = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy"
import sys
sys.path.append(PROJECT_DIR)
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

def add_non_publish_sheets():
    print("=" * 65)
    print("  👟👜 AJOUT DES FEUILLES 05 ET 06 (MODELES NON PUBLIES)...")
    print("=" * 65)

    # 1. Load SKU Map
    sku_map_path = os.path.join(PROJECT_DIR, "frontend", "public", "caisse_sku_map.json")
    with open(sku_map_path, 'r', encoding='utf-8') as f:
        sku_map = json.load(f)

    def get_canonical(sku):
        s = str(sku or '').strip().upper()
        norm = re.sub(r'[^A-Z0-9]', '', s)
        if norm in sku_map:
            return sku_map[norm].get('canonical_parent', s)
        if norm.startswith('ART') and len(norm) > 6:
            st = norm[3:]
            if st in sku_map:
                return sku_map[st].get('canonical_parent', s)
        return sku_map.get(s, {}).get('canonical_parent', s)

    # 2. Fetch WooCommerce
    print("[1/3] Recuperation des produits WooCommerce...")
    all_wc = []
    page = 1
    while True:
        r = requests.get(f'{wc_url}/products?per_page=100&page={page}&status=any', auth=auth, verify=False, timeout=25)
        if not r.ok or not r.json():
            break
        all_wc.extend(r.json())
        if len(r.json()) < 100:
            break
        page += 1

    wc_by_sku = {}
    for p in all_wc:
        sku = (p.get('sku') or '').strip().upper()
        if sku:
            wc_by_sku[sku] = p
            norm = re.sub(r'[^A-Z0-9]', '', sku)
            wc_by_sku[norm] = p

    # 3. Read GestCaisse
    print("[2/3] Analyse et identification des modeles non publies...")
    source_path = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    source_wb = openpyxl.load_workbook(source_path, data_only=True)

    # Process Sneakers Non-Publish
    ws_snk = source_wb['08_SPERDINA (Sneakers)']
    snk_non_pub = {}
    for r in ws_snk.iter_rows(min_row=4, values_only=True):
        if not r or not r[1]: continue
        code_art = str(r[1] or '').strip()
        raw_sku = str(r[2] or '').strip().upper()
        ref = str(r[3] or '').strip()
        taille = str(r[4] or '').strip()
        barcode = str(r[5] or '').strip()
        prix = float(r[6]) if r[6] is not None and str(r[6]).replace('.', '', 1).isdigit() else 0.0

        can = get_canonical(raw_sku)
        norm = re.sub(r'[^A-Z0-9]', '', can)
        match = wc_by_sku.get(can) or wc_by_sku.get(norm) or wc_by_sku.get(raw_sku)

        status = match.get('status', '').upper() if match else 'NON PUBLIE'
        wc_price = float(match.get('price') or 0) if match else 0.0
        is_pub = (status == 'PUBLISH' and wc_price > 0 and prix > 0)

        if not is_pub:
            if can not in snk_non_pub:
                if prix == 0 or (match and wc_price == 0):
                    reason = 'PRIX 0 DH (Masque)'
                elif status == 'DRAFT':
                    reason = 'DRAFT (Brouillon Web)'
                else:
                    reason = 'NON DEPLOYE (Local Caisse)'
                snk_non_pub[can] = {'can': can, 'raw_skus': set(), 'sizes': set(), 'barcodes': set(), 'prix': prix, 'ref': ref, 'reason': reason}
            snk_non_pub[can]['raw_skus'].add(raw_sku)
            snk_non_pub[can]['sizes'].add(taille)
            snk_non_pub[can]['barcodes'].add(barcode)
            if prix > 0 and snk_non_pub[can]['prix'] == 0:
                snk_non_pub[can]['prix'] = prix

    # Process Bags Non-Publish
    bag_non_pub = {}
    for sname in ['04_SACK (Bags)', '05_MALETA (Suitcases)']:
        ws_b = source_wb[sname]
        for r in ws_b.iter_rows(min_row=4, values_only=True):
            if not r or not r[1]: continue
            code_art = str(r[1] or '').strip()
            raw_sku = str(r[2] or '').strip().upper()
            ref = str(r[3] or '').strip()
            taille = str(r[4] or '').strip()
            barcode = str(r[5] or '').strip()
            prix = float(r[6]) if r[6] is not None and str(r[6]).replace('.', '', 1).isdigit() else 0.0

            can = get_canonical(raw_sku)
            norm = re.sub(r'[^A-Z0-9]', '', can)
            match = wc_by_sku.get(can) or wc_by_sku.get(norm) or wc_by_sku.get(raw_sku)

            status = match.get('status', '').upper() if match else 'NON PUBLIE'
            wc_price = float(match.get('price') or 0) if match else 0.0
            is_pub = (status == 'PUBLISH' and wc_price > 0 and prix > 0)

            if not is_pub:
                if can not in bag_non_pub:
                    if prix == 0 or (match and wc_price == 0):
                        reason = 'PRIX 0 DH (Masque)'
                    elif status == 'DRAFT':
                        reason = 'DRAFT (Brouillon Web)'
                    else:
                        reason = 'NON DEPLOYE (Local Caisse)'
                    bag_non_pub[can] = {'can': can, 'raw_skus': set(), 'sizes': set(), 'barcodes': set(), 'prix': prix, 'ref': ref, 'reason': reason}
                bag_non_pub[can]['raw_skus'].add(raw_sku)
                bag_non_pub[can]['sizes'].add(taille)
                bag_non_pub[can]['barcodes'].add(barcode)
                if prix > 0 and bag_non_pub[can]['prix'] == 0:
                    bag_non_pub[can]['prix'] = prix

    print(f"      -> {len(snk_non_pub)} modeles Sneakers non publies.")
    print(f"      -> {len(bag_non_pub)} modeles Bags non publies.")

    # 4. Open existing progress workbook and add sheets
    excel_path = os.path.join(PROJECT_DIR, "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS.xlsx")
    wb = openpyxl.load_workbook(excel_path)

    # Styles
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    data_font = Font(name="Segoe UI", size=10)
    bold_font = Font(name="Segoe UI", size=10, bold=True)
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    reason_styles = {
        'DRAFT (Brouillon Web)': {
            'fill': PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),
            'font': Font(name="Segoe UI", size=10, bold=True, color="92400E")
        },
        'PRIX 0 DH (Masque)': {
            'fill': PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
            'font': Font(name="Segoe UI", size=10, bold=True, color="991B1B")
        },
        'NON DEPLOYE (Local Caisse)': {
            'fill': PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid"),
            'font': Font(name="Segoe UI", size=10, color="475569")
        }
    }

    headers = [
        "N°", "Modèle Canonique (SKU)", "Statut / Raison", "Alias / Codes Caisse Liés",
        "Tailles Caisse", "Prix Caisse (MAD)", "Codes-barres Caisse", "Désignation / Réf Caisse"
    ]

    def build_non_pub_sheet(sheet_name, title_text, models_dict, banner_color="991B1B"):
        if sheet_name in wb.sheetnames:
            wb.remove(wb[sheet_name])
        ws = wb.create_sheet(title=sheet_name)
        ws.views.sheetView[0].showGridLines = True
        ws.freeze_panes = "A3"

        # Banner
        ws.merge_cells("A1:H1")
        b = ws["A1"]
        b.value = f"   BEST BRAND - {title_text.upper()} (Total : {len(models_dict)} Modèles Parents)"
        b.fill = PatternFill(start_color=banner_color, end_color=banner_color, fill_type="solid")
        b.font = Font(name="Segoe UI", size=13, bold=True, color="FFFFFF")
        b.alignment = align_left
        ws.row_dimensions[1].height = 36

        # Headers
        ws.row_dimensions[2].height = 26
        for c_idx, h in enumerate(headers, 1):
            c = ws.cell(row=2, column=c_idx, value=h)
            c.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
            c.font = header_font
            c.alignment = align_center

        for r_idx, m in enumerate(models_dict.values(), 1):
            row_num = r_idx + 2
            ws.row_dimensions[row_num].height = 20

            r_style = reason_styles.get(m['reason'], reason_styles['NON DEPLOYE (Local Caisse)'])
            aliases_str = " • ".join(sorted(m['raw_skus']))
            sizes_str = ", ".join(sorted(m['sizes']))
            barcodes_str = ", ".join(sorted(m['barcodes']))

            vals = [
                r_idx,
                m['can'],
                m['reason'],
                aliases_str,
                sizes_str,
                m['prix'],
                barcodes_str,
                m['ref']
            ]

            row_bg = PatternFill(start_color="F8FAFC" if r_idx % 2 == 0 else "FFFFFF", fill_type="solid")

            for c_idx, v in enumerate(vals, 1):
                cell = ws.cell(row=row_num, column=c_idx, value=v)
                cell.fill = row_bg
                cell.font = data_font
                cell.border = thin_border

                if c_idx == 1:
                    cell.alignment = align_center
                elif c_idx == 2:
                    cell.alignment = align_center
                    cell.font = bold_font
                elif c_idx == 3: # Reason
                    cell.fill = r_style['fill']
                    cell.font = r_style['font']
                    cell.alignment = align_center
                elif c_idx in [4, 5]:
                    cell.alignment = align_center
                elif c_idx == 6: # Price
                    cell.number_format = "#,##0.00"
                    cell.alignment = align_right
                    if m['prix'] == 0:
                        cell.font = Font(name="Segoe UI", size=10, bold=True, color="EF4444")
                elif c_idx == 7: # Barcode
                    cell.number_format = "@"
                    cell.alignment = align_center
                else:
                    cell.alignment = align_left

        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            max_len = max(len(str(cell.value or '')) for cell in col)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 16)

    print("[3/3] Creation des feuilles 05 et 06...")
    build_non_pub_sheet(
        "05_SNEAKERS_MODELES_NON_PUBLISH",
        "Sneakers (Sperdina) : Modèles Uniques Non Publiés / En Attente",
        snk_non_pub,
        "991B1B" # Dark Red
    )

    build_non_pub_sheet(
        "06_BAGS_MODELES_NON_PUBLISH",
        "Sacs, Sacoches & Valises : Modèles Uniques Non Publiés",
        bag_non_pub,
        "B45309" # Dark Amber
    )

    # Save
    wb.save(excel_path)
    print(f"      -> Enregistre avec succes dans : {excel_path}")

    # Copy to Desktop
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    dest_v2 = os.path.join(desktop, "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS_V2.xlsx")
    dest_orig = os.path.join(desktop, "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS.xlsx")

    # Try updating Desktop files
    copied_v2 = False
    try:
        shutil.copy2(excel_path, dest_v2)
        copied_v2 = True
        print(f"      -> Copie sur le Bureau (V2) mise a jour : {dest_v2}")
    except Exception as e:
        print(f"V2 locked: {e}")

    copied_orig = False
    try:
        shutil.copy2(excel_path, dest_orig)
        copied_orig = True
        print(f"      -> Copie sur le Bureau (Original) mise a jour : {dest_orig}")
    except Exception as e:
        print(f"Original locked: {e}")

    if not copied_v2 and not copied_orig:
        # Create V3 if both are open!
        dest_v3 = os.path.join(desktop, "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS_V3.xlsx")
        try:
            shutil.copy2(excel_path, dest_v3)
            print(f"      -> Fichier V3 cree sur le Bureau : {dest_v3}")
        except Exception:
            pass

    print("=" * 65)
    print("  ✨ TOUTES LES FEUILLES 04, 05 ET 06 SONT PRETES 100% !")
    print("=" * 65)

if __name__ == "__main__":
    add_non_publish_sheets()

