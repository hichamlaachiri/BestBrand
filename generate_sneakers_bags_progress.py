import openpyxl
import requests
import json
import os
import re
import shutil
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

def generate_sneakers_and_bags_progress():
    print("=" * 65)
    print("  👟👜 GENERATION DU RAPPORT SNEAKERS & BAGS (PAR MODELE/COULEUR)...")
    print("=" * 65)

    auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
    wc_url = cfg.WEB_API_URL

    print("[1/4] Recuperation des produits WooCommerce...")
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

    wc_by_sku = {}
    for p in all_wc:
        sku = (p.get('sku') or '').strip().upper()
        if sku:
            wc_by_sku[sku] = p
            norm = ''.join(c for c in sku if c.isalnum())
            wc_by_sku[norm] = p

    print("[2/4] Lecture des articles SNEAKERS & BAGS dans GestCaisse...")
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
            parent_sku = str(r[2] or '').strip().upper()
            ref = str(r[3] or '').strip()
            taille = str(r[4] or '').strip()
            barcode = str(r[5] or '').strip()
            prix = float(r[6]) if r[6] is not None and str(r[6]).replace('.', '', 1).isdigit() else 0.0
            stock = str(r[7] or '').strip()
            
            norm = ''.join(c for c in parent_sku if c.isalnum())
            match = wc_by_sku.get(parent_sku) or wc_by_sku.get(norm)
            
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
                'code_art': code_art,
                'parent_sku': parent_sku,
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

    print(f"      -> {len(items)} articles (Sneakers + Bags) extraits.")

    # Sort by Family, then Parent SKU, then size
    items.sort(key=lambda x: (x['famille'], x['parent_sku'], str(x['taille'])))

    # Count sizes per model
    model_counts = {}
    for it in items:
        m = (it['famille'], it['parent_sku'])
        model_counts[m] = model_counts.get(m, 0) + 1

    print("[3/4] Construction du classeur Excel avec coloration par Modèle...")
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

    # Distinct Pastel Fills for alternating models
    MODEL_PALETTES = [
        {"bg": "EFF6FF", "border": "93C5FD", "sku_color": "1E3A8A"}, # Soft Blue
        {"bg": "F0FDF4", "border": "86EFAC", "sku_color": "166534"}, # Soft Emerald
        {"bg": "FFFBEB", "border": "FDE68A", "sku_color": "92400E"}, # Soft Amber
        {"bg": "FAF5FF", "border": "E9D5FF", "sku_color": "6B21A8"}, # Soft Purple
        {"bg": "FFF1F2", "border": "FECDD3", "sku_color": "9F1239"}, # Soft Rose
        {"bg": "F0FDFA", "border": "99F6E4", "sku_color": "115E59"}, # Soft Teal
    ]

    # ----------------------------------------------------
    # SHEET 00 : RESUME GLOBAL (DASHBOARD)
    # ----------------------------------------------------
    ws_dash = wb.create_sheet(title="00_RESUME_PROGRESS")
    ws_dash.views.sheetView[0].showGridLines = True

    ws_dash.merge_cells("A1:H1")
    t1 = ws_dash["A1"]
    t1.value = "   BEST BRAND - RAPPORT DE PROGRESSION : SNEAKERS & SACS"
    t1.fill = title_fill
    t1.font = title_font
    t1.alignment = Alignment(horizontal="left", vertical="center")
    ws_dash.row_dimensions[1].height = 42

    ws_dash.merge_cells("A2:H2")
    t2 = ws_dash["A2"]
    t2.value = "   Regroupement par Modèle Parent (Code Couleur par Modèle) | Statuts Caisse <-> WooCommerce"
    t2.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    t2.font = Font(name="Segoe UI", size=10, italic=True, color="94A3B8")
    t2.alignment = Alignment(horizontal="left", vertical="center")
    ws_dash.row_dimensions[2].height = 22

    # KPI Summary Cards
    sp_items = [x for x in items if 'SNEAKERS' in x['famille']]
    bg_items = [x for x in items if 'BAGS' in x['famille']]

    kpis = [
        ("TOTAL SNEAKERS (SPERDINA)", len(sp_items), "A", "B", "166534"),
        ("SNEAKERS PUBLIEES", sum(1 for x in sp_items if x['status'] == 'PUBLISH'), "C", "D", "0284C7"),
        ("TOTAL SACS (BAGS)", len(bg_items), "E", "F", "9333EA"),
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

    # Color Guide Card in Row 7
    ws_dash.merge_cells("A7:H7")
    guide = ws_dash["A7"]
    guide.value = "💡 GUIDE DE COULEUR : Chaque modèle parent (SKU) possède sa propre couleur distinctive regroupant toutes ses pointures/articles !"
    guide.fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    guide.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    guide.alignment = align_center
    ws_dash.row_dimensions[7].height = 28

    # Table of Categories
    dash_h = ["N°", "Catégorie", "Articles Caisse", "Modèles Uniques", "En Ligne (PUBLISH)", "Brouillon (DRAFT)", "Non Publié", "Total Photos"]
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
        models = len({x['parent_sku'] for x in cat_list})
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

    # Total row
    tot_all = len(items)
    tot_models = len({x['parent_sku'] for x in items})
    tot_pub = sum(1 for x in items if x['status'] == 'PUBLISH')
    tot_draft = sum(1 for x in items if x['status'] == 'DRAFT')
    tot_non_pub = sum(1 for x in items if x['status'] == 'NON PUBLIE')
    tot_imgs = sum(x['img_count'] for x in items)

    ws_dash.row_dimensions[r_cur].height = 24
    tot_vals = ["TOTAL", "Sneakers + Bags Réunis", tot_all, tot_models, tot_pub, tot_draft, tot_non_pub, tot_imgs]
    for c_idx, v in enumerate(tot_vals, 1):
        cell = ws_dash.cell(row=r_cur, column=c_idx, value=v)
        cell.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
        cell.alignment = align_center if c_idx in [1, 4, 5, 6, 7] else (align_left if c_idx == 2 else align_right)
        cell.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        cell.border = thin_border

    for col in ws_dash.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or '')) for cell in col)
        ws_dash.column_dimensions[col_letter].width = max(max_len + 4, 15)

    # ----------------------------------------------------
    # FUNCTION TO POPULATE LIST WITH MODEL COLOR CODING
    # ----------------------------------------------------
    headers_articles = [
        "N°", "Modèle Parent (SKU)", "Nb Tailles Modèle", "Code Article",
        "Référence Caisse", "Famille", "Taille", "Code-barres", "Prix Caisse (MAD)",
        "Statut Web", "ID Web", "Nb Images", "Titre Web", "Photo Principale (URL)", "Stock Caisse"
    ]

    def populate_colored_sheet(ws, items_list, sheet_title, banner_color="1E3A8A"):
        ws.views.sheetView[0].showGridLines = True
        ws.freeze_panes = "A3"

        ws.merge_cells(f"A1:{get_column_letter(len(headers_articles))}1")
        b = ws["A1"]
        b.value = f"   BEST BRAND - {sheet_title.upper()} (Total: {len(items_list)} articles regroupés par couleur de modèle)"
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

        # Group by Model and assign color palette index
        model_color_map = {}
        color_idx = 0
        for it in items_list:
            m = it['parent_sku']
            if m not in model_color_map:
                model_color_map[m] = MODEL_PALETTES[color_idx % len(MODEL_PALETTES)]
                color_idx += 1

        prev_model = None
        for r_idx, a in enumerate(items_list, 1):
            row_idx = r_idx + 2
            ws.row_dimensions[row_idx].height = 20

            model = a['parent_sku']
            pal = model_color_map[model]
            model_bg = PatternFill(start_color=pal['bg'], end_color=pal['bg'], fill_type="solid")
            sku_font = Font(name="Segoe UI", size=10, bold=True, color=pal['sku_color'])

            # Thicker top border when switching models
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

            m_key = (a['famille'], a['parent_sku'])
            sizes_in_model = model_counts.get(m_key, 1)

            vals = [
                r_idx,
                a['parent_sku'],
                f"{sizes_in_model} taille(s)",
                a['code_art'],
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
                elif c_idx == 2: # Modèle Parent (SKU)
                    cell.alignment = align_center
                    cell.font = sku_font
                elif c_idx == 3: # Nb Tailles Modèle
                    cell.alignment = align_center
                    cell.font = Font(name="Segoe UI", size=9, italic=True, color="64748B")
                elif c_idx in [4, 5]: # Code Art, Ref
                    cell.alignment = align_left
                    cell.font = bold_font
                elif c_idx == 6: # Famille
                    cell.alignment = align_center
                elif c_idx == 7: # Taille
                    cell.alignment = align_center
                    cell.font = bold_font
                elif c_idx == 8: # Barcode
                    cell.number_format = '@'
                    cell.alignment = align_center
                elif c_idx == 9: # Price
                    cell.number_format = '#,##0.00'
                    cell.alignment = align_right
                elif c_idx == 10: # Status
                    cell.fill = st_fill
                    cell.font = st_font
                    cell.alignment = align_center
                elif c_idx in [11, 12]:
                    cell.alignment = align_center
                elif c_idx == 14: # URL
                    cell.alignment = align_left
                    if str(val).startswith("http"):
                        cell.font = Font(name="Segoe UI", size=9, color="2563EB", underline="single")
                        cell.hyperlink = str(val)

            prev_model = model

        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            if col_letter in ['E', 'M', 'N']:
                ws.column_dimensions[col_letter].width = 30
            elif col_letter in ['B', 'F']:
                ws.column_dimensions[col_letter].width = 22
            elif col_letter in ['H']:
                ws.column_dimensions[col_letter].width = 18
            else:
                ws.column_dimensions[col_letter].width = 14

    # ----------------------------------------------------
    # CREATE SHEETS
    # ----------------------------------------------------
    print("[4/4] Generation des feuilles Sneakers & Bags...")
    
    # 1. Combined Sheet
    ws_all = wb.create_sheet(title="01_SNEAKERS_ET_BAGS_TOUS")
    populate_colored_sheet(ws_all, items, "Catalogue Réuni : Sneakers & Sacs (Code Couleur Modèles)", "0F172A")

    # 2. Sneakers Only Sheet
    ws_snk = wb.create_sheet(title="02_SNEAKERS_PAR_MODELE")
    populate_colored_sheet(ws_snk, sp_items, "Sneakers / Sperdina (Pointures Groupées par Modèle)", "065F46")

    # 3. Bags Only Sheet
    ws_bag = wb.create_sheet(title="03_BAGS_PAR_MODELE")
    populate_colored_sheet(ws_bag, bg_items, "Sacs, Sacoches & Valises (Groupés par Modèle)", "0284C7")

    # Save
    out_name = "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS.xlsx"
    out_path = os.path.join(cfg.BASE_DIR, out_name)
    wb.save(out_path)
    print(f"      -> Fichier enregistre : {out_path}")

    # Copy to Desktop
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.path.exists(desktop):
        dest_desktop = os.path.join(desktop, out_name)
        try:
            shutil.copy2(out_path, dest_desktop)
            print(f"      -> Copie placee sur le Bureau (Desktop) : {dest_desktop}")
        except Exception as e:
            print(f"Desktop copy warning: {e}")

    print("=" * 65)
    print("  ✨ GENERATION COMPLETE AVEC SUCCES 100% !")
    print("=" * 65)

if __name__ == "__main__":
    generate_sneakers_and_bags_progress()

