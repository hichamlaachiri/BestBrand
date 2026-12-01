import os
import re
import struct
import json
import requests
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import backend.config as cfg
from backend.sync.local_reader import get_local_catalog
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

def build_sneakers_report():
    print("=" * 72)
    print("  👟 GENERATION RAPPORT SNEAKERS : NOUVEAUX ARTICLES & STOCK >= 1")
    print("=" * 72)

    # 1. Fetch WooCommerce catalog
    print("[1/5] Recuperation du catalogue WooCommerce en direct...")
    all_wc = []
    page = 1
    while True:
        try:
            r = requests.get(f"{wc_url}/products?per_page=100&page={page}&status=any", auth=auth, verify=False, timeout=25)
            if not r.ok or not r.json():
                break
            batch = r.json()
            all_wc.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        except Exception as e:
            print("Erreur WooCommerce:", e)
            break
    print(f"      -> {len(all_wc)} produits trouves sur WooCommerce.")

    wc_by_sku = {}
    for p in all_wc:
        sku = (p.get("sku") or "").strip().upper()
        if sku:
            wc_by_sku[sku] = p
            norm = re.sub(r'[^A-Z0-9]', '', sku)
            wc_by_sku[norm] = p

    # 2. Load SKU Map for canonical parents
    sku_map_path = os.path.join(cfg.BASE_DIR, "frontend", "public", "caisse_sku_map.json")
    sku_map = {}
    if os.path.exists(sku_map_path):
        with open(sku_map_path, "r", encoding="utf-8") as f:
            sku_map = json.load(f)

    def get_canonical_from_map(sku):
        s = str(sku or "").strip().upper()
        clean = re.sub(r'[^A-Z0-9]', '', s)
        if clean.startswith("ART") and len(clean) > 6:
            csub = clean[3:]
            if csub in sku_map:
                return sku_map[csub].get("canonical_parent", s)
        if clean in sku_map:
            return sku_map[clean].get("canonical_parent", s)
        if s in sku_map:
            return sku_map[s].get("canonical_parent", s)
        return s

    # 3. Read previous Excel to identify what articles existed previously
    prev_path = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    prev_codes = set()
    if os.path.exists(prev_path):
        prev_wb = openpyxl.load_workbook(prev_path, data_only=True)
        if "08_SPERDINA (Sneakers)" in prev_wb.sheetnames:
            ws_prev = prev_wb["08_SPERDINA (Sneakers)"]
            for row in ws_prev.iter_rows(min_row=4, values_only=True):
                if row and row[1]:
                    prev_codes.add(str(row[1]).strip().upper())
    print(f"[2/5] Anciens articles connus dans Sneakers : {len(prev_codes)}")

    # 4. Read LIVE Article.FIC directly
    print("[3/5] Lecture directe de Article.FIC dans SMARTBASE-2026...")
    art_path = os.path.join(cfg.DATA_DIR, "Article.FIC")
    with open(art_path, "rb") as f:
        art_data = f.read()

    catalog = get_local_catalog()
    cat_dict = {it["article_code"].upper(): it for it in catalog}

    # Extract all active articles for Family 8 (SPERDINA)
    f8_articles = []
    for m in re.finditer(rb'AR\d{7}', art_data):
        idx = m.start()
        code = m.group(0).decode()
        tombstone = art_data[idx-8:idx]
        if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
            continue
        fam_bytes = art_data[idx-16:idx-8]
        if len(fam_bytes) == 8:
            fid = struct.unpack('<Q', fam_bytes)[0]
            if fid == 8:
                it = cat_dict.get(code.upper())
                if it:
                    f8_articles.append(it)

    print(f"      -> {len(f8_articles)} articles trouves dans Famille 8 (SPERDINA).")

    # Enrich each article
    enriched = []
    for a in f8_articles:
        code_art = a["article_code"].upper()
        raw_desig = a["reference"]
        parent_sku = a["parent_sku"]
        size = a["size"]
        barcode = a.get("barcode", "")
        price = a.get("price", 0.0)
        stock_qty = a.get("stock_qty", 0.0)
        qty_int = int(round(stock_qty)) if abs(stock_qty - round(stock_qty)) < 1e-4 else round(stock_qty, 2)

        canonical = get_canonical_from_map(parent_sku)
        can_norm = re.sub(r'[^A-Z0-9]', '', canonical)
        raw_norm = re.sub(r'[^A-Z0-9]', '', parent_sku)

        # Match WooCommerce
        match = wc_by_sku.get(canonical) or wc_by_sku.get(can_norm) or wc_by_sku.get(parent_sku) or wc_by_sku.get(raw_norm)
        web_status = match.get("status", "").upper() if match else "NON PUBLIE"
        wc_id = match.get("id", "") if match else ""
        wc_name = match.get("name", "") if match else ""

        is_new = code_art not in prev_codes

        enriched.append({
            "code_art": code_art,
            "raw_desig": raw_desig,
            "parent_sku": parent_sku,
            "canonical_sku": canonical,
            "size": size,
            "barcode": barcode,
            "price": price,
            "art_qty": qty_int,
            "is_new": is_new,
            "web_status": web_status,
            "wc_id": wc_id,
            "wc_name": wc_name
        })

    # Group stock by canonical model
    model_total_qty = {}
    model_new_flag = {}
    for it in enriched:
        c = it["canonical_sku"]
        model_total_qty[c] = model_total_qty.get(c, 0) + max(0, it["art_qty"])
        if it["is_new"]:
            model_new_flag[c] = True

    for it in enriched:
        c = it["canonical_sku"]
        mq = model_total_qty[c]
        it["model_total_qty"] = mq
        it["model_stock_status"] = "EN STOCK (>= 1)" if mq >= 1 else "RUPTURE (0)"
        it["art_stock_status"] = "EN STOCK" if it["art_qty"] >= 1 else "RUPTURE (0)"
        it["model_has_new"] = model_new_flag.get(c, False)

    # 5. Build Datasets
    # A) ONLY NEWLY ADDED articles with stock >= 1
    new_strictly_instock = [x for x in enriched if x["is_new"] and x["art_qty"] >= 1]
    new_models_set = set(x["canonical_sku"] for x in new_strictly_instock)
    new_strictly_instock.sort(key=lambda x: (x["canonical_sku"], str(x["size"])))

    # B) NEW MODELS WITH ALL VARIANTS (Stock >= 1 on top)
    new_models_all_variants = [x for x in enriched if x["canonical_sku"] in new_models_set]
    new_models_all_variants.sort(key=lambda x: (0 if x["art_qty"] >= 1 else 1, x["canonical_sku"], str(x["size"])))

    # C) NEW MODELS NON PUBLIE SUR LE WEB
    new_non_pub = [x for x in new_strictly_instock if x["web_status"] == "NON PUBLIE"]
    new_non_pub.sort(key=lambda x: (x["canonical_sku"], str(x["size"])))

    # D) ALL SNEAKERS IN STOCK (Stock >= 1)
    all_instock = [x for x in enriched if x["art_qty"] >= 1]
    all_instock.sort(key=lambda x: (x["canonical_sku"], str(x["size"])))

    print(f"[4/5] Donnees pretes :")
    print(f"      - Nouveaux articles avec Stock >= 1 : {len(new_strictly_instock)} articles ({len(new_models_set)} modeles)")
    print(f"      - Tous les variants de ces nouveaux modeles : {len(new_models_all_variants)} articles")
    print(f"      - Nouveaux articles non publies sur web : {len(new_non_pub)} articles")
    print(f"      - Total sneakers en stock (tous confondus) : {len(all_instock)} articles")

    # 6. Create Excel Workbook
    print("[5/5] Ecriture du fichier Excel avec template officiel...")
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    title_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    title_font = Font(name="Segoe UI", size=14, bold=True, color="FFFFFF")
    header_font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    data_font = Font(name="Segoe UI", size=10)
    bold_font = Font(name="Segoe UI", size=10, bold=True)
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    stock_ok_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    stock_ok_font = Font(name="Segoe UI", size=10, bold=True, color="166534")
    stock_zero_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    stock_zero_font = Font(name="Segoe UI", size=10, bold=True, color="991B1B")

    pub_fill = PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid")
    pub_font = Font(name="Segoe UI", size=10, bold=True, color="1E40AF")
    draft_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    draft_font = Font(name="Segoe UI", size=10, bold=True, color="92400E")
    non_pub_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    non_pub_font = Font(name="Segoe UI", size=10, color="64748B")

    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1")
    )

    MODEL_PALETTES = [
        {"bg": "EFF6FF", "sku_color": "1E3A8A"}, # Soft Blue
        {"bg": "F0FDF4", "sku_color": "166534"}, # Soft Emerald
        {"bg": "FFFBEB", "sku_color": "92400E"}, # Soft Amber
        {"bg": "FAF5FF", "sku_color": "6B21A8"}, # Soft Purple
        {"bg": "FFF1F2", "sku_color": "9F1239"}, # Soft Rose
        {"bg": "F0FDFA", "sku_color": "115E59"}, # Soft Teal
    ]

    # --- SHEET 00 : RESUME & KPI ---
    ws_kpi = wb.create_sheet(title="00_RESUME_KPI")
    ws_kpi.views.sheetView[0].showGridLines = True

    ws_kpi.merge_cells("A1:J1")
    t1 = ws_kpi["A1"]
    t1.value = "   BEST BRAND - RAPPORT NOUVEAUX SNEAKERS & STOCK LIVE GESTCAISSE"
    t1.fill = title_fill
    t1.font = title_font
    t1.alignment = align_left
    ws_kpi.row_dimensions[1].height = 40

    ws_kpi.merge_cells("A2:J2")
    t2 = ws_kpi["A2"]
    t2.value = "   Base de donnees: C:\\SMART gestcaisse\\SMARTBASE-2026 | Date mise a jour: 12 Novembre 2026"
    t2.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    t2.font = Font(name="Segoe UI", size=10, italic=True, color="94A3B8")
    t2.alignment = align_left
    ws_kpi.row_dimensions[2].height = 24

    kpis = [
        ("NOUVEAUX ARTICLES (STOCK >= 1)", len(new_strictly_instock), "A", "C", "166534"),
        ("NOUVEAUX MODELES AJOUTES", len(new_models_set), "D", "E", "1E40AF"),
        ("TOTAL SNEAKERS EN STOCK", len(all_instock), "F", "H", "0284C7"),
        ("NOUVEAUX NON PUBLIES WEB", len(set(x["canonical_sku"] for x in new_non_pub)), "I", "J", "B45309")
    ]
    ws_kpi.row_dimensions[4].height = 22
    ws_kpi.row_dimensions[5].height = 34
    for label, val, cs, ce, col_hex in kpis:
        ws_kpi.merge_cells(f"{cs}4:{ce}4")
        ws_kpi.merge_cells(f"{cs}5:{ce}5")
        c4 = ws_kpi[f"{cs}4"]
        c4.value = label
        c4.fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
        c4.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        c4.alignment = align_center

        c5 = ws_kpi[f"{cs}5"]
        c5.value = val
        c5.fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        c5.font = Font(name="Segoe UI", size=18, bold=True, color=col_hex)
        c5.alignment = align_center

    # KPI Table
    ws_kpi.row_dimensions[8].height = 26
    kpi_headers = ["Indicateur", "Valeur", "Description detaillee"]
    for ci, h in enumerate(kpi_headers, 1):
        c = ws_kpi.cell(row=8, column=ci, value=h)
        c.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        c.font = header_font
        c.alignment = align_center
        c.border = thin_border

    kpi_rows = [
        ("Nouveaux articles ajoutes dans GestCaisse avec Stock >= 1", len(new_strictly_instock), "Articles ajoutes dans Article.FIC avec Qte >= 1"),
        ("Nouveaux modeles canoniques concernes", len(new_models_set), "Modeles uniques correspondant aux nouveaux articles"),
        ("Total pieces physiques en stock (nouveaux)", sum(x["art_qty"] for x in new_strictly_instock), "Somme des quantites physiques des nouveaux articles"),
        ("Nouveaux modeles deja PUBLISH sur le Web", len(set(x["canonical_sku"] for x in new_strictly_instock if x["web_status"] == "PUBLISH")), "Modeles deja en ligne sur le site"),
        ("Nouveaux modeles en DRAFT sur le Web", len(set(x["canonical_sku"] for x in new_strictly_instock if x["web_status"] == "DRAFT")), "Modeles en brouillon sur le site"),
        ("Nouveaux modeles NON PUBLIES sur le Web", len(set(x["canonical_sku"] for x in new_strictly_instock if x["web_status"] == "NON PUBLIE")), "Modeles a scraper / publier en priorite"),
        ("Total catalogue Sneakers dans GestCaisse", len(f8_articles), "Tous les articles actifs dans Famille 8 (SPERDINA)"),
        ("Total articles Sneakers avec Stock >= 1", len(all_instock), "Tous les articles Sneakers en stock dans le magasin"),
        ("Total modeles Sneakers avec Stock >= 1", len(set(x["canonical_sku"] for x in all_instock)), "Tous les modeles de Sneakers ayant au moins 1 taille dispo"),
    ]

    for ri, (ind, val, desc) in enumerate(kpi_rows, 9):
        ws_kpi.row_dimensions[ri].height = 22
        c1 = ws_kpi.cell(row=ri, column=1, value=ind)
        c1.font = bold_font
        c1.alignment = align_left
        c1.border = thin_border

        c2 = ws_kpi.cell(row=ri, column=2, value=val)
        c2.font = bold_font
        c2.alignment = align_center
        c2.border = thin_border

        c3 = ws_kpi.cell(row=ri, column=3, value=desc)
        c3.font = data_font
        c3.alignment = align_left
        c3.border = thin_border

    for col in ws_kpi.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws_kpi.column_dimensions[col_letter].width = max(max_len + 4, 15)

    # EXACT 10-COLUMN TEMPLATE REQUESTED BY USER
    headers_official = [
        "N°", "Modèle Canonique (SKU)", "Stock Modèle", "Statut Modèle",
        "Qté Article", "Statut Article", "Statut Web",
        "Taille", "Code-barres", "Prix (MAD)"
    ]

    def render_sheet(ws, items_list, banner_title, banner_hex):
        ws.views.sheetView[0].showGridLines = True
        ws.freeze_panes = "A3"

        # Banner
        ws.merge_cells("A1:J1")
        b = ws["A1"]
        b.value = f"   BEST BRAND - {banner_title.upper()} (Total: {len(items_list)} articles)"
        b.fill = PatternFill(start_color=banner_hex, end_color=banner_hex, fill_type="solid")
        b.font = Font(name="Segoe UI", size=12, bold=True, color="FFFFFF")
        b.alignment = align_left
        ws.row_dimensions[1].height = 34

        # Headers
        ws.row_dimensions[2].height = 26
        for ci, h in enumerate(headers_official, 1):
            c = ws.cell(row=2, column=ci, value=h)
            c.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
            c.font = header_font
            c.alignment = align_center
            c.border = thin_border

        # Model palette assignment
        model_color_map = {}
        c_idx = 0
        for it in items_list:
            m = it["canonical_sku"]
            if m not in model_color_map:
                model_color_map[m] = MODEL_PALETTES[c_idx % len(MODEL_PALETTES)]
                c_idx += 1

        for r_idx, a in enumerate(items_list, 1):
            row_num = r_idx + 2
            ws.row_dimensions[row_num].height = 20
            pal = model_color_map[a["canonical_sku"]]
            row_bg = PatternFill(start_color=pal["bg"], end_color=pal["bg"], fill_type="solid")

            # Col 1: N°
            c = ws.cell(row=row_num, column=1, value=r_idx)
            c.font = data_font
            c.alignment = align_center
            c.fill = row_bg
            c.border = thin_border

            # Col 2: Modèle Canonique (SKU)
            c = ws.cell(row=row_num, column=2, value=a["canonical_sku"])
            c.font = Font(name="Segoe UI", size=10, bold=True, color=pal["sku_color"])
            c.alignment = align_center
            c.fill = row_bg
            c.border = thin_border

            # Col 3: Stock Modèle
            c = ws.cell(row=row_num, column=3, value=a["model_total_qty"])
            c.font = bold_font
            c.alignment = align_center
            c.fill = row_bg
            c.border = thin_border

            # Col 4: Statut Modèle
            c = ws.cell(row=row_num, column=4, value=a["model_stock_status"])
            if a["model_total_qty"] >= 1:
                c.fill = stock_ok_fill
                c.font = stock_ok_font
            else:
                c.fill = stock_zero_fill
                c.font = stock_zero_font
            c.alignment = align_center
            c.border = thin_border

            # Col 5: Qté Article
            c = ws.cell(row=row_num, column=5, value=a["art_qty"])
            c.font = bold_font
            c.alignment = align_center
            c.fill = row_bg
            c.border = thin_border

            # Col 6: Statut Article
            c = ws.cell(row=row_num, column=6, value=a["art_stock_status"])
            if a["art_qty"] >= 1:
                c.fill = stock_ok_fill
                c.font = stock_ok_font
            else:
                c.fill = stock_zero_fill
                c.font = stock_zero_font
            c.alignment = align_center
            c.border = thin_border

            # Col 7: Statut Web
            c = ws.cell(row=row_num, column=7, value=a["web_status"])
            if a["web_status"] == "PUBLISH":
                c.fill = pub_fill
                c.font = pub_font
            elif a["web_status"] == "DRAFT":
                c.fill = draft_fill
                c.font = draft_font
            else:
                c.fill = non_pub_fill
                c.font = non_pub_font
            c.alignment = align_center
            c.border = thin_border

            # Col 8: Taille
            c = ws.cell(row=row_num, column=8, value=str(a["size"]))
            c.font = bold_font
            c.alignment = align_center
            c.fill = row_bg
            c.border = thin_border

            # Col 9: Code-barres
            c = ws.cell(row=row_num, column=9, value=str(a["barcode"]))
            c.font = data_font
            c.alignment = align_center
            c.fill = row_bg
            c.border = thin_border
            c.number_format = "@"

            # Col 10: Prix (MAD)
            c = ws.cell(row=row_num, column=10, value=a["price"])
            c.font = bold_font
            c.alignment = align_right
            c.fill = row_bg
            c.border = thin_border
            c.number_format = "#,##0.00"

        # Widths
        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[col_letter].width = max(max_len + 3, 14)

    # Sheet 1: NOUVEAUX SNEAKERS STOCK >= 1 (Core user request)
    ws1 = wb.create_sheet(title="01_NOUVEAUX_SNEAKERS_STOCK_1")
    render_sheet(ws1, new_strictly_instock, "NOUVEAUX SNEAKERS AJOUTES (STOCK >= 1 UNIQUEMENT)", "166534")

    # Sheet 2: NOUVEAUX MODELES AVEC TOUTES LEURS TAILLES
    ws2 = wb.create_sheet(title="02_NOUVEAUX_MODELES_COMPLETS")
    render_sheet(ws2, new_models_all_variants, "NOUVEAUX MODELES SNEAKERS (TOUTES LES TAILLES - STOCK >= 1 EN HAUT)", "0284C7")

    # Sheet 3: NOUVEAUX MODELES NON PUBLIES SUR LE WEB
    ws3 = wb.create_sheet(title="03_NOUVEAUX_NON_PUBLIES_WEB")
    render_sheet(ws3, new_non_pub, "NOUVEAUX SNEAKERS NON PUBLIES SUR LE WEB (A SCRAPER / METTRE EN LIGNE)", "B45309")

    # Sheet 4: TOUS LES SNEAKERS EN STOCK DANS LE MAGASIN
    ws4 = wb.create_sheet(title="04_TOUS_SNEAKERS_EN_STOCK")
    render_sheet(ws4, all_instock, "TOUS LES SNEAKERS EN STOCK DANS GESTCAISSE (STOCK >= 1)", "0F172A")

    out_file = "RAPPORT_SNEAKERS_NOUVEAUX_STOCK_GESTCAISSE.xlsx"
    out_path = os.path.join(cfg.BASE_DIR, out_file)
    wb.save(out_path)
    print(f"\n✅ Classeur Excel sauvegarde avec succes : {out_path}")
    print(f"   Taille : {os.path.getsize(out_path):,} octets")
    return out_path

if __name__ == "__main__":
    build_sneakers_report()

