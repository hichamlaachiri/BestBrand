import sys, re
sys.path.insert(0, '.')
from backend.sync.local_reader import get_local_catalog

def canonical_sku(raw):
    if not raw:
        return ""
    s = str(raw).strip().upper()
    s = re.sub(r'^ART[\s\-_]*', '', s)
    s = re.sub(r'[\-_]+', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    
    # Under armour 600XXXX and 13XXXXX codes
    # with extra 0: '60030010 348' -> '6003001 348'
    s = re.sub(r'^(600\d{4})0\s+(\d{3})$', r'\1 \2', s)
    s = re.sub(r'^(13\d{5})0\s+(\d{3})$', r'\1 \2', s)
    s = re.sub(r'^(600\d{4})0(\d{3})$', r'\1 \2', s)
    s = re.sub(r'^(13\d{5})0(\d{3})$', r'\1 \2', s)
    # Glued 10 digits: 6003001348 -> 6003001 348
    s = re.sub(r'^(600\d{4})(\d{3})$', r'\1 \2', s)
    s = re.sub(r'^(13\d{5})(\d{3})$', r'\1 \2', s)
    
    # Nike
    m_nike = re.match(r'^([A-Z]{2}\d{4})[\s\-_]*(\d{3})$', s)
    if m_nike:
        s = f"{m_nike.group(1)}-{m_nike.group(2)}"
    return s

cat = get_local_catalog()
print(f"Total articles in local catalog: {len(cat)}")
test_samples = ['6003001 348', '6003001-348', '6003001_348', '6003001  348', '60030010 348', '60030010348', '6003001348', 'ART6003001-348']
for smp in test_samples:
    print(f"{smp} => {canonical_sku(smp)}")

# Check in catalog for groupings
groups = {}
for a in cat:
    ref = a.get('reference', '')
    parent = a.get('parent_sku', '')
    can = canonical_sku(parent) or canonical_sku(ref)
    if '6003001' in can or '6003001' in ref or '6003001' in parent:
        groups.setdefault(can, []).append((a.get('article_code'), ref, a.get('size'), a.get('stock_qty')))

print("\nGrouped results for 6003001:")
for k, v in groups.items():
    print(f"Model: {k} (total variants: {len(v)}, total stock: {sum(x[3] for x in v)})")
    for item in v:
        print(f"   {item[0]} | ref: {item[1]} | size: {item[2]} | stock: {item[3]}")

