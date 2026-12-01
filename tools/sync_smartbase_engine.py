import os
import re
import sys
import json
import time
import struct
import datetime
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

REPORTS_DIR = os.path.join(cfg.BASE_DIR, "Rapports_Arrivages")
os.makedirs(REPORTS_DIR, exist_ok=True)

DATA_SNAPSHOT_FILE = os.path.join(cfg.BASE_DIR, "backend", "data", "smartbase_baseline.json")
os.makedirs(os.path.dirname(DATA_SNAPSHOT_FILE), exist_ok=True)

def run_smartbase_sync(export_excel=True, update_caisse_json=True, baseline_update=True):
    start_time = time.time()
    timestamp_str = datetime.datetime.now().strftime("%Y-%m-%d_%Hh%M")
    date_display = datetime.datetime.now().strftime("%d/%m/%Y à %H:%M")

    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] 🚀 Démarrage Synchronisation SmartBase...")

    # 1. Fetch WooCommerce Products
    auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
    wc_url = cfg.WEB_API_URL
    wc_by_sku = {}
    try:
        page = 1
        all_wc = []
        while True:
            r = requests.get(f"{wc_url}/products?per_page=100&page={page}&status=any", auth=auth, verify=False, timeout=20)
            if not r.ok or not r.json():
                break
            batch = r.json()
            all_wc.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        for p in all_wc:
            sku = (p.get("sku") or "").strip().upper()
            if sku:
                wc_by_sku[sku] = p
                clean = re.sub(r'[^A-Z0-9]', '', sku)
                wc_by_sku[clean] = p
        print(f"      -> {len(all_wc)} produits chargés depuis WooCommerce.")
    except Exception as e:
        print(f"      ⚠️ Erreur fetch WooCommerce (mode hors-ligne): {e}")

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

    # 3. Read Baseline from Official Baseline Catalog (GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx)
    baseline_codes = set()
    prev_excel = os.path.join(cfg.BASE_DIR, "GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx")
    if os.path.exists(prev_excel):
        try:
            p_wb = openpyxl.load_workbook(prev_excel, data_only=True)
            for sname in p_wb.sheetnames:
                if sname.startswith("00_"):
                    continue
                ws = p_wb[sname]
                for row in ws.iter_rows(min_row=4, values_only=True):
                    if row and row[1]:
                        baseline_codes.add(str(row[1]).strip().upper())
            print(f"      -> Baseline catalogue officiel chargée: {len(baseline_codes)} articles.")
        except Exception as e:
            print(f"      ⚠️ Erreur lecture baseline excel: {e}")

    # 4. Read LIVE Article.FIC directly
    art_path = os.path.join(cfg.DATA_DIR, "Article.FIC")
    if not os.path.exists(art_path):
        raise FileNotFoundError(f"Fichier de base de données introuvable: {art_path}")

    with open(art_path, "rb") as f:
        art_data = f.read()

    catalog = get_local_catalog()
    cat_dict = {it["article_code"].upper(): it for it in catalog}

    all_active_articles = []
    current_snapshot = {}

    for m in re.finditer(rb'AR\d{7}', art_data):
        idx = m.start()
        code = m.group(0).decode().upper()
        tombstone = art_data[idx-8:idx]
        if tombstone == b'\xff'*8 or tombstone[:4] == b'\xff'*4:
            continue
        fam_bytes = art_data[idx-16:idx-8]
        fam_id = struct.unpack('<Q', fam_bytes)[0] if len(fam_bytes) == 8 else 0

        it = cat_dict.get(code)
        if not it:
            continue

        stk = float(it.get("stock_qty", 0.0))
        stk_clean = int(round(stk)) if abs(stk - round(stk)) < 1e-4 else round(stk, 2)
        parent = it.get("parent_sku", "")
        canonical = get_canonical(parent)
        can_clean = re.sub(r'[^A-Z0-9]', '', canonical)
        raw_clean = re.sub(r'[^A-Z0-9]', '', parent)

        # Web status match
        match = wc_by_sku.get(canonical) or wc_by_sku.get(can_clean) or wc_by_sku.get(parent) or wc_by_sku.get(raw_clean)
        web_status = match.get("status", "").upper() if match else "NON PUBLIE"
        wc_id = match.get("id", "") if match else ""
        wc_name = match.get("name", "") if match else ""
        wc_img = match.get("images", [{}])[0].get("src", "") if match and match.get("images") else ""

        is_new_article = code not in baseline_codes
        prev_stk = 0.0
        stock_changed = False

        item_data = {
            "code_art": code,
            "raw_desig": it.get("reference", ""),
            "parent_sku": parent,
            "canonical_sku": canonical,
            "family_id": fam_id,
            "size": str(it.get("size", "")),
            "barcode": str(it.get("barcode", "")),
            "price": float(it.get("price", 0.0)),
            "art_qty": stk_clean,
            "is_new": is_new_article,
            "prev_stock": prev_stk,
            "stock_changed": stock_changed,
            "web_status": web_status,
            "wc_id": wc_id,
            "wc_name": wc_name,
            "wc_image": wc_img
        }
        all_active_articles.append(item_data)
        current_snapshot[code] = {
            "sku": canonical,
            "ref": it.get("reference", ""),
            "stock": stk_clean,
            "family_id": fam_id
        }

    # Group stock by canonical model
    model_total_qty = {}
    for it in all_active_articles:
        c = it["canonical_sku"]
        model_total_qty[c] = model_total_qty.get(c, 0) + max(0, it["art_qty"])

    for it in all_active_articles:
        c = it["canonical_sku"]
        mq = model_total_qty[c]
        it["model_total_qty"] = mq
        it["model_stock_status"] = "EN STOCK (>= 1)" if mq >= 1 else "RUPTURE (0)"
        it["art_stock_status"] = "EN STOCK" if it["art_qty"] >= 1 else "RUPTURE (0)"

    # Filter Datasets
    # 1. New articles with Stock >= 1
    new_in_stock = [x for x in all_active_articles if x["is_new"] and x["art_qty"] >= 1]
    new_models_set = set(x["canonical_sku"] for x in new_in_stock)

    # 2. Sneakers specific (Family 8)
    new_sneakers_in_stock = [x for x in new_in_stock if x["family_id"] == 8]
    new_sneakers_models_set = set(x["canonical_sku"] for x in new_sneakers_in_stock)

    # 3. New Models with all their sizes (variants)
    new_models_all_variants = [x for x in all_active_articles if x["canonical_sku"] in new_models_set]
    new_models_all_variants.sort(key=lambda x: (0 if x["art_qty"] >= 1 else 1, x["canonical_sku"], str(x["size"])))

    # 4. New non published
    new_non_pub = [x for x in new_in_stock if x["web_status"] == "NON PUBLIE"]
    new_non_pub.sort(key=lambda x: (x["canonical_sku"], str(x["size"])))

    # 5. All items in stock
    all_in_stock = [x for x in all_active_articles if x["art_qty"] >= 1]

    # Export Excel if requested
    excel_path = None
    latest_excel_path = None
    if export_excel and new_in_stock:
        excel_name = f"ARRIVAGE_SMARTBASE_{timestamp_str}.xlsx"
        excel_path = os.path.join(REPORTS_DIR, excel_name)
        latest_excel_path = os.path.join(REPORTS_DIR, "DERNIER_ARRIVAGE.xlsx")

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
            {"bg": "EFF6FF", "sku_color": "1E3A8A"},
            {"bg": "F0FDF4", "sku_color": "166534"},
            {"bg": "FFFBEB", "sku_color": "92400E"},
            {"bg": "FAF5FF", "sku_color": "6B21A8"},
            {"bg": "FFF1F2", "sku_color": "9F1239"},
            {"bg": "F0FDFA", "sku_color": "115E59"},
        ]

        # Dashboard sheet
        ws_kpi = wb.create_sheet(title="00_RESUME_ARRIVAGE")
        ws_kpi.views.sheetView[0].showGridLines = True

        ws_kpi.merge_cells("A1:J1")
        t1 = ws_kpi["A1"]
        t1.value = f"   BEST BRAND - NOUVEAUX ARRIVAGES SMARTBASE ({date_display})"
        t1.fill = title_fill
        t1.font = title_font
        t1.alignment = align_left
        ws_kpi.row_dimensions[1].height = 40

        ws_kpi.merge_cells("A2:J2")
        t2 = ws_kpi["A2"]
        t2.value = f"   Base: {cfg.DATA_DIR} | Rapport généré automatiquement le {date_display}"
        t2.fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        t2.font = Font(name="Segoe UI", size=10, italic=True, color="94A3B8")
        t2.alignment = align_left
        ws_kpi.row_dimensions[2].height = 24

        kpis = [
            ("NOUVEAUX ARTICLES (STOCK >= 1)", len(new_in_stock), "A", "C", "166534"),
            ("NOUVEAUX MODELES DETECTES", len(new_models_set), "D", "E", "1E40AF"),
            ("TOTAL SNEAKERS EN STOCK", len([x for x in all_in_stock if x["family_id"] == 8]), "F", "H", "0284C7"),
            ("A SCRAPER (NON PUBLIE)", len(set(x["canonical_sku"] for x in new_non_pub)), "I", "J", "B45309")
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
            b.value = f"   BEST BRAND - {banner_title.upper()} (Total: {len(items_list)} articles)"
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

                c1 = ws.cell(row=row_num, column=1, value=r_idx)
                c1.font = data_font
                c1.alignment = align_center
                c1.fill = row_bg
                c1.border = thin_border

                c2 = ws.cell(row=row_num, column=2, value=a["canonical_sku"])
                c2.font = Font(name="Segoe UI", size=10, bold=True, color=pal["sku_color"])
                c2.alignment = align_center
                c2.fill = row_bg
                c2.border = thin_border

                c3 = ws.cell(row=row_num, column=3, value=a["model_total_qty"])
                c3.font = bold_font
                c3.alignment = align_center
                c3.fill = row_bg
                c3.border = thin_border

                c4 = ws.cell(row=row_num, column=4, value=a["model_stock_status"])
                c4.fill = stock_ok_fill if a["model_total_qty"] >= 1 else stock_zero_fill
                c4.font = stock_ok_font if a["model_total_qty"] >= 1 else stock_zero_font
                c4.alignment = align_center
                c4.border = thin_border

                c5 = ws.cell(row=row_num, column=5, value=a["art_qty"])
                c5.font = bold_font
                c5.alignment = align_center
                c5.fill = row_bg
                c5.border = thin_border

                c6 = ws.cell(row=row_num, column=6, value=a["art_stock_status"])
                c6.fill = stock_ok_fill if a["art_qty"] >= 1 else stock_zero_fill
                c6.font = stock_ok_font if a["art_qty"] >= 1 else stock_zero_font
                c6.alignment = align_center
                c6.border = thin_border

                c7 = ws.cell(row=row_num, column=7, value=a["web_status"])
                if a["web_status"] == "PUBLISH":
                    c7.fill = pub_fill; c7.font = pub_font
                elif a["web_status"] == "DRAFT":
                    c7.fill = draft_fill; c7.font = draft_font
                else:
                    c7.fill = non_pub_fill; c7.font = non_pub_font
                c7.alignment = align_center
                c7.border = thin_border

                c8 = ws.cell(row=row_num, column=8, value=str(a["size"]))
                c8.font = bold_font
                c8.alignment = align_center
                c8.fill = row_bg
                c8.border = thin_border

                c9 = ws.cell(row=row_num, column=9, value=str(a["barcode"]))
                c9.font = data_font
                c9.alignment = align_center
                c9.fill = row_bg
                c9.border = thin_border
                c9.number_format = "@"

                c10 = ws.cell(row=row_num, column=10, value=a["price"])
                c10.font = bold_font
                c10.alignment = align_right
                c10.fill = row_bg
                c10.border = thin_border
                c10.number_format = "#,##0.00"

            for col in ws.columns:
                col_letter = get_column_letter(col[0].column)
                max_len = max(len(str(cell.value or "")) for cell in col)
                ws.column_dimensions[col_letter].width = max(max_len + 3, 14)

        # Sheets
        ws1 = wb.create_sheet(title="01_NOUVEAUX_ARRIVAGES_STOCK_1")
        render_sheet(ws1, new_in_stock, "NOUVEAUX ARTICLES AJOUTES (STOCK >= 1 UNIQUEMENT)", "166534")

        ws2 = wb.create_sheet(title="02_NOUVEAUX_MODELES_COMPLETS")
        render_sheet(ws2, new_models_all_variants, "NOUVEAUX MODELES (TOUTES LES TAILLES - EN STOCK EN HAUT)", "0284C7")

        ws3 = wb.create_sheet(title="03_A_SCRAPER_NON_PUBLIES")
        render_sheet(ws3, new_non_pub, "NOUVEAUX MODELES NON PUBLIES (A SCRAPER / METTRE EN LIGNE)", "B45309")

        wb.save(excel_path)
        try:
            import shutil
            shutil.copy2(excel_path, latest_excel_path)
        except Exception:
            pass
        print(f"      -> Rapport Excel sauvegardé: {excel_path}")

    # 5. Export caisse_stock.json and caisse_barcodes.json using official exporter
    if update_caisse_json:
        try:
            from tools.export_caisse_json import main as export_caisse_main
            export_caisse_main()
            print("      -> caisse_stock.json et caisse_barcodes.json mis à jour pour le Web.")
        except Exception as e:
            print(f"      ⚠️ Erreur export caisse_stock.json: {e}")

    # 6. Save sync record (history log without overwriting official baseline)
    try:
        sync_log_file = os.path.join(cfg.BASE_DIR, "backend", "data", "smartbase_last_sync.json")
        with open(sync_log_file, "w", encoding="utf-8") as f:
            json.dump({
                "last_sync": timestamp_str,
                "date_display": date_display,
                "total_articles": len(current_snapshot)
            }, f, indent=2)
    except Exception as e:
        print(f"      ⚠️ Erreur sauvegarde sync log: {e}")

    elapsed = round(time.time() - start_time, 2)
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] ✅ Synchronisation terminée en {elapsed}s.")

    # Sneakers specific stats (Main Arrivage Focus)
    new_sneakers_in_stock = [x for x in all_active_articles if x["family_id"] == 8 and x["is_new"] and x["art_qty"] >= 1]
    new_sneakers_models_set = set(x["canonical_sku"] for x in new_sneakers_in_stock)
    total_sneakers_in_stock = len([x for x in all_active_articles if x["family_id"] == 8 and x["art_qty"] >= 1])
    new_sneakers_non_pub = [x for x in new_sneakers_in_stock if x["web_status"] == "NON PUBLIE"]
    new_sneakers_non_pub_models = set(x["canonical_sku"] for x in new_sneakers_non_pub)

    # Unique summary for models
    summary_models = []
    seen_m = set()
    for x in new_sneakers_in_stock:
        m = x["canonical_sku"]
        if m not in seen_m:
            seen_m.add(m)
            m_items = [it for it in new_sneakers_in_stock if it["canonical_sku"] == m]
            summary_models.append({
                "sku": m,
                "total_stock": sum(it["art_qty"] for it in m_items),
                "sizes": sorted(list(set(it["size"] for it in m_items))),
                "price": m_items[0]["price"],
                "web_status": m_items[0]["web_status"],
                "wc_name": m_items[0]["wc_name"],
                "wc_image": m_items[0]["wc_image"]
            })

    return {
        "success": True,
        "elapsed_seconds": elapsed,
        "timestamp": timestamp_str,
        "date_display": date_display,
        "total_active_articles": len(all_active_articles),
        "new_articles_in_stock_count": len(new_sneakers_in_stock),
        "new_models_count": len(new_sneakers_models_set),
        "new_sneakers_articles_count": total_sneakers_in_stock,
        "new_non_pub_count": len(new_sneakers_non_pub_models),
        "excel_path": excel_path,
        "excel_filename": os.path.basename(excel_path) if excel_path else None,
        "latest_excel_path": latest_excel_path,
        "new_models": summary_models
    }

if __name__ == "__main__":
    res = run_smartbase_sync()
    print("\n" + "="*50)
    print("RÉSULTAT DU SYNC:")
    print(f"  - Nouveaux articles (Stock >= 1): {res['new_articles_in_stock_count']}")
    print(f"  - Nouveaux modèles: {res['new_models_count']}")
    print(f"  - Fichier Excel: {res['excel_filename']}")
    print("="*50)
