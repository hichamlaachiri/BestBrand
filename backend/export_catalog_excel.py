import os
import re
import struct
from pathlib import Path
from collections import defaultdict
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from backend.config import DATA_DIR, IMAGES_DIR
from backend.scraper import parse_sku_and_size
from backend.sync.local_reader import parse_prices_from_db

OUTPUT_FILE = Path(__file__).resolve().parent.parent / "Inventaire_GestCaisse_BestBrand.xlsx"

def generate_excel_report():
    print("⏳ Reading GestCaisse database...")
    
    # 1. Famille.FIC
    fam_path = DATA_DIR / 'Famille.FIC'
    fam_data = fam_path.read_bytes()
    fam_names = {}
    for m in re.finditer(b'\xff([\x00-\x40])\x00\x00\x00\x00\x00\x00\x00([A-Za-z0-9\\s/]{3,30})\x00', fam_data):
        fam_names[m.group(1)[0]] = m.group(2).decode('latin1', 'ignore').strip()

    # Friendly descriptions
    fam_desc = {
        'SPERDINA': 'Baskets & Sneakers',
        'CHANDAL COMPLI': 'Survêtements Complets (Tech Fleece, etc.)',
        'TSHRT': 'T-Shirts & Polos',
        'PANTALON': 'Pantalons & Bas de Survêtement',
        'CAPOTCHA': 'Sweats à Capuche (Hoodies)',
        'ONSMBL SAYFI': "Ensembles d'Été (Short + T-Shirt)",
        'CHANCLAS': 'Claquettes & Slides',
        'SACK': 'Sacoches, Sacs à dos & Crossbody',
        'PARFUM': 'Parfums & Fragrances',
        'CHORT': 'Shorts Sportswear',
        'KASSADORA': "Vestes d'Hiver & Blousons",
        'ONOS': 'Sous-vêtements & Boxers',
        'TARBOCH': 'Casquettes & Bonnets',
        'JELY': 'Gilets sans manches (Bodywarmers)',
        'SP KIDS': 'Chaussures Enfants',
        'MALETA': 'Valises & Bagages',
        'T9ACHAR': 'Chaussettes',
        'MAGANAT': 'Montres',
        'SEMTA': 'Ceintures'
    }

    # 2. Prices
    prices = parse_prices_from_db()

    # 3. Article.FIC
    art_path = DATA_DIR / 'Article.FIC'
    art_data = art_path.read_bytes()
    art_matches = list(re.finditer(b'AR[0-9]{7}', art_data))

    articles_list = []
    models_dict = defaultdict(lambda: {
        'parent_sku': '',
        'famille': '',
        'designation': '',
        'sizes': set(),
        'barcodes': set(),
        'article_codes': [],
        'price': 0.0,
        'has_images': False,
        'image_count': 0
    })

    fam_stats = defaultdict(lambda: {
        'models': set(),
        'articles': 0,
        'prices': []
    })

    for m in art_matches:
        idx = m.start()
        code_art = art_data[idx:idx+9].decode('latin1', 'ignore').strip()
        raw_desig = art_data[idx-85:idx-10].decode('latin1', 'ignore').split('\x00')[0].strip()
        raw_barcode = art_data[idx+51:idx+75].decode('latin1', 'ignore').split('\x00')[0].strip()
        
        if not raw_desig:
            continue

        barcode = raw_barcode if len(raw_barcode) >= 6 else ""
        parent_sku, size = parse_sku_and_size(raw_desig)
        fam_id = struct.unpack('<I', art_data[idx-16:idx-12])[0]
        fam_name = fam_names.get(fam_id, f'Famille #{fam_id}')

        price = prices.get(raw_desig.upper(), prices.get(parent_sku.upper(), 0.0))

        # Check local images
        parent_safe = "".join(c if c.isalnum() else "_" for c in parent_sku.strip())
        raw_safe = "".join(c if c.isalnum() else "_" for c in raw_desig.strip())
        img_dir = IMAGES_DIR / parent_safe
        if not img_dir.exists():
            img_dir = IMAGES_DIR / raw_safe
        
        local_imgs = list(img_dir.glob("*.jpg")) if img_dir.exists() else []

        article_record = {
            'code_art': code_art,
            'parent_sku': parent_sku,
            'designation': raw_desig,
            'famille': fam_name,
            'size': size if size else "Unique",
            'barcode': barcode,
            'price': price,
            'image_count': len(local_imgs)
        }
        articles_list.append(article_record)

        # Model aggregation
        mod_key = parent_sku.upper()
        m_entry = models_dict[mod_key]
        m_entry['parent_sku'] = parent_sku
        m_entry['famille'] = fam_name
        if not m_entry['designation'] or len(raw_desig) > len(m_entry['designation']):
            m_entry['designation'] = raw_desig
        if size:
            m_entry['sizes'].add(size)
        if barcode:
            m_entry['barcodes'].add(barcode)
        m_entry['article_codes'].append(code_art)
        if price > 0:
            m_entry['price'] = price
        if len(local_imgs) > 0:
            m_entry['has_images'] = True
            m_entry['image_count'] = max(m_entry['image_count'], len(local_imgs))

        # Family stats
        fam_stats[fam_name]['models'].add(mod_key)
        fam_stats[fam_name]['articles'] += 1
        if price > 0:
            fam_stats[fam_name]['prices'].append(price)

    print(f"📊 Parsed {len(articles_list)} articles, {len(models_dict)} models across {len(fam_stats)} families.")

    # 4. Create Excel Workbook
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # Styles
    font_title = Font(name='Segoe UI', size=16, bold=True, color='FFFFFF')
    font_subtitle = Font(name='Segoe UI', size=10, italic=True, color='E5E7EB')
    font_header = Font(name='Segoe UI', size=11, bold=True, color='FFFFFF')
    font_data = Font(name='Segoe UI', size=10, color='111827')
    font_data_bold = Font(name='Segoe UI', size=10, bold=True, color='111827')
    font_total = Font(name='Segoe UI', size=11, bold=True, color='FFFFFF')

    fill_primary = PatternFill(start_color='111827', end_color='111827', fill_type='solid') # Deep charcoal
    fill_header = PatternFill(start_color='1F2937', end_color='1F2937', fill_type='solid')
    fill_accent = PatternFill(start_color='374151', end_color='374151', fill_type='solid')
    fill_zebra = PatternFill(start_color='F9FAFB', end_color='F9FAFB', fill_type='solid')
    fill_white = PatternFill(start_color='FFFFFF', end_color='FFFFFF', fill_type='solid')
    fill_total = PatternFill(start_color='111827', end_color='111827', fill_type='solid')

    border_thin = Side(style='thin', color='E5E7EB')
    cell_border = Border(left=border_thin, right=border_thin, top=border_thin, bottom=border_thin)
    border_double = Side(style='double', color='111827')
    total_border = Border(top=Side(style='thin', color='FFFFFF'), bottom=Side(style='double', color='FFFFFF'))

    align_center = Alignment(horizontal='center', vertical='center')
    align_left = Alignment(horizontal='left', vertical='center')
    align_right = Alignment(horizontal='right', vertical='center')

    # -------------------------------------------------------------
    # SHEET 1: SYNTHÈSE FAMILLES
    # -------------------------------------------------------------
    ws1 = wb.create_sheet(title="Synthèse Familles")
    ws1.views.sheetView[0].showGridLines = True

    # Title Banner
    ws1.merge_cells("A1:H1")
    ws1["A1"] = "BEST BRAND - INVENTAIRE GESTCAISSE PAR FAMILLE"
    ws1["A1"].font = font_title
    ws1["A1"].fill = fill_primary
    ws1["A1"].alignment = align_center
    ws1.row_dimensions[1].height = 40

    ws1.merge_cells("A2:H2")
    ws1["A2"] = "Source: SMARTBASE-2026 (Article.FIC, Famille.FIC, prix.FIC) • Synchronisation E-Commerce"
    ws1["A2"].font = font_subtitle
    ws1["A2"].fill = fill_accent
    ws1["A2"].alignment = align_center
    ws1.row_dimensions[2].height = 22

    ws1.row_dimensions[3].height = 10 # Spacer

    headers1 = [
        "Famille GestCaisse",
        "Description Catégorie",
        "Nb Modèles",
        "Nb Articles (Tailles)",
        "% Modèles",
        "% Articles",
        "Prix Min (MAD)",
        "Prix Max (MAD)"
    ]

    ws1.row_dimensions[4].height = 26
    for col_idx, h in enumerate(headers1, 1):
        cell = ws1.cell(row=4, column=col_idx, value=h)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_center if col_idx not in (1, 2) else align_left
        cell.border = cell_border

    total_models_all = len(models_dict)
    total_articles_all = len(articles_list)

    sorted_fams = sorted(fam_stats.keys(), key=lambda f: fam_stats[f]['articles'], reverse=True)
    row_idx = 5
    for f in sorted_fams:
        n_mod = len(fam_stats[f]['models'])
        n_art = fam_stats[f]['articles']
        pct_mod = (n_mod / total_models_all)
        pct_art = (n_art / total_articles_all)
        pr_list = fam_stats[f]['prices']
        p_min = min(pr_list) if pr_list else 0.0
        p_max = max(pr_list) if pr_list else 0.0

        current_fill = fill_zebra if row_idx % 2 == 0 else fill_white

        ws1.row_dimensions[row_idx].height = 20
        c1 = ws1.cell(row=row_idx, column=1, value=f)
        c2 = ws1.cell(row=row_idx, column=2, value=fam_desc.get(f, 'Articles Divers'))
        c3 = ws1.cell(row=row_idx, column=3, value=n_mod)
        c4 = ws1.cell(row=row_idx, column=4, value=n_art)
        c5 = ws1.cell(row=row_idx, column=5, value=pct_mod)
        c6 = ws1.cell(row=row_idx, column=6, value=pct_art)
        c7 = ws1.cell(row=row_idx, column=7, value=p_min if p_min > 0 else "-")
        c8 = ws1.cell(row=row_idx, column=8, value=p_max if p_max > 0 else "-")

        c1.alignment = align_left; c1.font = font_data_bold
        c2.alignment = align_left; c2.font = font_data
        c3.alignment = align_center; c3.font = font_data_bold
        c4.alignment = align_center; c4.font = font_data_bold
        c5.alignment = align_center; c5.font = font_data; c5.number_format = '0.0%'
        c6.alignment = align_center; c6.font = font_data; c6.number_format = '0.0%'
        c7.alignment = align_right; c7.font = font_data
        if isinstance(c7.value, (int, float)): c7.number_format = '#,##0.00'
        c8.alignment = align_right; c8.font = font_data
        if isinstance(c8.value, (int, float)): c8.number_format = '#,##0.00'

        for c in [c1, c2, c3, c4, c5, c6, c7, c8]:
            c.fill = current_fill
            c.border = cell_border

        row_idx += 1

    # Total Row
    ws1.row_dimensions[row_idx].height = 26
    t1 = ws1.cell(row=row_idx, column=1, value="TOTAL GÉNÉRAL")
    t2 = ws1.cell(row=row_idx, column=2, value=f"{len(sorted_fams)} Familles")
    t3 = ws1.cell(row=row_idx, column=3, value=f"=SUM(C5:C{row_idx-1})")
    t4 = ws1.cell(row=row_idx, column=4, value=f"=SUM(D5:D{row_idx-1})")
    t5 = ws1.cell(row=row_idx, column=5, value="100.0%")
    t6 = ws1.cell(row=row_idx, column=6, value="100.0%")
    t7 = ws1.cell(row=row_idx, column=7, value="-")
    t8 = ws1.cell(row=row_idx, column=8, value="-")

    for t in [t1, t2, t3, t4, t5, t6, t7, t8]:
        t.font = font_total
        t.fill = fill_total
        t.border = total_border
        t.alignment = align_center
    t1.alignment = align_left
    t2.alignment = align_left

    # -------------------------------------------------------------
    # SHEET 2: DÉTAIL MODÈLES
    # -------------------------------------------------------------
    ws2 = wb.create_sheet(title="Détail Modèles")
    ws2.views.sheetView[0].showGridLines = True

    ws2.merge_cells("A1:G1")
    ws2["A1"] = "CATALOGUE DES MODÈLES (PARENT SKUs)"
    ws2["A1"].font = font_title; ws2["A1"].fill = fill_primary; ws2["A1"].alignment = align_center
    ws2.row_dimensions[1].height = 36

    headers2 = [
        "Parent SKU",
        "Famille",
        "Désignation Caisse",
        "Tailles Disponibles",
        "Nb Tailles",
        "Prix TTC (MAD)",
        "Photos Locales"
    ]
    ws2.row_dimensions[2].height = 24
    for col_idx, h in enumerate(headers2, 1):
        cell = ws2.cell(row=2, column=col_idx, value=h)
        cell.font = font_header; cell.fill = fill_header; cell.border = cell_border
        cell.alignment = align_center if col_idx in (1, 4, 5, 7) else align_left

    sorted_models = sorted(models_dict.values(), key=lambda m: (m['famille'], m['parent_sku']))
    row_idx = 3
    for m in sorted_models:
        current_fill = fill_zebra if row_idx % 2 == 0 else fill_white
        ws2.row_dimensions[row_idx].height = 19
        
        c1 = ws2.cell(row=row_idx, column=1, value=m['parent_sku'])
        c2 = ws2.cell(row=row_idx, column=2, value=m['famille'])
        c3 = ws2.cell(row=row_idx, column=3, value=m['designation'])
        c4 = ws2.cell(row=row_idx, column=4, value=", ".join(sorted(list(m['sizes']))) if m['sizes'] else "Unique")
        c5 = ws2.cell(row=row_idx, column=5, value=len(m['sizes']) if m['sizes'] else 1)
        c6 = ws2.cell(row=row_idx, column=6, value=m['price'] if m['price'] > 0 else "-")
        c7 = ws2.cell(row=row_idx, column=7, value=f"{m['image_count']} photo(s)" if m['image_count'] > 0 else "0")

        c1.alignment = align_left; c1.font = font_data_bold
        c2.alignment = align_left; c2.font = font_data
        c3.alignment = align_left; c3.font = font_data
        c4.alignment = align_center; c4.font = font_data
        c5.alignment = align_center; c5.font = font_data_bold
        c6.alignment = align_right; c6.font = font_data
        if isinstance(c6.value, (int, float)): c6.number_format = '#,##0.00'
        c7.alignment = align_center; c7.font = font_data

        for c in [c1, c2, c3, c4, c5, c6, c7]:
            c.fill = current_fill; c.border = cell_border

        row_idx += 1

    # -------------------------------------------------------------
    # SHEET 3: TOUS LES ARTICLES
    # -------------------------------------------------------------
    ws3 = wb.create_sheet(title="Articles & Tailles")
    ws3.views.sheetView[0].showGridLines = True

    ws3.merge_cells("A1:G1")
    ws3["A1"] = "TOUS LES ARTICLES ENREGISTRÉS DANS GESTCAISSE (1925 ARTICLES)"
    ws3["A1"].font = font_title; ws3["A1"].fill = fill_primary; ws3["A1"].alignment = align_center
    ws3.row_dimensions[1].height = 36

    headers3 = [
        "Code Article",
        "Parent SKU",
        "Désignation Complète",
        "Famille",
        "Taille",
        "Code-Barres",
        "Prix TTC (MAD)"
    ]
    ws3.row_dimensions[2].height = 24
    for col_idx, h in enumerate(headers3, 1):
        cell = ws3.cell(row=2, column=col_idx, value=h)
        cell.font = font_header; cell.fill = fill_header; cell.border = cell_border
        cell.alignment = align_center if col_idx in (1, 2, 5, 6) else align_left

    sorted_articles = sorted(articles_list, key=lambda a: (a['famille'], a['parent_sku'], a['size']))
    row_idx = 3
    for a in sorted_articles:
        current_fill = fill_zebra if row_idx % 2 == 0 else fill_white
        ws3.row_dimensions[row_idx].height = 18

        c1 = ws3.cell(row=row_idx, column=1, value=a['code_art'])
        c2 = ws3.cell(row=row_idx, column=2, value=a['parent_sku'])
        c3 = ws3.cell(row=row_idx, column=3, value=a['designation'])
        c4 = ws3.cell(row=row_idx, column=4, value=a['famille'])
        c5 = ws3.cell(row=row_idx, column=5, value=a['size'])
        c6 = ws3.cell(row=row_idx, column=6, value=a['barcode'] if a['barcode'] else "-")
        c7 = ws3.cell(row=row_idx, column=7, value=a['price'] if a['price'] > 0 else "-")

        c1.alignment = align_center; c1.font = font_data_bold
        c2.alignment = align_left; c2.font = font_data_bold
        c3.alignment = align_left; c3.font = font_data
        c4.alignment = align_left; c4.font = font_data
        c5.alignment = align_center; c5.font = font_data_bold
        c6.alignment = align_center; c6.font = font_data
        c7.alignment = align_right; c7.font = font_data
        if isinstance(c7.value, (int, float)): c7.number_format = '#,##0.00'

        for c in [c1, c2, c3, c4, c5, c6, c7]:
            c.fill = current_fill; c.border = cell_border

        row_idx += 1

    # Auto-adjust column widths for all sheets
    for ws in [ws1, ws2, ws3]:
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                # ignore merged title row
                if cell.row in (1, 2) and ws in (ws1, ws2, ws3):
                    continue
                val_str = str(cell.value or '')
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    # Save workbook
    wb.save(OUTPUT_FILE)
    print(f"✅ Excel report successfully generated: {OUTPUT_FILE}")
    print(f"File size: {OUTPUT_FILE.stat().st_size / 1024:.1f} KB")

if __name__ == '__main__':
    generate_excel_report()
