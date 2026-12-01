import os
import re
import sys
import json
import time
import struct
import requests
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import backend.config as cfg
from backend.sync.local_reader import get_local_catalog
import urllib3
urllib3.disable_warnings()

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL

def sort_size(sz):
    s = str(sz).strip().upper()
    order_map = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5, "XXL": 6, "2XL": 6, "3XL": 7, "TU": 999}
    if s in order_map:
        return (0, order_map[s], s)
    m = re.match(r'^(\d+(?:[.,]\d+)?)', s)
    if m:
        num = float(m.group(1).replace(',', '.'))
        return (1, num, s)
    return (2, 0, s)

def generate_report():
    print("=" * 72)
    print("  👟 RAPPORT SNEAKERS : DATABASE GESTCAISSE VS WEB (Stock >= 1 & Stock = 0)")
    print("=" * 72)

    # 1. Fetch WooCommerce Products
    print("[1/4] Récupération des données en direct depuis WooCommerce...")
    all_wc = []
    page = 1
    while True:
        r = requests.get(f"{WC_URL}/products?category=19&per_page=100&page={page}&status=any", auth=AUTH, verify=False, timeout=25)
        if not r.ok or not r.json():
            break
        batch = r.json()
        all_wc.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    wc_by_sku = {}
    for p in all_wc:
        s = (p.get("sku") or "").strip().upper()
        if s:
            wc_by_sku[s] = p
            norm = re.sub(r'[^A-Z0-9]', '', s)
            wc_by_sku[norm] = p
    print(f"      -> {len(all_wc)} produits Sneakers récupérés sur WooCommerce.")

    # 2. SKU Mapping for Canonical Models
    sku_map_path = os.path.join(cfg.BASE_DIR, "frontend", "public", "caisse_sku_map.json")
    sku_map = {}
    if os.path.exists(sku_map_path):
        try:
            with open(sku_map_path, "r", encoding="utf-8") as f:
                sku_map = json.load(f)
        except Exception:
            pass

    def get_canonical(sku):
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

    # 3. Read Database directly (Family 8 / SPERDINA)
    print("[2/4] Extraction des articles Family 8 (SPERDINA) depuis Article.FIC...")
    art_path = os.path.join(cfg.DATA_DIR, "Article.FIC")
    with open(art_path, "rb") as f:
        art_data = f.read()

    catalog = get_local_catalog()
    cat_dict = {it["article_code"]: it for it in catalog}

    raw_items = []
    for m in re.finditer(rb'AR\d{7}', art_data):
        idx = m.start()
        code = m.group(0).decode()
        tombstone = art_data[idx-8:idx]
        if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
            continue
        fam_bytes = art_data[idx-16:idx-8]
        if len(fam_bytes) == 8 and struct.unpack('<Q', fam_bytes)[0] == 8:
            it = cat_dict.get(code)
            if it:
                raw_items.append(it)

    print(f"      -> {len(raw_items)} articles actifs trouvés dans la Database.")

    # Enrich with Canonical SKU and WooCommerce Web Status
    enriched = []
    for a in raw_items:
        code_art = a["article_code"]
        parent = a["parent_sku"]
        size = str(a.get("size", "")).strip()
        barcode = str(a.get("barcode", "")).strip()
        price = float(a.get("price", 0.0))
        stk = float(a.get("stock_qty", 0.0))
        stk_clean = int(round(stk)) if abs(stk - round(stk)) < 1e-4 else round(stk, 2)

        canonical = get_canonical(parent)
        can_norm = re.sub(r'[^A-Z0-9]', '', canonical)
        raw_norm = re.sub(r'[^A-Z0-9]', '', parent)

        match = wc_by_sku.get(canonical) or wc_by_sku.get(can_norm) or wc_by_sku.get(parent) or wc_by_sku.get(raw_norm)
        web_st = match.get("status", "").upper() if match else "NON PUBLIE"
        wc_id = match.get("id", "") if match else ""
        wc_name = match.get("name", "") if match else ""

        enriched.append({
            "code_art": code_art,
            "ref": a.get("reference", ""),
            "parent_sku": parent,
            "canonical_sku": canonical,
            "size": size,
            "barcode": barcode,
            "price": price,
            "art_qty": stk_clean,
            "web_status": web_st,
            "wc_id": wc_id,
            "wc_name": wc_name
        })

    # Group model stock
    model_total_qty = {}
    for it in enriched:
        c = it["canonical_sku"]
        model_total_qty[c] = model_total_qty.get(c, 0) + max(0, it["art_qty"])

    for it in enriched:
        c = it["canonical_sku"]
        mq = model_total_qty[c]
        it["model_total_qty"] = mq
        it["model_stock_status"] = "EN STOCK (>= 1)" if mq >= 1 else "RUPTURE (0)"
        it["art_stock_status"] = "EN STOCK" if it["art_qty"] >= 1 else "RUPTURE (0)"

    # Split into the two requested datasets
    items_instock = [x for x in enriched if x["art_qty"] >= 1.0]
    items_zero = [x for x in enriched if x["art_qty"] < 1.0]

    # Sort items_instock:
    # 1. PUBLISH first, then NON PUBLIE, then DRAFT
    # 2. Group by canonical model
    # 3. Size
    def sort_key_instock(x):
        web_priority = 0 if x["web_status"] == "PUBLISH" else (1 if x["web_status"] == "NON PUBLIE" else 2)
        return (web_priority, x["canonical_sku"], sort_size(x["size"]))

    items_instock.sort(key=sort_key_instock)
    items_zero.sort(key=lambda x: (x["canonical_sku"], sort_size(x["size"])))

    print(f"[3/4] Datasets préparés :")
    print(f"      - Sheet 'Stock >= 1' : {len(items_instock)} articles")
    print(f"      - Sheet 'Stock = 0'  : {len(items_zero)} articles")

    # 4. Build Excel Workbook
    print("[4/4] Écriture du classeur Excel...")
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Styles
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
    t1.value = "   BEST BRAND - RAPPORT SNEAKERS DATABASE GESTCAISSE VS WEB"
    t1.fill = title_fill
    t1.font = title_font
    t1.alignment = align_left
    ws_kpi.row_dimensions[1].height = 40

    ws_kpi.merge_cells("A2:J2")
    t2 = ws_kpi["A2"]
    t2.value = f"   Base: {cfg.DATA_DIR} | Catégorie: SPERDINA (Famille 8) | Date: 12/11/2026"
    t2.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    t2.font = Font(name="Segoe UI", size=10, italic=True, color="94A3B8")
    t2.alignment = align_left
    ws_kpi.row_dimensions[2].height = 24

    instock_pub = sum(1 for x in items_instock if x["web_status"] == "PUBLISH")
    instock_non_pub = sum(1 for x in items_instock if x["web_status"] == "NON PUBLIE")
    instock_draft = sum(1 for x in items_instock if x["web_status"] == "DRAFT")

    kpis = [
        ("TOTAL SNEAKERS EN STOCK (>= 1)", len(items_instock), "A", "C", "166534"),
        ("PUBLIÉS SUR LE WEB (PUBLISH)", instock_pub, "D", "E", "1E40AF"),
        ("NON PUBLIÉS SUR LE WEB", instock_non_pub, "F", "H", "B45309"),
        ("EN RUPTURE DANS LA BASE (= 0)", len(items_zero), "I", "J", "991B1B")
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

    ws_kpi.row_dimensions[8].height = 26
    kpi_headers = ["Indicateur", "Valeur", "Détail"]
    for ci, h in enumerate(kpi_headers, 1):
        c = ws_kpi.cell(row=8, column=ci, value=h)
        c.fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        c.font = header_font
        c.alignment = align_center
        c.border = thin_border

    kpi_rows = [
        ("Total articles Sneakers dans GestCaisse", len(enriched), "Tous les articles actifs dans Famille 8 (SPERDINA)"),
        ("Articles avec Stock >= 1 (En Stock)", len(items_instock), "Articles actuellement disponibles dans le magasin physique"),
        ("Articles avec Stock = 0 (Rupture)", len(items_zero), "Articles épuisés en magasin"),
        ("Stock >= 1 : Articles PUBLISH sur le Web", instock_pub, "Articles visibles et commandables en ligne par les clients"),
        ("Stock >= 1 : Articles NON PUBLIE sur le Web", instock_non_pub, "Articles en magasin physique non présents sur le site"),
        ("Stock >= 1 : Articles en DRAFT sur le Web", instock_draft, "Articles en brouillon sur le site"),
        ("Total pièces physiques en Stock (>= 1)", sum(x["art_qty"] for x in items_instock), "Quantité totale de paires de sneakers en rayon"),
    ]

    for ri, (ind, val, desc) in enumerate(kpi_rows, 9):
        ws_kpi.row_dimensions[ri].height = 22
        c1 = ws_kpi.cell(row=ri, column=1, value=ind)
        c1.font = bold_font; c1.alignment = align_left; c1.border = thin_border
        c2 = ws_kpi.cell(row=ri, column=2, value=val)
        c2.font = bold_font; c2.alignment = align_center; c2.border = thin_border
        c3 = ws_kpi.cell(row=ri, column=3, value=desc)
        c3.font = data_font; c3.alignment = align_left; c3.border = thin_border

    for col in ws_kpi.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws_kpi.column_dimensions[col_letter].width = max(max_len + 4, 15)

    # OFFICIAL 10-COLUMN TEMPLATE
    headers_official = [
        "N°", "Modèle Canonique (SKU)", "Stock Modèle", "Statut Modèle",
        "Qté Article", "Statut Article", "Statut Web",
        "Taille", "Code-barres", "Prix (MAD)"
    ]

    def render_sheet(ws, items_list, banner_title, banner_hex):
        ws.views.sheetView[0].showGridLines = True
        ws.freeze_panes = "A3"

        ws.merge_cells("A1:J1")
        b = ws["A1"]
        b.value = f"   BEST BRAND - SNEAKERS / SPERDINA : {banner_title.upper()} (Total: {len(items_list)} articles)"
        b.fill = PatternFill(start_color=banner_hex, end_color=banner_hex, fill_type="solid")
        b.font = Font(name="Segoe UI", size=12, bold=True, color="FFFFFF")
        b.alignment = align_left
        ws.row_dimensions[1].height = 34

        ws.row_dimensions[2].height = 26
        for ci, h in enumerate(headers_official, 1):
            c = ws.cell(row=2, column=ci, value=h)
            c.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
            c.font = header_font
            c.alignment = align_center
            c.border = thin_border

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
            c.font = data_font; c.alignment = align_center; c.fill = row_bg; c.border = thin_border

            # Col 2: Modèle Canonique (SKU)
            c = ws.cell(row=row_num, column=2, value=a["canonical_sku"])
            c.font = Font(name="Segoe UI", size=10, bold=True, color=pal["sku_color"])
            c.alignment = align_center; c.fill = row_bg; c.border = thin_border

            # Col 3: Stock Modèle
            c = ws.cell(row=row_num, column=3, value=a["model_total_qty"])
            c.font = bold_font; c.alignment = align_center; c.fill = row_bg; c.border = thin_border

            # Col 4: Statut Modèle
            c = ws.cell(row=row_num, column=4, value=a["model_stock_status"])
            c.fill = stock_ok_fill if a["model_total_qty"] >= 1 else stock_zero_fill
            c.font = stock_ok_font if a["model_total_qty"] >= 1 else stock_zero_font
            c.alignment = align_center; c.border = thin_border

            # Col 5: Qté Article
            c = ws.cell(row=row_num, column=5, value=a["art_qty"])
            c.font = bold_font; c.alignment = align_center; c.fill = row_bg; c.border = thin_border

            # Col 6: Statut Article
            c = ws.cell(row=row_num, column=6, value=a["art_stock_status"])
            c.fill = stock_ok_fill if a["art_qty"] >= 1 else stock_zero_fill
            c.font = stock_ok_font if a["art_qty"] >= 1 else stock_zero_font
            c.alignment = align_center; c.border = thin_border

            # Col 7: Statut Web (PUBLISH / NON PUBLIE / DRAFT)
            c = ws.cell(row=row_num, column=7, value=a["web_status"])
            if a["web_status"] == "PUBLISH":
                c.fill = pub_fill; c.font = pub_font
            elif a["web_status"] == "DRAFT":
                c.fill = draft_fill; c.font = draft_font
            else:
                c.fill = non_pub_fill; c.font = non_pub_font
            c.alignment = align_center; c.border = thin_border

            # Col 8: Taille
            c = ws.cell(row=row_num, column=8, value=str(a["size"]))
            c.font = bold_font; c.alignment = align_center; c.fill = row_bg; c.border = thin_border

            # Col 9: Code-barres
            c = ws.cell(row=row_num, column=9, value=str(a["barcode"]))
            c.font = data_font; c.alignment = align_center; c.fill = row_bg; c.border = thin_border
            c.number_format = "@"

            # Col 10: Prix (MAD)
            c = ws.cell(row=row_num, column=10, value=a["price"])
            c.font = bold_font; c.alignment = align_right; c.fill = row_bg; c.border = thin_border
            c.number_format = "#,##0.00"

        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[col_letter].width = max(max_len + 3, 14)

    # EXACT SHEET NAMES REQUESTED BY USER:
    # 1. "Stock >= 1"
    ws_instock = wb.create_sheet(title="Stock >= 1")
    render_sheet(ws_instock, items_instock, "ARTICLES EN STOCK (STOCK >= 1) & STATUT WEB", "166534")

    # 2. "Stock = 0"
    ws_zero = wb.create_sheet(title="Stock = 0")
    render_sheet(ws_zero, items_zero, "ARTICLES EN RUPTURE (STOCK = 0) DANS LA BASE", "991B1B")

    out_file = "RAPPORT_SNEAKERS_DATABASE_STOCK_VS_WEB.xlsx"
    out_path = os.path.join(cfg.BASE_DIR, out_file)
    wb.save(out_path)
    print(f"\n✅ Rapport sauvegardé avec succès : {out_path}")
    print(f"   Taille : {os.path.getsize(out_path):,} octets")
    return out_path

if __name__ == "__main__":
    generate_report()

