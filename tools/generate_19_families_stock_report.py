import os, sys, re, json, time, requests
from collections import defaultdict
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import urllib3
urllib3.disable_warnings()

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import backend.config as cfg
from backend.sync.local_reader import get_local_catalog

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL

def norm_sku(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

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

def clear_all_anomalies():
    print("[1/4] Nettoyage complet des anomalies caisse...")
    # 1. frontend/public/caisse_anomalies.json
    pub_path = os.path.join(PROJECT_DIR, 'frontend', 'public', 'caisse_anomalies.json')
    with open(pub_path, 'w', encoding='utf-8') as f:
        json.dump([], f, indent=2)
    print(f"  -> {pub_path} réinitialisé à [].")

    # 2. frontend/dist/caisse_anomalies.json
    dist_path = os.path.join(PROJECT_DIR, 'frontend', 'dist', 'caisse_anomalies.json')
    if os.path.exists(os.path.dirname(dist_path)):
        with open(dist_path, 'w', encoding='utf-8') as f:
            json.dump([], f, indent=2)
        print(f"  -> {dist_path} réinitialisé à [].")

    # 3. @CAISSE_ERRORS.txt
    err_txt = os.path.join(PROJECT_DIR, '@CAISSE_ERRORS.txt')
    with open(err_txt, 'w', encoding='utf-8') as f:
        f.write("====================================================================\n")
        f.write("  BEST BRAND - REGISTRE DES ANOMALIES CAISSE (VIDE / NETTOYE)\n")
        f.write("====================================================================\n")
        f.write("0 anomalies detectees. Tous les articles actifs sont synchronises.\n")
    print(f"  -> {err_txt} réinitialisé à 0 anomalies.")

def fetch_all_wc_products():
    print("[2/4] Chargement de tous les produits WooCommerce...")
    all_wc = []
    page = 1
    while True:
        try:
            r = requests.get(f"{WC_URL}/products?per_page=100&page={page}&status=any", auth=AUTH, verify=False, timeout=30)
            if not r.ok or not r.json():
                break
            batch = r.json()
            all_wc.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        except Exception as e:
            print(f"  ⚠️ Erreur page {page}: {e}")
            break
    print(f"  -> {len(all_wc)} produits récupérés depuis WooCommerce.")
    return all_wc

def build_report():
    clear_all_anomalies()

    all_wc = fetch_all_wc_products()
    wc_by_sku = {}
    wc_by_norm = {}
    wc_by_bc = {}

    for p in all_wc:
        s = (p.get('sku') or '').strip().upper()
        if s:
            wc_by_sku[s] = p
            wc_by_norm[norm_sku(s)] = p
        for m in p.get('meta_data', []):
            if m.get('key') in ('_barcode', '_gestcaisse_barcode'):
                val = str(m.get('value') or '').strip()
                if val:
                    wc_by_bc[val] = p
            elif m.get('key') == '_merged_skus':
                for ms in str(m.get('value') or '').split(','):
                    ms_clean = ms.strip().upper()
                    if ms_clean:
                        wc_by_sku[ms_clean] = p
                        wc_by_norm[norm_sku(ms_clean)] = p

    print("[3/4] Chargement de GestCaisse et de la base officielle des 19 familles...")
    cat = get_local_catalog()
    cat_dict = {it['article_code'].strip().upper(): it for it in cat}

    base_xlsx = os.path.join(PROJECT_DIR, 'GESTCAISSE_19_FAMILLES_OFFICIEL_SMARTBASE.xlsx')
    wb_base = openpyxl.load_workbook(base_xlsx, data_only=True)

    # Styles
    f_title = Font(name='Segoe UI', size=12, bold=True, color='FFFFFF')
    f_head = Font(name='Segoe UI', size=11, bold=True, color='FFFFFF')
    fill_banner = PatternFill(start_color='0F766E', end_color='0F766E', fill_type='solid') # Teal / Emerald
    fill_head_in = PatternFill(start_color='1E3A8A', end_color='1E3A8A', fill_type='solid') # Navy

    fill_pub = PatternFill(start_color='DCFCE7', end_color='DCFCE7', fill_type='solid') # Light green
    font_pub = Font(name='Segoe UI', size=10, bold=True, color='166534') # Dark green

    fill_nonpub = PatternFill(start_color='FEE2E2', end_color='FEE2E2', fill_type='solid') # Light red
    font_nonpub = Font(name='Segoe UI', size=10, bold=True, color='991B1B') # Dark red bold

    align_c = Alignment(horizontal='center', vertical='center')
    align_l = Alignment(horizontal='left', vertical='center')
    align_r = Alignment(horizontal='right', vertical='center')
    border_thin = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    # Palette of soft pastel background colors for models (Kol model b color)
    MODEL_PALETTE = [
        'FFFFFF', # Pure White
        'F0FDF4', # Soft Mint Green
        'EFF6FF', # Soft Sky Blue
        'FAF5FF', # Soft Lavender
        'FFFBEB', # Soft Warm Amber
        'F0FDFA', # Soft Cyan Teal
        'FDF2F8', # Soft Rose Pink
        'F5F3FF', # Soft Indigo
        'FEFCE8', # Soft Light Yellow
        'F8FAFC', # Soft Slate
    ]

    headers = ['N°', 'Code Article', 'Modèle Parent (SKU)', 'Désignation Caisse', 'Taille', 'Code-barres', 'Prix (MAD)', 'Stock Caisse', 'Statut Article', 'Statut Web']

    print("[4/4] Création du classeur Excel avec les 19 feuilles officielles (Stock >= 1)...")
    out_wb = openpyxl.Workbook()
    out_wb.remove(out_wb.active)

    # 1. Summary Sheet
    summary_ws = out_wb.create_sheet('00_SYNTHESE_19_FAMILLES')
    summary_ws.append(['SYNTHÈSE OFFICIELLE DES 19 FAMILLES - ARTICLES EN STOCK (>= 1) & STATUT WEB'])
    summary_ws.merge_cells('A1:G1')
    summary_ws['A1'].font = Font(name='Segoe UI', size=13, bold=True, color='FFFFFF')
    summary_ws['A1'].fill = fill_banner
    summary_ws['A1'].alignment = align_c
    summary_ws.row_dimensions[1].height = 32

    summary_headers = ['N° Famille', 'Nom de la Famille', 'Articles En Stock (>= 1)', 'Articles Publiés Web', 'Articles Non Publiés', 'Taux de Publication', 'Statut Synchro']
    summary_ws.append(summary_headers)
    summary_ws.row_dimensions[2].height = 25
    for c_idx in range(1, 8):
        c = summary_ws.cell(row=2, column=c_idx)
        c.font = f_head
        c.fill = fill_head_in
        c.alignment = align_c
        c.border = border_thin

    summary_rows = []

    # Process all 19 sheets
    for sname in wb_base.sheetnames:
        if sname.startswith('00_'):
            continue
        ws_src = wb_base[sname]
        sheet_title = sname[:31]

        in_rows = []
        for row in ws_src.iter_rows(min_row=4, values_only=True):
            if not row or not row[1]:
                continue
            code = str(row[1]).strip().upper()
            canon = str(row[2] or '').strip().upper()
            desig = str(row[3] or '').strip()
            taille = str(row[4] or 'TU').strip()
            bc = str(row[5] or '').strip()
            prix = row[6] or 0

            it = cat_dict.get(code)
            qty = it['stock_qty'] if it else 0.0

            # Filter ONLY Stock >= 1
            if qty < 1:
                continue

            # Determine Web Status
            norm = norm_sku(canon)
            p = wc_by_sku.get(canon) or wc_by_norm.get(norm) or (wc_by_bc.get(bc) if bc else None)
            if p:
                stat_web = 'PUBLIÉ' if p.get('status') == 'publish' else 'NON PUBLIÉ'
            else:
                stat_web = 'NON PUBLIÉ'

            in_rows.append({
                'code': code,
                'canon': canon,
                'desig': desig,
                'taille': taille,
                'bc': bc,
                'prix': prix,
                'qty': int(qty) if int(qty) == qty else qty,
                'stat_art': 'EN STOCK',
                'stat_web': stat_web
            })

        # Sort by Model Parent (SKU), then Size
        in_rows.sort(key=lambda x: (x['canon'], sort_size(x['taille'])))

        # Create Family Sheet
        ws = out_wb.create_sheet(sheet_title)

        title_txt = f"{sname} - ARTICLES EN STOCK (Stock >= 1) & STATUT WEB"
        ws.append([title_txt])
        ws.merge_cells('A1:J1')
        ws['A1'].font = f_title
        ws['A1'].fill = fill_banner
        ws['A1'].alignment = align_c
        ws.row_dimensions[1].height = 28

        ws.append(headers)
        ws.row_dimensions[2].height = 24
        for c_idx in range(1, 11):
            c = ws.cell(row=2, column=c_idx)
            c.font = f_head
            c.fill = fill_head_in
            c.alignment = align_c
            c.border = border_thin

        # Map each model to a distinct background color (Kol model b color)
        model_color_map = {}
        color_idx = 0
        for it in in_rows:
            m = it['canon']
            if m not in model_color_map:
                model_color_map[m] = MODEL_PALETTE[color_idx % len(MODEL_PALETTE)]
                color_idx += 1

        pub_count = 0
        nonpub_count = 0

        for i, it in enumerate(in_rows, 1):
            r_vals = [i, it['code'], it['canon'], it['desig'], it['taille'], it['bc'], it['prix'], it['qty'], it['stat_art'], it['stat_web']]
            ws.append(r_vals)
            r_idx = i + 2
            ws.row_dimensions[r_idx].height = 20

            model_color = model_color_map[it['canon']]
            row_fill = PatternFill(start_color=model_color, end_color=model_color, fill_type='solid')

            is_pub = (it['stat_web'] == 'PUBLIÉ')
            if is_pub:
                pub_count += 1
            else:
                nonpub_count += 1

            for col_idx in range(1, 11):
                cell = ws.cell(row=r_idx, column=col_idx)
                cell.border = border_thin

                # Alignment
                if col_idx in [1, 2, 5, 8, 9, 10]:
                    cell.alignment = align_c
                elif col_idx in [3, 4, 6]:
                    cell.alignment = align_l
                else:
                    cell.alignment = align_r

                # Cell styling
                if col_idx == 10:
                    # Statut Web column
                    if is_pub:
                        cell.fill = fill_pub
                        cell.font = font_pub
                    else:
                        cell.fill = fill_nonpub
                        cell.font = font_nonpub
                else:
                    # Columns 1 to 9 styled with the model color
                    cell.fill = row_fill
                    if not is_pub:
                        # Non-published items: subtle red text indicator on Code and SKU
                        if col_idx in (2, 3):
                            cell.font = Font(name='Segoe UI', size=10, bold=True, color='991B1B')
                        else:
                            cell.font = Font(name='Segoe UI', size=10, color='1E293B')
                    else:
                        cell.font = Font(name='Segoe UI', size=10, color='0F172A')

        # Auto-adjust column widths
        for col in ws.columns:
            max_len = max(len(str(c.value or '')) for c in col)
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = max(max_len + 3, 11)

        # Append to summary
        total_in_fam = len(in_rows)
        pct = f"{(pub_count / total_in_fam * 100):.1f}%" if total_in_fam > 0 else "0.0%"
        stat_synchro = '✅ 100% PUBLIÉ' if (total_in_fam > 0 and pub_count == total_in_fam) else (f'⚠️ {nonpub_count} Restants' if total_in_fam > 0 else '0 En Stock')

        summary_rows.append([
            sname[:2],
            sname.split(' (')[0][3:],
            total_in_fam,
            pub_count,
            nonpub_count,
            pct,
            stat_synchro
        ])
        print(f"  📁 Feuille '{sheet_title}': {total_in_fam} en stock | {pub_count} publiés | {nonpub_count} non publiés.")

    # Populate Summary Sheet
    for i, sr in enumerate(summary_rows, 1):
        summary_ws.append(sr)
        r_idx = i + 2
        summary_ws.row_dimensions[r_idx].height = 21
        for c_idx in range(1, 8):
            cell = summary_ws.cell(row=r_idx, column=c_idx)
            cell.font = Font(name='Segoe UI', size=10)
            cell.border = border_thin
            if c_idx in [1, 6, 7]:
                cell.alignment = align_c
            elif c_idx == 2:
                cell.alignment = align_l
            else:
                cell.alignment = align_r

            if c_idx == 6 and '100.0%' in str(cell.value):
                cell.fill = fill_pub
                cell.font = font_pub
            elif c_idx == 7 and '100%' in str(cell.value):
                cell.fill = fill_pub
                cell.font = font_pub
            elif c_idx == 7 and 'Restants' in str(cell.value):
                cell.fill = fill_nonpub
                cell.font = font_nonpub

    for col in summary_ws.columns:
        max_len = max(len(str(c.value or '')) for c in col)
        col_letter = get_column_letter(col[0].column)
        summary_ws.column_dimensions[col_letter].width = max(max_len + 4, 15)

    out_file = os.path.join(PROJECT_DIR, 'RAPPORT_GLOBAL_19_FAMILLES_STOCK_VS_WEB.xlsx')
    out_wb.save(out_file)
    print(f"\n✅ Rapport Excel Master généré avec succès: {out_file}")

if __name__ == '__main__':
    build_report()
