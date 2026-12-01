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

def run():
    print("=" * 65)
    print("  👟👜 NORMALISATION DES MODELES (CANONICAL ALIAS MERGE)...")
    print("=" * 65)

    # 1. Load SKU Map for alias matching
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
        # fallback: normalized string
        return sku_map.get(s, {}).get('canonical_parent', s)

    # 2. Fetch WooCommerce Products
    print("[1/4] Recuperation des produits WooCommerce...")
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
            norm = ''.join(c for c in sku if c.isalnum())
            wc_by_sku[norm] = p

    # 3. Read GestCaisse Items
    print("[2/4] Lecture et regroupement des articles avec fusion des alias (- _ espace)...")
    source_path = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    source_wb = openpyxl.load_workbook(source_path, data_only=True)

    items = []
    target_sheets = [
        ('08_SPERDINA (Sneakers)', 'SNEAKERS (Sperdina)'),
        ('04_SACK (Bags)', 'BAGS (Sacs & Sacoches)'),
        ('05_MALETA (Suitcases)', 'BAGS (Valises & Maleta)')
    ]

    for sname, cat_label in target_sheets:
        ws = source_wb[sname]
        for r in ws.iter_rows(min_row=4, values_only=True):
            if not r or not r[1]:
                continue
            code_art = str(r[1] or '').strip()
            raw_sku = str(r[2] or '').strip().upper()
            ref = str(r[3] or '').strip()
            taille = str(r[4] or '').strip()
            barcode = str(r[5] or '').strip()
            prix = float(r[6]) if r[6] is not None and str(r[6]).replace('.', '', 1).isdigit() else 0.0
            stock = str(r[7] or '').strip()

            canonical_sku = get_canonical(raw_sku)
            norm = re.sub(r'[^A-Z0-9]', '', canonical_sku)

            match = wc_by_sku.get(canonical_sku) or wc_by_sku.get(norm) or wc_by_sku.get(raw_sku)

            status = match.get('status', '').upper() if match else 'NON PUBLIE'
            if status == 'PUBLISH':
                status = 'PUBLISH'
            elif status == 'DRAFT':
                status = 'DRAFT'
            else:
                status = 'NON PUBLIE'

            imgs = match.get('images', []) if match else []
            img_count = len(imgs)
            main_img = imgs[0]['src'] if img_count > 0 else ''
            wc_id = match.get('id', '') if match else ''
            wc_name = match.get('name', '') if match else ''

            items.append({
                'canonical_sku': canonical_sku,
                'raw_sku': raw_sku,
                'code_art': code_art,
                'ref': ref,
                'famille': cat_label,
                'taille': taille,
                'barcode': barcode,
                'prix': prix,
                'stock': stock,
                'status': status,
                'wc_id': wc_id,
                'wc_name': wc_name,
                'img_count': img_count,
                'main_img': main_img
            })

    # Sort strictly by Famille, Canonical SKU, then size
    items.sort(key=lambda x: (x['famille'], x['canonical_sku'], str(x['taille'])))

    # Compute total variants per canonical model
    canonical_model_counts = {}
    for it in items:
        m = (it['famille'], it['canonical_sku'])
        canonical_model_counts[m] = canonical_model_counts.get(m, 0) + 1

    print(f"      -> {len(items)} articles traites. Modeles canoniques unifies !")

    # 4. Build Workbook
    print("[3/4] Generation du classeur avec regroupement visuel identique pour les alias...")
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Styles
    title_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    title_font = Font(name="Segoe UI", size=15, bold=True, color="FFFFFF")
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    data_font = Font(name="Segoe UI", size=10)
    bold_font = Font(name="Segoe UI", size=10, bold=True)
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    pub_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    pub_font = Font(name="Segoe UI", size=10, bold=True, color="166534")
    draft_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    draft_font = Font(name="Segoe UI", size=10, bold=True, color="92400E")
    non_pub_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    non_pub_font = Font(name="Segoe UI", size=10, color="64748B")

    MODEL_PALETTES = [
        {"bg": "EFF6FF", "border": "93C5FD", "sku_color": "1E3A8A"}, # Soft Blue
        {"bg": "F0FDF4", "border": "86EFAC", "sku_color": "166534"}, # Soft Emerald
        {"bg": "FFFBEB", "border": "FDE68A", "sku_color": "92400E"}, # Soft Amber
        {"bg": "FAF5FF", "border": "E9D5FF", "sku_color": "6B21A8"}, # Soft Purple
        {"bg": "FFF1F2", "border": "FECDD3", "sku_color": "9F1239"}, # Soft Rose
        {"bg": "F0FDFA", "border": "99F6E4", "sku_color": "115E59"}, # Soft Teal
    ]

    # --- SHEET 00 : RESUME_PROGRESS ---
    ws_dash = wb.create_sheet(title="00_RESUME_PROGRESS")
    ws_dash.views.sheetView[0].showGridLines = True

    ws_dash.merge_cells("A1:H1")
    t1 = ws_dash["A1"]
    t1.value = "   BEST BRAND - PROGRESSION SNEAKERS & SACS (MODELES FUSIONNES)"
    t1.fill = title_fill
    t1.font = title_font
    t1.alignment = Alignment(horizontal="left", vertical="center")
    ws_dash.row_dimensions[1].height = 42

    ws_dash.merge_cells("A2:H2")
    t2 = ws_dash["A2"]
    t2.value = "   Les variantes de SKU (avec tiret, espace ou underscore) partagent le MEME MODELE et la MEME COULEUR !"
    t2.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    t2.font = Font(name="Segoe UI", size=10, italic=True, color="94A3B8")
    t2.alignment = Alignment(horizontal="left", vertical="center")
    ws_dash.row_dimensions[2].height = 22

    sp_items = [x for x in items if 'SNEAKERS' in x['famille']]
    bg_items = [x for x in items if 'BAGS' in x['famille']]

    kpis = [
        ("TOTAL SNEAKERS (ARTICLES)", len(sp_items), "A", "B", "166534"),
        ("SNEAKERS PUBLIEES", sum(1 for x in sp_items if x['status'] == 'PUBLISH'), "C", "D", "0284C7"),
        ("TOTAL SACS (ARTICLES)", len(bg_items), "E", "F", "9333EA"),
        ("SACS PUBLIES", sum(1 for x in bg_items if x['status'] == 'PUBLISH'), "G", "H", "D97706"),
    ]

    ws_dash.row_dimensions[4].height = 22
    ws_dash.row_dimensions[5].height = 34

    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    for label, val, c_start, c_end, color_hex in kpis:
        ws_dash.merge_cells(f"{c_start}4:{c_end}4")
        ws_dash.merge_cells(f"{c_start}5:{c_end}5")
        
        top = ws_dash[f"{c_start}4"]
        top.value = label
        top.fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
        top.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        top.alignment = align_center
        
        val_c = ws_dash[f"{c_start}5"]
        val_c.value = f"{val:,}".replace(",", " ")
        val_c.fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        val_c.font = Font(name="Segoe UI", size=18, bold=True, color=color_hex)
        val_c.alignment = align_center

        for col in [c_start, c_end]:
            for r in [4, 5]:
                ws_dash[f"{col}{r}"].border = thin_border

    ws_dash.merge_cells("A7:H7")
    guide = ws_dash["A7"]
    guide.value = "💡 EXEMPLE CONCRET : '6005280-001' et '6005280 001' sont regroupés ensemble dans la même couleur de modèle !"
    guide.fill = PatternFill(start_color="065F46", end_color="065F46", fill_type="solid")
    guide.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    guide.alignment = align_center
    ws_dash.row_dimensions[7].height = 28

    dash_h = ["N°", "Catégorie", "Articles Caisse", "Modèles Canoniques", "En Ligne (PUBLISH)", "Brouillon (DRAFT)", "Non Publié", "Total Photos"]
    ws_dash.row_dimensions[9].height = 26
    for c_idx, h in enumerate(dash_h, 1):
        c = ws_dash.cell(row=9, column=c_idx, value=h)
        c.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        c.font = header_font
        c.alignment = align_center
        c.border = thin_border

    cat_summary = [
        ("1", "SNEAKERS / SPERDINA", sp_items),
        ("2", "SACS / BAGS & SACOCHES", bg_items),
    ]

    r_cur = 10
    for idx_c, cat_title, cat_list in cat_summary:
        tot = len(cat_list)
        models = len({x['canonical_sku'] for x in cat_list})
        pub = sum(1 for x in cat_list if x['status'] == 'PUBLISH')
        draft = sum(1 for x in cat_list if x['status'] == 'DRAFT')
        non_pub = sum(1 for x in cat_list if x['status'] == 'NON PUBLIE')
        tot_img = sum(x['img_count'] for x in cat_list)

        ws_dash.row_dimensions[r_cur].height = 22
        vals = [idx_c, cat_title, tot, models, pub, draft, non_pub, tot_img]
        for c_idx, v in enumerate(vals, 1):
            cell = ws_dash.cell(row=r_cur, column=c_idx, value=v)
            cell.font = bold_font if c_idx == 2 else data_font
            cell.alignment = align_center if c_idx in [1, 4, 5, 6, 7] else (align_left if c_idx == 2 else align_right)
            cell.fill = PatternFill(start_color="F8FAFC" if int(idx_c) % 2 == 0 else "FFFFFF", fill_type="solid")
            cell.border = thin_border
        r_cur += 1

    for col in ws_dash.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or '')) for cell in col)
        ws_dash.column_dimensions[col_letter].width = max(max_len + 4, 15)

    # --- FUNCTION POPULATE SHEET WITH CANONICAL GROUPING ---
    headers_articles = [
        "N°", "Modèle Canonique (SKU)", "Nb Tailles Modèle", "Code Article Caisse",
        "SKU Origine Caisse", "Référence Caisse", "Famille", "Taille",
        "Code-barres", "Prix Caisse (MAD)", "Statut Web", "ID Web", "Nb Images", "Titre Web", "Photo Principale (URL)", "Stock Caisse"
    ]

    def populate_canonical_sheet(ws, items_list, sheet_title, banner_color="1E3A8A"):
        ws.views.sheetView[0].showGridLines = True
        ws.freeze_panes = "A3"

        ws.merge_cells(f"A1:{get_column_letter(len(headers_articles))}1")
        b = ws["A1"]
        b.value = f"   BEST BRAND - {sheet_title.upper()} (Total: {len(items_list)} articles avec fusion des alias)"
        b.fill = PatternFill(start_color=banner_color, end_color=banner_color, fill_type="solid")
        b.font = Font(name="Segoe UI", size=13, bold=True, color="FFFFFF")
        b.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 36

        ws.row_dimensions[2].height = 26
        for c_idx, h in enumerate(headers_articles, 1):
            c = ws.cell(row=2, column=c_idx, value=h)
            c.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
            c.font = header_font
            c.alignment = align_center
            c.border = thin_border

        model_color_map = {}
        color_idx = 0
        for it in items_list:
            m = it['canonical_sku']
            if m not in model_color_map:
                model_color_map[m] = MODEL_PALETTES[color_idx % len(MODEL_PALETTES)]
                color_idx += 1

        prev_model = None
        for r_idx, a in enumerate(items_list, 1):
            row_idx = r_idx + 2
            ws.row_dimensions[row_idx].height = 20

            model = a['canonical_sku']
            pal = model_color_map[model]
            model_bg = PatternFill(start_color=pal['bg'], end_color=pal['bg'], fill_type="solid")
            sku_font = Font(name="Segoe UI", size=10, bold=True, color=pal['sku_color'])

            is_new_model = (model != prev_model)
            top_border_style = 'medium' if is_new_model and r_idx > 1 else 'thin'
            top_border_color = '64748B' if is_new_model and r_idx > 1 else 'CBD5E1'

            cell_border = Border(
                left=Side(style='thin', color='CBD5E1'),
                right=Side(style='thin', color='CBD5E1'),
                top=Side(style=top_border_style, color=top_border_color),
                bottom=Side(style='thin', color='CBD5E1')
            )

            st = a['status']
            st_fill = pub_fill if st == 'PUBLISH' else (draft_fill if st == 'DRAFT' else non_pub_fill)
            st_font = pub_font if st == 'PUBLISH' else (draft_font if st == 'DRAFT' else non_pub_font)

            m_key = (a['famille'], a['canonical_sku'])
            sizes_in_model = canonical_model_counts.get(m_key, 1)

            vals = [
                r_idx,
                a['canonical_sku'],
                f"{sizes_in_model} taille(s)",
                a['code_art'],
                a['raw_sku'],
                a['ref'],
                a['famille'],
                a['taille'],
                str(a['barcode']),
                a['prix'],
                st,
                a['wc_id'],
                a['img_count'],
                a['wc_name'],
                a['main_img'],
                a['stock']
            ]

            for c_idx, val in enumerate(vals, 1):
                cell = ws.cell(row=row_idx, column=c_idx, value=val)
                cell.border = cell_border
                cell.fill = model_bg
                cell.font = data_font

                if c_idx == 1:
                    cell.alignment = align_center
                elif c_idx == 2: # Modèle Canonique
                    cell.alignment = align_center
                    cell.font = sku_font
                elif c_idx == 3: # Nb Tailles Modèle
                    cell.alignment = align_center
                    cell.font = Font(name="Segoe UI", size=9, italic=True, color="64748B")
                elif c_idx in [4, 5, 6]:
                    cell.alignment = align_left
                    cell.font = bold_font if c_idx == 6 else data_font
                elif c_idx == 7: # Famille
                    cell.alignment = align_center
                elif c_idx == 8: # Taille
                    cell.alignment = align_center
                    cell.font = bold_font
                elif c_idx == 9: # Barcode
                    cell.number_format = '@'
                    cell.alignment = align_center
                elif c_idx == 10: # Price
                    cell.number_format = '#,##0.00'
                    cell.alignment = align_right
                elif c_idx == 11: # Status
                    cell.fill = st_fill
                    cell.font = st_font
                    cell.alignment = align_center
                elif c_idx in [12, 13]:
                    cell.alignment = align_center
                elif c_idx == 15: # URL
                    cell.alignment = align_left
                    if str(val).startswith("http"):
                        cell.font = Font(name="Segoe UI", size=9, color="2563EB", underline="single")
                        cell.hyperlink = str(val)

            prev_model = model

        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            if col_letter in ['F', 'N', 'O']:
                ws.column_dimensions[col_letter].width = 30
            elif col_letter in ['B', 'E', 'G']:
                ws.column_dimensions[col_letter].width = 22
            elif col_letter in ['I']:
                ws.column_dimensions[col_letter].width = 18
            else:
                ws.column_dimensions[col_letter].width = 14

    # 1. Combined Sheet
    ws_all = wb.create_sheet(title="01_SNEAKERS_ET_BAGS_TOUS")
    populate_canonical_sheet(ws_all, items, "Sneakers & Bags (Fusion des Alias & Même Couleur)", "0F172A")

    # 2. Sneakers Only Sheet
    ws_snk = wb.create_sheet(title="02_SNEAKERS_PAR_MODELE")
    populate_canonical_sheet(ws_snk, sp_items, "Sneakers (Modèles Fusionnés par Couleur)", "065F46")

    # 3. Bags Only Sheet
    ws_bag = wb.create_sheet(title="03_BAGS_PAR_MODELE")
    populate_canonical_sheet(ws_bag, bg_items, "Sacs & Valises (Modèles Fusionnés par Couleur)", "0284C7")

    # 4. Modèles Uniques PUBLISH
    ws_pub = wb.create_sheet(title="04_MODELES_UNIQUES_PUBLISH")
    ws_pub.views.sheetView[0].showGridLines = True
    ws_pub.freeze_panes = "A3"

    # Group unique published models
    pub_models_map = {}
    for it in items:
        if it['status'] == 'PUBLISH':
            m = it['canonical_sku']
            if m not in pub_models_map:
                pub_models_map[m] = {
                    'canonical_sku': m,
                    'famille': it['famille'],
                    'prix': it['prix'],
                    'titre': it['wc_name'],
                    'tailles': set(),
                    'raw_skus': set()
                }
            pub_models_map[m]['tailles'].add(str(it['taille']))
            pub_models_map[m]['raw_skus'].add(it['raw_sku'])

    ws_pub.merge_cells("A1:G1")
    tp = ws_pub["A1"]
    tp.value = f"   LISTE DES MODELES UNIQUES PUBLIES EN LIGNE (Total : {len(pub_models_map)} Modèles Parents Réels)"
    tp.fill = PatternFill(start_color="065F46", end_color="065F46", fill_type="solid")
    tp.font = Font(name="Segoe UI", size=13, bold=True, color="FFFFFF")
    tp.alignment = Alignment(horizontal="left", vertical="center")
    ws_pub.row_dimensions[1].height = 36

    h_pub = ["N°", "Modèle Canonique (SKU)", "Famille", "Alias / Codes Caisse Liés", "Tailles Disponibles", "Prix Caisse (MAD)", "Titre Web"]
    ws_pub.row_dimensions[2].height = 26
    for c_idx, h in enumerate(h_pub, 1):
        c = ws_pub.cell(row=2, column=c_idx, value=h)
        c.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        c.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center", vertical="center")

    for r_idx, m in enumerate(pub_models_map.values(), 1):
        r_num = r_idx + 2
        ws_pub.row_dimensions[r_num].height = 20
        aliases_str = " • ".join(sorted(m['raw_skus']))
        tailles_str = ", ".join(sorted(m['tailles']))
        vals = [r_idx, m['canonical_sku'], m['famille'], aliases_str, tailles_str, m['prix'], m['titre']]

        row_bg = PatternFill(start_color="F8FAFC" if r_idx % 2 == 0 else "FFFFFF", fill_type="solid")
        for c_idx, v in enumerate(vals, 1):
            c = ws_pub.cell(row=r_num, column=c_idx, value=v)
            c.fill = row_bg
            c.font = Font(name="Segoe UI", size=10, bold=(c_idx in [2, 5]))
            c.border = thin_border
            if c_idx in [1, 3]:
                c.alignment = align_center
            elif c_idx == 6:
                c.number_format = "#,##0.00"
                c.alignment = align_right
            else:
                c.alignment = align_left

    for col in ws_pub.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or '')) for cell in col)
        ws_pub.column_dimensions[col_letter].width = max(max_len + 4, 16)

    # Save
    out_name = "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS.xlsx"
    out_path = os.path.join(cfg.BASE_DIR, out_name)
    wb.save(out_path)
    print(f"[4/4] Classeur principal enregistre : {out_path}")

    # Copy to Desktop with V2 fallback if locked
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    dest_direct = os.path.join(desktop, out_name)
    dest_v2 = os.path.join(desktop, "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS_V2.xlsx")

    # Save V2 first so user has immediate access
    shutil.copy2(out_path, dest_v2)
    print(f"      -> Copie V2 creee sur le Bureau (accessible immediatement) : {dest_v2}")

    try:
        shutil.copy2(out_path, dest_direct)
        print(f"      -> Classeur original sur le Bureau mis a jour : {dest_direct}")
    except Exception:
        print("      -> Classeur original sur le Bureau est ouvert dans Excel (fermez Excel pour le remplacer).")

    print("=" * 65)
    print("  ✨ NORMALISATION ET COLORATION FUSIONNEE TERMINEE AVEC SUCCES 100% !")
    print("=" * 65)

if __name__ == "__main__":
    run()

