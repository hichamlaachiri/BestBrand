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

def generate_full_report():
    print("=" * 65)
    print("  📊 GENERATION DU RAPPORT EXCEL SMART CAISSE & WEB...")
    print("=" * 65)

    auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
    wc_url = cfg.WEB_API_URL

    print("[1/5] Recuperation des produits WooCommerce (Publish & Drafts)...")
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

    print(f"      -> {len(all_wc)} produits trouves sur WooCommerce.")

    # Index by SKU and normalized SKU
    wc_by_sku = {}
    for p in all_wc:
        sku = (p.get('sku') or '').strip().upper()
        if sku:
            wc_by_sku[sku] = p
            norm = ''.join(c for c in sku if c.isalnum())
            wc_by_sku[norm] = p

    print("[2/5] Lecture du catalogue officiel Smart Caisse (19 familles)...")
    source_path = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    source_wb = openpyxl.load_workbook(source_path, data_only=True)

    all_articles = []
    family_stats = {}

    for sname in source_wb.sheetnames:
        if sname == '00_SYNTHESE_19_FAMILLES':
            continue
        fam_name = re.sub(r'^\d+_', '', sname).strip()
        ws = source_wb[sname]
        
        fam_total = 0
        fam_pub = 0
        fam_draft = 0
        fam_non_pub = 0
        fam_imgs = 0
        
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
            
            fam_total += 1
            if status == 'PUBLISH':
                fam_pub += 1
            elif status == 'DRAFT':
                fam_draft += 1
            else:
                fam_non_pub += 1
            fam_imgs += img_count
            
            all_articles.append({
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
            
        family_stats[fam_name] = {
            'total': fam_total,
            'pub': fam_pub,
            'draft': fam_draft,
            'non_pub': fam_non_pub,
            'imgs': fam_imgs
        }

    print(f"      -> {len(all_articles)} articles analyses dans 19 familles.")

    print("[3/5] Creation du nouveau classeur Excel haute precision...")
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # Styles
    navy_dark = "1E293B"
    navy_blue = "0F172A"
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    
    title_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    title_font = Font(name="Segoe UI", size=15, bold=True, color="FFFFFF")

    card_header_fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
    card_header_font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    card_val_font = Font(name="Segoe UI", size=18, bold=True, color="1E3A8A")

    pub_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid") # green light
    pub_font = Font(name="Segoe UI", size=10, bold=True, color="166534")
    
    draft_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid") # amber light
    draft_font = Font(name="Segoe UI", size=10, bold=True, color="92400E")
    
    non_pub_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid") # slate light
    non_pub_font = Font(name="Segoe UI", size=10, bold=False, color="64748B")

    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    data_font = Font(name="Segoe UI", size=10)
    bold_font = Font(name="Segoe UI", size=10, bold=True)
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    # ----------------------------------------------------
    # SHEET 00 : TABLEAU DE BORD (DASHBOARD)
    # ----------------------------------------------------
    ws_dash = wb.create_sheet(title="00_TABLEAU_DE_BORD")
    ws_dash.views.sheetView[0].showGridLines = True

    # Title Banner
    ws_dash.merge_cells("A1:H1")
    t_cell = ws_dash["A1"]
    t_cell.value = "   BEST BRAND - RAPPORT EXECUTIF DU CATALOGUE SMART CAISSE & WEB"
    t_cell.fill = title_fill
    t_cell.font = title_font
    t_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws_dash.row_dimensions[1].height = 42

    ws_dash.merge_cells("A2:H2")
    sub_cell = ws_dash["A2"]
    sub_cell.value = "   Synchronisation Caisse GestCaisse <-> WooCommerce | Statuts Publish, Drafts & Focus Sneakers (Images Pro)"
    sub_cell.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    sub_cell.font = Font(name="Segoe UI", size=10, italic=True, color="94A3B8")
    sub_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws_dash.row_dimensions[2].height = 22

    # KPI Summary Cards in Rows 4 to 6
    kpis = [
        ("TOTAL ARTICLES CAISSE", len(all_articles), "A", "B"),
        ("PUBLIE SUR LE SITE (PUBLISH)", sum(1 for a in all_articles if a['status'] == 'PUBLISH'), "C", "D"),
        ("BROUILLONS A VALIDER (DRAFT)", sum(1 for a in all_articles if a['status'] == 'DRAFT'), "E", "F"),
        ("NON PUBLIE (CAISSE SEULE)", sum(1 for a in all_articles if a['status'] == 'NON PUBLIE'), "G", "H"),
    ]

    ws_dash.row_dimensions[4].height = 22
    ws_dash.row_dimensions[5].height = 34

    for label, val, c_start, c_end in kpis:
        range_top = f"{c_start}4:{c_end}4"
        range_val = f"{c_start}5:{c_end}5"
        ws_dash.merge_cells(range_top)
        ws_dash.merge_cells(range_val)
        
        top_c = ws_dash[f"{c_start}4"]
        top_c.value = label
        top_c.fill = card_header_fill
        top_c.font = card_header_font
        top_c.alignment = align_center
        
        val_c = ws_dash[f"{c_start}5"]
        val_c.value = f"{val:,}".replace(",", " ")
        val_c.fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        val_c.font = card_val_font
        val_c.alignment = align_center

        for col in [c_start, c_end]:
            for r in [4, 5]:
                ws_dash[f"{col}{r}"].border = thin_border

    # Focus Sneakers Card in Row 7
    sp_total = sum(1 for a in all_articles if "SPERDINA" in a['famille'])
    sp_pub = sum(1 for a in all_articles if "SPERDINA" in a['famille'] and a['status'] == 'PUBLISH')
    sp_draft = sum(1 for a in all_articles if "SPERDINA" in a['famille'] and a['status'] == 'DRAFT')
    sp_imgs = sum(a['img_count'] for a in all_articles if "SPERDINA" in a['famille'])

    ws_dash.merge_cells("A7:H7")
    sp_card = ws_dash["A7"]
    sp_card.value = f"👟 FOCUS SNEAKERS : {sp_total} Articles en Caisse | {sp_pub} Publiés (Publish) | {sp_draft} Drafts | {sp_imgs:,} Photos Studio Pro Traitées !"
    sp_card.fill = PatternFill(start_color="065F46", end_color="065F46", fill_type="solid") # emerald dark
    sp_card.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    sp_card.alignment = align_center
    ws_dash.row_dimensions[7].height = 28

    # Family Breakdown Table in Row 9
    dash_headers = ["N°", "Famille GestCaisse", "Total Caisse", "Publié (Web)", "Draft (Brouillon)", "Non Publié", "Taux Déploiement (%)", "Images Web"]
    ws_dash.row_dimensions[9].height = 26
    for c_idx, h in enumerate(dash_headers, 1):
        cell = ws_dash.cell(row=9, column=c_idx, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = align_center
        cell.border = thin_border

    cur_row = 10
    fam_idx = 1
    for fam_name, stats in family_stats.items():
        tot = stats['total']
        pub = stats['pub']
        draft = stats['draft']
        non_pub = stats['non_pub']
        rate = (pub / tot * 100) if tot > 0 else 0
        imgs = stats['imgs']
        
        ws_dash.row_dimensions[cur_row].height = 20
        row_vals = [fam_idx, fam_name, tot, pub, draft, non_pub, f"{rate:.1f} %", imgs]
        
        is_sp = "SPERDINA" in fam_name
        r_fill = PatternFill(start_color="F0FDF4" if is_sp else ("F8FAFC" if cur_row % 2 == 0 else "FFFFFF"),
                             end_color="F0FDF4" if is_sp else ("F8FAFC" if cur_row % 2 == 0 else "FFFFFF"),
                             fill_type="solid")
        
        for c_idx, val in enumerate(row_vals, 1):
            cell = ws_dash.cell(row=cur_row, column=c_idx, value=val)
            cell.font = bold_font if is_sp or c_idx == 2 else data_font
            cell.alignment = align_center if c_idx in [1, 7] else (align_left if c_idx == 2 else align_right)
            cell.border = thin_border
            cell.fill = r_fill
            
        cur_row += 1
        fam_idx += 1

    # Total row
    ws_dash.row_dimensions[cur_row].height = 24
    tot_pub = sum(s['pub'] for s in family_stats.values())
    tot_draft = sum(s['draft'] for s in family_stats.values())
    tot_non_pub = sum(s['non_pub'] for s in family_stats.values())
    tot_all = len(all_articles)
    tot_rate = (tot_pub / tot_all * 100) if tot_all > 0 else 0
    tot_imgs = sum(s['imgs'] for s in family_stats.values())
    
    tot_vals = ["TOTAL", "Toutes les 19 Familles", tot_all, tot_pub, tot_draft, tot_non_pub, f"{tot_rate:.1f} %", tot_imgs]
    for c_idx, val in enumerate(tot_vals, 1):
        cell = ws_dash.cell(row=cur_row, column=c_idx, value=val)
        cell.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
        cell.alignment = align_center if c_idx in [1, 7] else (align_left if c_idx == 2 else align_right)
        cell.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        cell.border = thin_border

    # Auto column width for Dashboard
    for col in ws_dash.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or '')) for cell in col)
        ws_dash.column_dimensions[col_letter].width = max(max_len + 4, 14)

    # ----------------------------------------------------
    # FUNCTION TO WRITE ARTICLE SHEETS
    # ----------------------------------------------------
    headers_articles = [
        "N°", "Code Article", "Modèle Parent (SKU)", "Référence Caisse (Désignation)",
        "Famille GestCaisse", "Taille", "Code-barres", "Prix Caisse (MAD)",
        "Statut Web", "ID Web", "Nb Images", "Titre Web", "Image Principale (URL)", "Stock Caisse"
    ]

    def populate_sheet(ws, articles_list, sheet_title, banner_color="1E3A8A"):
        ws.views.sheetView[0].showGridLines = True
        ws.freeze_panes = "A3"
        
        # Title Banner
        ws.merge_cells(f"A1:{get_column_letter(len(headers_articles))}1")
        b_cell = ws["A1"]
        b_cell.value = f"   BEST BRAND - {sheet_title.upper()} (Total: {len(articles_list):,} articles)"
        b_cell.fill = PatternFill(start_color=banner_color, end_color=banner_color, fill_type="solid")
        b_cell.font = Font(name="Segoe UI", size=13, bold=True, color="FFFFFF")
        b_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 36

        # Headers Row
        ws.row_dimensions[2].height = 26
        for c_idx, h in enumerate(headers_articles, 1):
            cell = ws.cell(row=2, column=c_idx, value=h)
            cell.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
            cell.font = header_font
            cell.alignment = align_center
            cell.border = thin_border

        # Rows
        for r_idx, a in enumerate(articles_list, 1):
            r_num = r_idx + 2
            ws.row_dimensions[r_num].height = 20
            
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
            
            row_bg = PatternFill(start_color="F8FAFC" if r_idx % 2 == 0 else "FFFFFF",
                                 end_color="F8FAFC" if r_idx % 2 == 0 else "FFFFFF",
                                 fill_type="solid")

            for c_idx, val in enumerate(vals, 1):
                cell = ws.cell(row=r_num, column=c_idx, value=val)
                cell.border = thin_border
                cell.fill = row_bg
                cell.font = data_font

                # Formats
                if c_idx == 1:
                    cell.alignment = align_center
                elif c_idx in [2, 3]:
                    cell.alignment = align_center
                    cell.font = bold_font
                elif c_idx == 7: # Barcode -> string format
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

        # Auto width
        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            if col_letter in ['D', 'L', 'M']:
                ws.column_dimensions[col_letter].width = 32
            elif col_letter in ['C', 'E']:
                ws.column_dimensions[col_letter].width = 20
            elif col_letter in ['G']:
                ws.column_dimensions[col_letter].width = 18
            else:
                ws.column_dimensions[col_letter].width = 14

    # ----------------------------------------------------
    # SHEET 01 : TOUS LES ARTICLES (1919 items)
    # ----------------------------------------------------
    print("[4/5] Remplissage des feuilles detaillees...")
    ws_all = wb.create_sheet(title="01_TOUS_LES_ARTICLES")
    populate_sheet(ws_all, all_articles, "Tous les Articles Smart Caisse (Publish, Drafts & Local)", "1E3A8A")

    # ----------------------------------------------------
    # SHEET 02 : SNEAKERS & SPERDINA (479 items)
    # ----------------------------------------------------
    sneakers = [a for a in all_articles if "SPERDINA" in a['famille']]
    ws_snk = wb.create_sheet(title="02_SNEAKERS_SPERDINA")
    populate_sheet(ws_snk, sneakers, "Focus Sneakers (Sperdina) - Images Pro & Statuts", "065F46")

    # ----------------------------------------------------
    # SHEET 03 : DRAFTS A VERIFIER
    # ----------------------------------------------------
    drafts = [a for a in all_articles if a['status'] == 'DRAFT']
    ws_draft = wb.create_sheet(title="03_DRAFTS_A_VERIFIER")
    populate_sheet(ws_draft, drafts, "Brouillons WooCommerce (Drafts) à Revoir / Valider", "D97706")

    # ----------------------------------------------------
    # SHEET 04 : NON PUBLIES (LOCAL CAISSE)
    # ----------------------------------------------------
    non_pubs = [a for a in all_articles if a['status'] == 'NON PUBLIE']
    ws_non = wb.create_sheet(title="04_NON_PUBLIES_LOCAL")
    populate_sheet(ws_non, non_pubs, "Articles Existants Uniquement en Caisse (Non Déployés)", "475569")

    # Save workbook
    out_name = "RAPPORT_GLOBAL_SMARTCAISSE_ARTICLES_ET_STATUTS.xlsx"
    out_path = os.path.join(cfg.BASE_DIR, out_name)
    wb.save(out_path)
    print(f"[5/5] Enregistrement du fichier termine : {out_path}")

    # Copy to Desktop
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.path.exists(desktop):
        dest_desktop = os.path.join(desktop, out_name)
        try:
            shutil.copy2(out_path, dest_desktop)
            print(f"      -> Copie placee sur le Bureau (Desktop) : {dest_desktop}")
        except Exception as e:
            print(f"Warning: could not copy to Desktop: {e}")

    print("=" * 65)
    print("  ✨ GENERATION COMPLETE AVEC SUCCES 100% !")
    print("=" * 65)

if __name__ == "__main__":
    generate_full_report()

