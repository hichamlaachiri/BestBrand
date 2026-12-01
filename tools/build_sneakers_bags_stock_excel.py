import openpyxl
import requests
import json
import os
import re
import shutil
import struct
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
sys.path.insert(0, PROJECT_DIR)
import backend.config as cfg
from backend.sync.local_reader import get_local_catalog
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

def main():
    print("=" * 72)
    print("  👟👜 GENERATION RAPPORT COMPLET SNEAKERS & BAGS (STOCK >= 1 EN HAUT)")
    print("=" * 72)

    # 1. Read LIVE stock quantities from SMARTBASE-2026\Article.FIC
    print("[1/5] Lecture des quantites stock reelles depuis Article.FIC...")
    fic_articles = get_local_catalog()
    qty_by_code = {}
    qty_by_ref = {}
    for a in fic_articles:
        qty_by_code[a["article_code"].upper()] = float(a.get("stock_qty", 0.0))
        qty_by_ref[a["reference"].strip().upper()] = float(a.get("stock_qty", 0.0))
    print(f"      -> {len(fic_articles)} articles charges depuis Article.FIC.")

    # 2. Load SKU Map for canonical alias grouping
    sku_map_path = os.path.join(PROJECT_DIR, "frontend", "public", "caisse_sku_map.json")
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
        return None

    # 3. Fetch WooCommerce live products (publish & draft)
    print("[2/5] Recuperation des statuts & photos en ligne depuis WooCommerce...")
    all_wc = []
    page = 1
    while True:
        r = requests.get(f"{wc_url}/products?per_page=100&page={page}&status=any", auth=auth, verify=False, timeout=25)
        if not r.ok or not r.json():
            break
        batch = r.json()
        all_wc.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    wc_by_sku = {}
    for p in all_wc:
        sku = (p.get("sku") or "").strip().upper()
        if sku:
            wc_by_sku[sku] = p
            norm = re.sub(r'[^A-Z0-9]', '', sku)
            wc_by_sku[norm] = p

    # 4. Read GestCaisse Excel families for Sneakers & Bags
    print("[3/5] Extraction Sneakers & Bags + croisement Stock Caisse + Statut Web...")
    source_path = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    source_wb = openpyxl.load_workbook(source_path, data_only=True)

    raw_items = []
    target_sheets = [
        ("08_SPERDINA (Sneakers)", "SNEAKERS (Sperdina)"),
        ("04_SACK (Bags)", "BAGS (Sacs & Sacoches)"),
        ("05_MALETA (Suitcases)", "BAGS (Valises & Maleta)")
    ]

    clean_to_canonical = {}
    for sname, cat_label in target_sheets:
        ws = source_wb[sname]
        for r in ws.iter_rows(min_row=4, values_only=True):
            if not r or not r[1]:
                continue
            code_art = str(r[1] or "").strip().upper()
            raw_sku = str(r[2] or "").strip().upper()
            ref = str(r[3] or "").strip()
            taille = str(r[4] or "").strip()
            barcode = str(r[5] or "").strip()
            prix = float(r[6]) if r[6] is not None and str(r[6]).replace(".", "", 1).isdigit() else 0.0

            # Live quantity lookup from Article.FIC
            art_qty = qty_by_code.get(code_art, qty_by_ref.get(ref.upper(), 0.0))

            clean = re.sub(r'[^A-Z0-9]', '', raw_sku)
            if clean.startswith("ART") and len(clean) > 6 and clean[3:].isalnum():
                clean = clean[3:]

            can_mapped = get_canonical_from_map(raw_sku)
            if can_mapped and clean not in clean_to_canonical:
                clean_to_canonical[clean] = can_mapped

            raw_items.append({
                "code_art": code_art,
                "raw_sku": raw_sku,
                "clean": clean,
                "ref": ref,
                "famille": cat_label,
                "taille": taille,
                "barcode": barcode,
                "prix": prix,
                "art_qty": int(round(art_qty)) if abs(art_qty - round(art_qty)) < 1e-4 else round(art_qty, 2)
            })

    for it in raw_items:
        if it["clean"] not in clean_to_canonical:
            clean_to_canonical[it["clean"]] = it["raw_sku"]

    # Build items with canonical model info & WooCommerce match
    items = []
    for it in raw_items:
        clean = it["clean"]
        canonical_sku = clean_to_canonical.get(clean, it["raw_sku"])
        can_norm = re.sub(r'[^A-Z0-9]', '', canonical_sku)

        match = wc_by_sku.get(canonical_sku) or wc_by_sku.get(can_norm) or wc_by_sku.get(clean) or wc_by_sku.get(it["raw_sku"])
        web_status = match.get("status", "").upper() if match else "NON PUBLIE"
        wc_price = float(match.get("price") or 0) if match else 0.0

        if web_status == "PUBLISH" and (it["prix"] <= 0 or wc_price <= 0):
            web_status = "PUBLISH (0 DH)"

        imgs = match.get("images", []) if match else []
        img_count = len(imgs)
        main_img = imgs[0]["src"] if img_count > 0 else ""
        wc_id = match.get("id", "") if match else ""
        wc_name = match.get("name", "") if match else ""

        items.append({
            "canonical_sku": canonical_sku,
            "clean": clean,
            "raw_sku": it["raw_sku"],
            "code_art": it["code_art"],
            "ref": it["ref"],
            "famille": it["famille"],
            "taille": it["taille"],
            "barcode": it["barcode"],
            "prix": it["prix"],
            "art_qty": it["art_qty"],
            "art_stock_status": "EN STOCK" if it["art_qty"] >= 1 else "RUPTURE (0)",
            "web_status": web_status,
            "wc_id": wc_id,
            "wc_name": wc_name,
            "img_count": img_count,
            "main_img": main_img
        })

    # Compute Model Total Qty & variant count per canonical model
    model_total_qty = {}
    model_article_counts = {}
    for it in items:
        m_key = it["canonical_sku"]
        model_total_qty[m_key] = model_total_qty.get(m_key, 0) + max(0, it["art_qty"])
        model_article_counts[m_key] = model_article_counts.get(m_key, 0) + 1

    for it in items:
        mq = model_total_qty[it["canonical_sku"]]
        it["model_total_qty"] = mq
        it["model_stock_status"] = "EN STOCK (>= 1)" if mq >= 1 else "RUPTURE (0)"
        it["nb_tailles"] = model_article_counts[it["canonical_sku"]]

    # CRITICAL SORT ORDER:
    # 1) Articles with Qté Article >= 1 STRICTLY AT THE TOP (0 before 1)!
    # 2) Within EN STOCK (>= 1) or RUPTURE (0), group by Famille then Canonical SKU (same color per model), then Taille!
    def sort_key(x):
        art_in_stock = 0 if x["art_qty"] >= 1 else 1
        fam_order = 0 if "SNEAKERS" in x["famille"] else 1
        return (art_in_stock, fam_order, x["canonical_sku"], str(x["taille"]))

    items.sort(key=sort_key)

    sp_items = [x for x in items if "SNEAKERS" in x["famille"]]
    bg_items = [x for x in items if "BAGS" in x["famille"]]
    sp_items.sort(key=lambda x: (0 if x["art_qty"] >= 1 else 1, x["canonical_sku"], str(x["taille"])))
    bg_items.sort(key=lambda x: (0 if x["art_qty"] >= 1 else 1, x["famille"], x["canonical_sku"], str(x["taille"])))

    print(f"      -> {len(items)} articles tries (Articles Qté >= 1 en HAUT, Rupture 0 en BAS).")

    # 5. Build Workbook
    print("[4/5] Construction du classeur Excel...")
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

    # --- SHEET 00 : RESUME_PROGRESS ---
    ws_dash = wb.create_sheet(title="00_RESUME_PROGRESS")
    ws_dash.views.sheetView[0].showGridLines = True

    ws_dash.merge_cells("A1:I1")
    t1 = ws_dash["A1"]
    t1.value = "   BEST BRAND - RAPPORT COMPLET SNEAKERS & BAGS (TRI STOCK >= 1 EN HAUT)"
    t1.fill = title_fill
    t1.font = title_font
    t1.alignment = Alignment(horizontal="left", vertical="center")
    ws_dash.row_dimensions[1].height = 40

    ws_dash.merge_cells("A2:I2")
    t2 = ws_dash["A2"]
    t2.value = "   Chaque modele canonique partage la MEME COULEUR | Les modeles en stock (>= 1) sont en TOP du fichier !"
    t2.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    t2.font = Font(name="Segoe UI", size=10, italic=True, color="94A3B8")
    t2.alignment = Alignment(horizontal="left", vertical="center")
    ws_dash.row_dimensions[2].height = 22

    sp_models_in = len({x["canonical_sku"] for x in sp_items if x["model_total_qty"] >= 1})
    sp_models_out = len({x["canonical_sku"] for x in sp_items if x["model_total_qty"] == 0})
    bg_models_in = len({x["canonical_sku"] for x in bg_items if x["model_total_qty"] >= 1})
    bg_models_out = len({x["canonical_sku"] for x in bg_items if x["model_total_qty"] == 0})

    kpis = [
        ("SNEAKERS STOCK >= 1 (MODELES)", sp_models_in, "A", "B", "166534"),
        ("SNEAKERS RUPTURE 0 (MODELES)", sp_models_out, "C", "D", "991B1B"),
        ("BAGS STOCK >= 1 (MODELES)", bg_models_in, "E", "F", "0284C7"),
        ("BAGS RUPTURE 0 (MODELES)", bg_models_out, "G", "I", "B45309"),
    ]
    ws_dash.row_dimensions[4].height = 22
    ws_dash.row_dimensions[5].height = 34
    for label, val, cs, ce, col_hex in kpis:
        ws_dash.merge_cells(f"{cs}4:{ce}4")
        ws_dash.merge_cells(f"{cs}5:{ce}5")
        c4 = ws_dash[f"{cs}4"]
        c4.value = label
        c4.fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
        c4.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        c4.alignment = align_center

        c5 = ws_dash[f"{cs}5"]
        c5.value = val
        c5.fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        c5.font = Font(name="Segoe UI", size=18, bold=True, color=col_hex)
        c5.alignment = align_center

    dash_h = ["N°", "Catégorie", "Total Modèles", "Modèles Stock >= 1", "Modèles Rupture (0)", "Total Pièces Stock", "PUBLISH (Web)", "DRAFT (Web)", "Non Publié"]
    ws_dash.row_dimensions[8].height = 26
    for c_idx, h in enumerate(dash_h, 1):
        c = ws_dash.cell(row=8, column=c_idx, value=h)
        c.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        c.font = header_font
        c.alignment = align_center
        c.border = thin_border

    for r_i, (cat_lbl, sub) in enumerate([("SNEAKERS / SPERDINA", sp_items), ("BAGS / SACS & VALISES", bg_items)], 9):
        ws_dash.row_dimensions[r_i].height = 22
        u_models = {}
        for x in sub:
            u_models[x["canonical_sku"]] = x
        m_tot = len(u_models)
        m_in = sum(1 for m in u_models.values() if m["model_total_qty"] >= 1)
        m_out = m_tot - m_in
        pcs_tot = sum(max(0, x["art_qty"]) for x in sub)
        m_pub = sum(1 for m in u_models.values() if "PUBLISH" in m["web_status"])
        m_drf = sum(1 for m in u_models.values() if m["web_status"] == "DRAFT")
        m_non = sum(1 for m in u_models.values() if m["web_status"] == "NON PUBLIE")

        vals = [r_i - 8, cat_lbl, m_tot, m_in, m_out, pcs_tot, m_pub, m_drf, m_non]
        for c_idx, v in enumerate(vals, 1):
            c = ws_dash.cell(row=r_i, column=c_idx, value=v)
            c.font = bold_font if c_idx in [2, 4] else data_font
            c.alignment = align_left if c_idx == 2 else align_center
            c.border = thin_border

    for col in ws_dash.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws_dash.column_dimensions[col_letter].width = max(max_len + 4, 15)

    # Helper for article sheets using USER'S OFFICIAL 8-COLUMN TEMPLATE
    headers_articles = [
        "N°", "Modèle Canonique (SKU)", "Statut Modèle",
        "Qté Article", "Statut Article", "Statut Web",
        "Code-barres", "Prix (MAD)"
    ]

    def populate_sheet(ws, items_list, title_str, banner_hex):
        ws.views.sheetView[0].showGridLines = True
        ws.freeze_panes = "A3"
        ws.merge_cells(f"A1:{get_column_letter(len(headers_articles))}1")
        b = ws["A1"]
        b.value = f"   BEST BRAND - {title_str.upper()} (Total: {len(items_list)} articles | Qté >= 1 en HAUT)"
        b.fill = PatternFill(start_color=banner_hex, end_color=banner_hex, fill_type="solid")
        b.font = Font(name="Segoe UI", size=12, bold=True, color="FFFFFF")
        b.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 34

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
            m = it["canonical_sku"]
            if m not in model_color_map:
                model_color_map[m] = MODEL_PALETTES[color_idx % len(MODEL_PALETTES)]
                color_idx += 1

        prev_model = None
        for r_idx, a in enumerate(items_list, 1):
            row_num = r_idx + 2
            ws.row_dimensions[row_num].height = 20

            model = a["canonical_sku"]
            pal = model_color_map[model]
            model_bg = PatternFill(start_color=pal["bg"], end_color=pal["bg"], fill_type="solid")
            sku_font = Font(name="Segoe UI", size=10, bold=True, color=pal["sku_color"])

            is_new_model = (model != prev_model)
            top_b_style = "medium" if is_new_model and r_idx > 1 else "thin"
            top_b_color = "475569" if is_new_model and r_idx > 1 else "CBD5E1"
            cell_border = Border(
                left=Side(style="thin", color="CBD5E1"),
                right=Side(style="thin", color="CBD5E1"),
                top=Side(style=top_b_style, color=top_b_color),
                bottom=Side(style="thin", color="CBD5E1")
            )

            ws_st = a["web_status"]
            if "PUBLISH" in ws_st:
                w_fill, w_font = pub_fill, pub_font
            elif ws_st == "DRAFT":
                w_fill, w_font = draft_fill, draft_font
            else:
                w_fill, w_font = non_pub_fill, non_pub_font

            vals = [
                r_idx,
                a["canonical_sku"],
                a["model_stock_status"],
                a["art_qty"],
                a["art_stock_status"],
                ws_st,
                str(a["barcode"]),
                a["prix"]
            ]

            for c_idx, val in enumerate(vals, 1):
                cell = ws.cell(row=row_num, column=c_idx, value=val)
                cell.border = cell_border
                cell.fill = model_bg
                cell.font = data_font

                if c_idx == 1:
                    cell.alignment = align_center
                elif c_idx == 2:
                    cell.alignment = align_center
                    cell.font = sku_font
                elif c_idx == 3:
                    cell.alignment = align_center
                    cell.fill = stock_ok_fill if a["model_total_qty"] >= 1 else stock_zero_fill
                    cell.font = stock_ok_font if a["model_total_qty"] >= 1 else stock_zero_font
                elif c_idx == 4:
                    cell.alignment = align_center
                    cell.font = stock_ok_font if a["art_qty"] >= 1 else stock_zero_font
                elif c_idx == 5:
                    cell.alignment = align_center
                    cell.fill = stock_ok_fill if a["art_qty"] >= 1 else stock_zero_fill
                    cell.font = stock_ok_font if a["art_qty"] >= 1 else stock_zero_font
                elif c_idx == 6:
                    cell.alignment = align_center
                    cell.fill = w_fill
                    cell.font = w_font
                elif c_idx == 7:
                    cell.number_format = "@"
                    cell.alignment = align_center
                elif c_idx == 8:
                    cell.number_format = "#,##0.00"
                    cell.alignment = align_right

            prev_model = model

        col_widths = {
            "A": 8,
            "B": 28,
            "C": 20,
            "D": 14,
            "E": 18,
            "F": 16,
            "G": 20,
            "H": 15
        }
        for col_letter, width in col_widths.items():
            ws.column_dimensions[col_letter].width = width

    # Sheet 01: Combined Sneakers & Bags
    ws_all = wb.create_sheet(title="01_SNEAKERS_ET_BAGS_TOUS")
    populate_sheet(ws_all, items, "Catalogue Reuni : Sneakers & Bags (Stock >= 1 en Haut)", "0F172A")

    # Sheet 02: Sneakers Only
    ws_snk = wb.create_sheet(title="02_SNEAKERS_PAR_MODELE")
    populate_sheet(ws_snk, sp_items, "Sneakers / Sperdina (Stock >= 1 en Haut + Couleur par Modele)", "065F46")

    # Sheet 03: Bags Only
    ws_bag = wb.create_sheet(title="03_BAGS_PAR_MODELE")
    populate_sheet(ws_bag, bg_items, "Bags / Sacs & Valises (Stock >= 1 en Haut + Couleur par Modele)", "0284C7")

    # Sheet 04: Unique Models Summary (Stock >= 1 at TOP!)
    ws_mod = wb.create_sheet(title="04_MODELES_UNIQUES_RESUMES")
    ws_mod.views.sheetView[0].showGridLines = True
    ws_mod.freeze_panes = "A3"

    uniq_models = {}
    for it in items:
        m = it["canonical_sku"]
        if m not in uniq_models:
            uniq_models[m] = {
                "canonical_sku": m,
                "famille": it["famille"],
                "model_total_qty": it["model_total_qty"],
                "model_stock_status": it["model_stock_status"],
                "web_status": it["web_status"],
                "prix": it["prix"],
                "wc_id": it["wc_id"],
                "wc_name": it["wc_name"],
                "sizes_in": [],
                "sizes_out": []
            }
        sz_lbl = f"{it['taille']} ({it['art_qty']})" if it["taille"] else f"Unique ({it['art_qty']})"
        if it["art_qty"] >= 1:
            uniq_models[m]["sizes_in"].append(sz_lbl)
        else:
            uniq_models[m]["sizes_out"].append(sz_lbl)

    sorted_uniq = sorted(uniq_models.values(), key=lambda x: (0 if x["model_total_qty"] >= 1 else 1, 0 if "SNEAKERS" in x["famille"] else 1, -x["model_total_qty"], x["canonical_sku"]))

    h_mod = ["N°", "Modèle Canonique (SKU)", "Famille", "Qté Stock Total", "Statut Stock", "Statut Web", "Tailles En Stock (>= 1)", "Tailles Rupture (0)", "Prix (MAD)", "ID Web", "Titre Web"]
    ws_mod.merge_cells(f"A1:{get_column_letter(len(h_mod))}1")
    tm = ws_mod["A1"]
    tm.value = f"   BEST BRAND - MODELES UNIQUES SNEAKERS & BAGS ({len(sorted_uniq)} Modeles | Stock >= 1 en HAUT)"
    tm.fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    tm.font = Font(name="Segoe UI", size=12, bold=True, color="FFFFFF")
    tm.alignment = Alignment(horizontal="left", vertical="center")
    ws_mod.row_dimensions[1].height = 34
    ws_mod.row_dimensions[2].height = 26

    for c_idx, h in enumerate(h_mod, 1):
        c = ws_mod.cell(row=2, column=c_idx, value=h)
        c.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        c.font = header_font
        c.alignment = align_center
        c.border = thin_border

    for r_i, m in enumerate(sorted_uniq, 1):
        row_n = r_i + 2
        ws_mod.row_dimensions[row_n].height = 20
        bg_row = PatternFill(start_color="F0FDF4" if m["model_total_qty"] >= 1 else "FFF1F2", fill_type="solid")
        vals = [
            r_i,
            m["canonical_sku"],
            m["famille"],
            m["model_total_qty"],
            m["model_stock_status"],
            m["web_status"],
            ", ".join(m["sizes_in"]) if m["sizes_in"] else "-",
            ", ".join(m["sizes_out"]) if m["sizes_out"] else "-",
            m["prix"],
            m["wc_id"],
            m["wc_name"]
        ]
        for c_idx, v in enumerate(vals, 1):
            c = ws_mod.cell(row=row_n, column=c_idx, value=v)
            c.fill = bg_row
            c.border = thin_border
            c.font = bold_font if c_idx in [2, 4, 5] else data_font
            if c_idx in [1, 2, 3, 4, 5, 6, 10]:
                c.alignment = align_center
            elif c_idx == 9:
                c.number_format = "#,##0.00"
                c.alignment = align_right
            else:
                c.alignment = align_left

            if c_idx == 5:
                c.fill = stock_ok_fill if m["model_total_qty"] >= 1 else stock_zero_fill
                c.font = stock_ok_font if m["model_total_qty"] >= 1 else stock_zero_font
            elif c_idx == 6:
                c.fill = pub_fill if "PUBLISH" in m["web_status"] else (draft_fill if m["web_status"] == "DRAFT" else non_pub_fill)
                c.font = pub_font if "PUBLISH" in m["web_status"] else (draft_font if m["web_status"] == "DRAFT" else non_pub_font)

    for col in ws_mod.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws_mod.column_dimensions[col_letter].width = min(max(max_len + 3, 14), 40)

    # Save workbook
    out_name = "RAPPORT_SNEAKERS_ET_BAGS_STOCK_LIVE.xlsx"
    out_path = os.path.join(PROJECT_DIR, out_name)
    wb.save(out_path)
    print(f"[5/5] Classeur sauvegarde dans workspace : {out_path}")

    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    for dest_name in ["RAPPORT_SNEAKERS_ET_BAGS_TEMPLATE.xlsx", out_name, "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS_FINAL.xlsx", "RAPPORT_SNEAKERS_ET_BAGS_PROGRESS.xlsx"]:
        dest = os.path.join(desktop, dest_name)
        try:
            shutil.copy2(out_path, dest)
            print(f"      -> Copie Desktop creee : {dest}")
        except Exception:
            print(f"      -> Desktop '{dest_name}' ouvert/verrouille dans Excel (pas remplace).")

    print("=" * 72)
    print("  ✨ RAPPORT SNEAKERS & BAGS COMPLET AVEC STOCK LIVE PRET 100% !")
    print("=" * 72)

if __name__ == "__main__":
    main()
