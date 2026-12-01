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

def generate_bags_report():
    print("=" * 65)
    print("  👜 GENERATION DU RAPPORT EXCLUSIF SACS & SACOCHES...")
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

    print("[2/4] Extraction des articles SACS (SACK) et VALISES (MALETA)...")
    source_path = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    source_wb = openpyxl.load_workbook(source_path, data_only=True)

    bag_articles = []
    for sname in ['04_SACK (Bags)', '05_MALETA (Suitcases)']:
        fam_name = re.sub(r'^\d+_', '', sname).strip()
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

            bag_articles.append({
                'code_art': code_art,
                'parent_sku': parent_sku,
                'ref': ref,
                'famille': fam_name,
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

    print(f"      -> {len(bag_articles)} articles de sacs trouves.")

    print("[3/4] Construction du classeur Excel professionel pour les SACS...")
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

    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    pub_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    pub_font = Font(name="Segoe UI", size=10, bold=True, color="166534")
    draft_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    draft_font = Font(name="Segoe UI", size=10, bold=True, color="92400E")
    non_pub_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    non_pub_font = Font(name="Segoe UI", size=10, color="64748B")

    # ----------------------------------------------------
    # SHEET 00 : RESUME_BAGS
    # ----------------------------------------------------
    ws_res = wb.create_sheet(title="00_RESUME_BAGS")
    ws_res.views.sheetView[0].showGridLines = True

    ws_res.merge_cells("A1:H1")
    t1 = ws_res["A1"]
    t1.value = "   BEST BRAND - RAPPORT AUDIT DES SACS, SACOCHES & VALISES"
    t1.fill = title_fill
    t1.font = title_font
    t1.alignment = Alignment(horizontal="left", vertical="center")
    ws_res.row_dimensions[1].height = 42

    ws_res.merge_cells("A2:H2")
    t2 = ws_res["A2"]
    t2.value = "   Catalogue Officiel GestCaisse <-> WooCommerce | Statut des Sacs, Photos Studio & Codes-barres"
    t2.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    t2.font = Font(name="Segoe UI", size=10, italic=True, color="94A3B8")
    t2.alignment = Alignment(horizontal="left", vertical="center")
    ws_res.row_dimensions[2].height = 22

    # KPI Cards
    n_total = len(bag_articles)
    n_pub = sum(1 for a in bag_articles if a['status'] == 'PUBLISH')
    n_draft = sum(1 for a in bag_articles if a['status'] == 'DRAFT')
    n_non_pub = sum(1 for a in bag_articles if a['status'] == 'NON PUBLIE')
    n_imgs = sum(a['img_count'] for a in bag_articles)

    kpis = [
        ("TOTAL SACS EN CAISSE", n_total, "A", "B", "1E3A8A"),
        ("EN LIGNE (PUBLISH)", n_pub, "C", "D", "166534"),
        ("BROUILLONS (DRAFT)", n_draft, "E", "F", "D97706"),
        ("PHOTOS STUDIO PRO", n_imgs, "G", "H", "4F46E5"),
    ]

    ws_res.row_dimensions[4].height = 22
    ws_res.row_dimensions[5].height = 34

    for label, val, c_start, c_end, color_hex in kpis:
        ws_res.merge_cells(f"{c_start}4:{c_end}4")
        ws_res.merge_cells(f"{c_start}5:{c_end}5")
        
        top = ws_res[f"{c_start}4"]
        top.value = label
        top.fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
        top.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        top.alignment = align_center
        
        val_c = ws_res[f"{c_start}5"]
        val_c.value = f"{val:,}".replace(",", " ")
        val_c.fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        val_c.font = Font(name="Segoe UI", size=18, bold=True, color=color_hex)
        val_c.alignment = align_center

        for col in [c_start, c_end]:
            for r in [4, 5]:
                ws_res[f"{col}{r}"].border = thin_border

    # Highlight Banner
    ws_res.merge_cells("A7:H7")
    hb = ws_res["A7"]
    taux_pub = (n_pub / n_total * 100) if n_total > 0 else 0
    hb.value = f"👜 PERFORMANCE SACS : {n_pub} sur {n_total} Sacs Publiés en Ligne ({taux_pub:.1f}%) avec {n_imgs} Photos Produits Déployées !"
    hb.fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid") # sky blue
    hb.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    hb.alignment = align_center
    ws_res.row_dimensions[7].height = 28

    # Summary Table by Category
    ws_res.row_dimensions[9].height = 26
    sub_headers = ["N°", "Catégorie", "Total Caisse", "Publié (Web)", "Draft (Brouillon)", "Non Publié", "Taux Publication", "Total Photos"]
    for c_idx, h in enumerate(sub_headers, 1):
        c = ws_res.cell(row=9, column=c_idx, value=h)
        c.fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        c.font = header_font
        c.alignment = align_center
        c.border = thin_border

    cat_rows = [
        ("04_SACK (Bags & Sacoches)", [a for a in bag_articles if "SACK" in a['famille']]),
        ("05_MALETA (Suitcases & Valises)", [a for a in bag_articles if "MALETA" in a['famille']]),
    ]

    r_num = 10
    for idx, (cat_name, items) in enumerate(cat_rows, 1):
        tot = len(items)
        pub = sum(1 for x in items if x['status'] == 'PUBLISH')
        draft = sum(1 for x in items if x['status'] == 'DRAFT')
        non_pub = sum(1 for x in items if x['status'] == 'NON PUBLIE')
        t_rate = (pub / tot * 100) if tot > 0 else 0
        tot_img = sum(x['img_count'] for x in items)

        ws_res.row_dimensions[r_num].height = 22
        vals = [idx, cat_name, tot, pub, draft, non_pub, f"{t_rate:.1f} %", tot_img]
        for c_idx, val in enumerate(vals, 1):
            cell = ws_res.cell(row=r_num, column=c_idx, value=val)
            cell.font = bold_font if c_idx == 2 else data_font
            cell.alignment = align_center if c_idx in [1, 7] else (align_left if c_idx == 2 else align_right)
            cell.fill = PatternFill(start_color="F8FAFC" if idx % 2 == 0 else "FFFFFF", fill_type="solid")
            cell.border = thin_border
        r_num += 1

    # Total row
    ws_res.row_dimensions[r_num].height = 24
    tot_vals = ["TOTAL", "Ensemble des Sacs & Valises", n_total, n_pub, n_draft, n_non_pub, f"{taux_pub:.1f} %", n_imgs]
    for c_idx, val in enumerate(tot_vals, 1):
        cell = ws_res.cell(row=r_num, column=c_idx, value=val)
        cell.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
        cell.alignment = align_center if c_idx in [1, 7] else (align_left if c_idx == 2 else align_right)
        cell.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        cell.border = thin_border

    for col in ws_res.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or '')) for cell in col)
        ws_res.column_dimensions[col_letter].width = max(max_len + 4, 15)

    # ----------------------------------------------------
    # FUNCTION TO POPULATE LIST SHEETS
    # ----------------------------------------------------
    headers_articles = [
        "N°", "Code Article", "Modèle Parent (SKU)", "Référence Caisse (Désignation)",
        "Famille GestCaisse", "Taille", "Code-barres", "Prix Caisse (MAD)",
        "Statut Web", "ID Web", "Nb Images", "Titre Web", "Image Principale (URL)", "Stock Caisse"
    ]

    def populate_bag_sheet(ws, items, sheet_title, banner_color="0284C7"):
        ws.views.sheetView[0].showGridLines = True
        ws.freeze_panes = "A3"
        
        ws.merge_cells(f"A1:{get_column_letter(len(headers_articles))}1")
        b = ws["A1"]
        b.value = f"   BEST BRAND - {sheet_title.upper()} (Total: {len(items)} articles)"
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

        for r_idx, a in enumerate(items, 1):
            row_idx = r_idx + 2
            ws.row_dimensions[row_idx].height = 20
            st = a['status']
            st_fill = pub_fill if st == 'PUBLISH' else (draft_fill if st == 'DRAFT' else non_pub_fill)
            st_font = pub_font if st == 'PUBLISH' else (draft_font if st == 'DRAFT' else non_pub_font)

            vals = [
                r_idx,
                a['code_art'],
                a['parent_sku'],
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

            row_bg = PatternFill(start_color="F8FAFC" if r_idx % 2 == 0 else "FFFFFF", fill_type="solid")

            for c_idx, val in enumerate(vals, 1):
                cell = ws.cell(row=row_idx, column=c_idx, value=val)
                cell.border = thin_border
                cell.fill = row_bg
                cell.font = data_font

                if c_idx == 1:
                    cell.alignment = align_center
                elif c_idx in [2, 3]:
                    cell.alignment = align_center
                    cell.font = bold_font
                elif c_idx == 7: # Barcode as text
                    cell.number_format = '@'
                    cell.alignment = align_center
                elif c_idx == 8: # Price
                    cell.number_format = '#,##0.00'
                    cell.alignment = align_right
                elif c_idx == 9: # Status
                    cell.fill = st_fill
                    cell.font = st_font
                    cell.alignment = align_center
                elif c_idx in [10, 11]:
                    cell.alignment = align_center
                elif c_idx == 13: # URL
                    cell.alignment = align_left
                    if str(val).startswith("http"):
                        cell.font = Font(name="Segoe UI", size=9, color="2563EB", underline="single")
                        cell.hyperlink = str(val)

        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            if col_letter in ['D', 'L', 'M']:
                ws.column_dimensions[col_letter].width = 30
            elif col_letter in ['C', 'E']:
                ws.column_dimensions[col_letter].width = 20
            elif col_letter in ['G']:
                ws.column_dimensions[col_letter].width = 18
            else:
                ws.column_dimensions[col_letter].width = 14

    # ----------------------------------------------------
    # SHEET 01 : TOUS LES SACS (64 items)
    # ----------------------------------------------------
    ws_all = wb.create_sheet(title="01_TOUS_LES_SACS")
    populate_bag_sheet(ws_all, bag_articles, "Tous les Sacs & Sacoches (Caisse & Web)", "0369A1")

    # ----------------------------------------------------
    # SHEET 02 : SACS PUBLIES (59 items)
    # ----------------------------------------------------
    pub_bags = [a for a in bag_articles if a['status'] == 'PUBLISH']
    ws_pub = wb.create_sheet(title="02_SACS_PUBLIES_EN_LIGNE")
    populate_bag_sheet(ws_pub, pub_bags, "Sacs & Sacoches Publiés sur le Site (Publish)", "166534")

    # ----------------------------------------------------
    # SHEET 03 : A REVOIR (Drafts + Non Publié) (5 items)
    # ----------------------------------------------------
    review_bags = [a for a in bag_articles if a['status'] != 'PUBLISH']
    ws_rev = wb.create_sheet(title="03_A_REVOIR_ET_DRAFTS")
    populate_bag_sheet(ws_rev, review_bags, "Sacs à Vérifier (Brouillons & Non Publiés)", "D97706")

    # Save
    out_name = "RAPPORT_AUDIT_BAGS_SMARTCAISSE.xlsx"
    out_path = os.path.join(cfg.BASE_DIR, out_name)
    wb.save(out_path)
    print(f"[4/4] Fichier enregistre avec succes : {out_path}")

    # Copy to Desktop
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.path.exists(desktop):
        dest_desktop = os.path.join(desktop, out_name)
        try:
            shutil.copy2(out_path, dest_desktop)
            print(f"      -> Copie placee sur le Bureau (Desktop) : {dest_desktop}")
        except Exception as e:
            print(f"Warning Desktop copy: {e}")

    # Also update global Excel with Bags sheet!
    global_path = os.path.join(cfg.BASE_DIR, "RAPPORT_GLOBAL_SMARTCAISSE_ARTICLES_ET_STATUTS.xlsx")
    if os.path.exists(global_path):
        try:
            g_wb = openpyxl.load_workbook(global_path)
            if "03_BAGS_SACS_SACOCHES" not in g_wb.sheetnames:
                ws_g_bags = g_wb.create_sheet(title="03_BAGS_SACS_SACOCHES", index=3)
                populate_bag_sheet(ws_g_bags, bag_articles, "Sacs, Sacoches & Valises (Bags)", "0284C7")
                g_wb.save(global_path)
                if os.path.exists(desktop):
                    shutil.copy2(global_path, os.path.join(desktop, "RAPPORT_GLOBAL_SMARTCAISSE_ARTICLES_ET_STATUTS.xlsx"))
                print("[OK] Classeur Global egalement mis a jour avec la feuille SACS !")
        except Exception as e:
            print(f"Global wb update notice: {e}")

    print("=" * 65)
    print("  ✨ GENERATION COMPLETE DU RAPPORT BAGS AVEC SUCCES 100% !")
    print("=" * 65)

if __name__ == "__main__":
    generate_bags_report()

