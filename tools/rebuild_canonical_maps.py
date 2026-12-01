import os, sys, re, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.sync.local_reader import get_local_catalog

def get_canonical_sku(raw):
    if not raw:
        return ""
    s = str(raw).strip().upper()
    # Remove prefix ART
    s = re.sub(r'^ART[\s\-_]*', '', s)
    s = re.sub(r'[\-_]+', ' ', s)
    
    # Strip known cut/fabric/type indicators
    s = re.sub(r'\b(AVY|NXG|COMPLE|CAPOTCHA)\b', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    
    # Strip trailing boys/youth size codes if they leaked into SKU
    s = re.sub(r'\s+(?:XS|S|M|L|XL|XXL)BY?$', '', s)
    s = re.sub(r'\s+Y(?:XS|S|M|L|XL)(?:\s+KIDS)?$', '', s)

    # Handle attached sizes: e.g. 6003001 289 SM or 6003001001LG
    m_glued_size = re.match(r'^(600\d{4}|13\d{5})0*(\d{3})\s*(?:SM|MD|LG|XL|XXL|XS|S|M|L)$', s)
    if m_glued_size:
        return f"{m_glued_size.group(1)} {m_glued_size.group(2)}"
        
    m_trail = re.match(r'^(600\d{4}|13\d{5})0*\s+(\d{3})\s+(?:SM|MD|LG|XL|XXL|XS|S|M|L)$', s)
    if m_trail:
        return f"{m_trail.group(1)} {m_trail.group(2)}"

    # Typo extra 0 at end of base code: 60030010 348 -> 6003001 348
    s = re.sub(r'^(600\d{4})0\s+(\d{3})$', r'\1 \2', s)
    s = re.sub(r'^(13\d{5})0\s+(\d{3})$', r'\1 \2', s)
    s = re.sub(r'^(600\d{4})0(\d{3})$', r'\1 \2', s)
    s = re.sub(r'^(13\d{5})0(\d{3})$', r'\1 \2', s)
    
    # Glued 10 digits: 6003001348 -> 6003001 348
    s = re.sub(r'^(600\d{4})(\d{3})$', r'\1 \2', s)
    s = re.sub(r'^(13\d{5})(\d{3})$', r'\1 \2', s)
    
    # Nike style: CW2288 111 -> CW2288-111
    m_nike = re.match(r'^([A-Z]{2}\d{4})[\s\-_]*(\d{3})$', s)
    if m_nike:
        s = f"{m_nike.group(1)}-{m_nike.group(2)}"
        
    return s

def norm_clean(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

def main():
    print("Rebuilding canonical maps with comprehensive typo grouping...")
    catalog = get_local_catalog()
    print(f"Loaded {len(catalog)} articles from local catalog.")

    # 1. Group articles by canonical model
    canonical_groups = {}
    for a in catalog:
        ref = (a.get('reference') or '').strip().upper()
        parent = (a.get('parent_sku') or '').strip().upper()
        
        can = get_canonical_sku(parent) or get_canonical_sku(ref) or parent or ref
        if not can:
            continue
            
        group = canonical_groups.setdefault(can, {
            'canonical_parent': can,
            'all_parent_skus': set(),
            'variants': [],
            'sizes': {},
            'all_barcodes': set(),
            'total_qty': 0.0
        })
        
        # Track raw references and parents
        if parent:
            group['all_parent_skus'].add(parent)
        if ref:
            group['all_parent_skus'].add(ref)
            
        qty = float(a.get('stock_qty', 0.0))
        taille = str(a.get('size') or '').strip()
        # Inferred size if blank but in ref
        if not taille:
            m_sz = re.search(r'\b(XS|S|M|L|XL|XXL|SM|MD|LG|TU|UNIQUE|\d{2}(?:,\d)?)\b', ref)
            if m_sz:
                t_raw = m_sz.group(1)
                taille = {'SM': 'S', 'MD': 'M', 'LG': 'L'}.get(t_raw, t_raw)
            else:
                taille = 'Unique'
                
        bc = str(a.get('barcode') or '').strip()
        price = float(a.get('price', 0.0))
        code = str(a.get('article_code') or '').strip()

        group['total_qty'] += qty
        if taille:
            prev_sz = group['sizes'].setdefault(taille, {
                'sku': parent or can,
                'ref': ref,
                'barcode': bc,
                'price': price,
                'article_code': code,
                'stock': 0.0
            })
            prev_sz['stock'] += qty
            if not prev_sz.get('barcode') and bc:
                prev_sz['barcode'] = bc
                
        if bc:
            group['all_barcodes'].add(bc)
            
        group['variants'].append(a)

    print(f"Identified {len(canonical_groups)} canonical product groups.")

    # 2. Build caisse_sku_map, caisse_stock, and caisse_barcodes
    sku_map = {}
    stock_map = {}
    barcodes_map = {}

    for can, grp in canonical_groups.items():
        # Clean data for JSON serialization
        all_skus = sorted(list(grp['all_parent_skus']))
        all_bc = sorted(list(grp['all_barcodes']))
        sizes_obj = grp['sizes']
        
        map_entry = {
            'canonical_parent': can,
            'all_parent_skus': all_skus,
            'sizes': sizes_obj,
            'all_barcodes': all_bc
        }
        
        stock_sizes = {sz: data['stock'] for sz, data in sizes_obj.items()}
        stock_entry = {
            'total_qty': grp['total_qty'],
            'sizes': stock_sizes
        }

        # Index under Canonical SKU
        sku_map[can] = map_entry
        stock_map[can] = stock_entry
        barcodes_map[can] = all_bc

        # Also generate all typo/variant alias keys for instant lookup:
        alias_keys = set()
        alias_keys.add(norm_clean(can))
        alias_keys.add(can.replace('-', ' '))
        alias_keys.add(can.replace(' ', '-'))
        alias_keys.add(can.replace(' ', '_'))
        alias_keys.add(re.sub(r'\s+', '  ', can)) # double space
        alias_keys.add(f"ART{norm_clean(can)}")

        # Under Armour extra 0 typo aliases
        # If can is '6003001 348' -> alias '60030010 348', '60030010348', '60030010-348'
        m_ua = re.match(r'^(600\d{4}|13\d{5})\s+(\d{3})$', can)
        if m_ua:
            base = m_ua.group(1)
            col = m_ua.group(2)
            alias_keys.add(f"{base}0 {col}")
            alias_keys.add(f"{base}0{col}")
            alias_keys.add(f"{base}0-{col}")
            alias_keys.add(f"{base}0_{col}")
            alias_keys.add(f"{base}  {col}")
            alias_keys.add(f"{base}-{col}")
            alias_keys.add(f"{base}_{col}")
            alias_keys.add(f"{base}{col}")
            alias_keys.add(f"{base} AVY {col}")
            alias_keys.add(f"{base} NXG {col}")

        # Index all raw variant SKUs and parent SKUs
        for v in all_skus:
            alias_keys.add(v)
            alias_keys.add(norm_clean(v))
            alias_keys.add(v.replace('-', ' '))
            alias_keys.add(v.replace(' ', '-'))
            alias_keys.add(v.replace(' ', '_'))

        for k in alias_keys:
            if k:
                sku_map[k] = map_entry
                stock_map[k] = stock_entry
                barcodes_map[k] = all_bc

    pub_dir = ROOT / 'frontend' / 'public'
    pub_dir.mkdir(parents=True, exist_ok=True)

    with open(pub_dir / 'caisse_sku_map.json', 'w', encoding='utf-8') as f:
        json.dump(sku_map, f, ensure_ascii=False, indent=2)

    with open(pub_dir / 'caisse_stock.json', 'w', encoding='utf-8') as f:
        json.dump(stock_map, f, ensure_ascii=False)

    with open(pub_dir / 'caisse_barcodes.json', 'w', encoding='utf-8') as f:
        json.dump(barcodes_map, f, ensure_ascii=False)

    print(f"Successfully updated caisse_sku_map.json ({len(sku_map)} keys)")
    print(f"Successfully updated caisse_stock.json ({len(stock_map)} keys)")
    print(f"Successfully updated caisse_barcodes.json ({len(barcodes_map)} keys)")

    # Verify our specific target: 6003001 348 and its typos!
    typos_to_check = ['6003001 348', '6003001-348', '6003001_348', '6003001  348', '60030010 348', '60030010348', '6003001348']
    print("\nVerification for user target (6003001 348):")
    for t in typos_to_check:
        m = sku_map.get(t)
        st = stock_map.get(t)
        can_p = m.get('canonical_parent') if m else 'NOT FOUND'
        qty = st.get('total_qty') if st else 0
        print(f"  Key '{t}': Canonical -> '{can_p}', Total Stock -> {qty}")

if __name__ == '__main__':
    main()

