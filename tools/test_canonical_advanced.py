import re

def canonical_sku_advanced(raw):
    if not raw:
        return ""
    s = str(raw).strip().upper()
    s = re.sub(r'^ART[\s\-_]*', '', s)
    s = re.sub(r'[\-_]+', ' ', s)
    s = re.sub(r'\b(AVY|NXG|COMPLE|CAPOTCHA)\b', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    
    # Glued like 6003001001LG -> 6003001 001
    m_glued_size = re.match(r'^(600\d{4}|13\d{5})0*(\d{3})\s*(?:SM|MD|LG|XL|XXL|XS|S|M|L)$', s)
    if m_glued_size:
        return f"{m_glued_size.group(1)} {m_glued_size.group(2)}"
        
    # Trailing size suffix: 6003001 289 SM -> 6003001 289
    m_trail = re.match(r'^(600\d{4}|13\d{5})0*\s+(\d{3})\s+(?:SM|MD|LG|XL|XXL|XS|S|M|L)$', s)
    if m_trail:
        return f"{m_trail.group(1)} {m_trail.group(2)}"

    # Typo extra 0: 60030010 348 -> 6003001 348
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

test_cases = [
    '6003001 348', '6003001-348', '6003001_348', '6003001  348', '60030010 348',
    '6003001-289-SM', '6003001 AVY 289', '6003001001LG', '6003001001MD', '6003001 AVY 001', '6003001 001'
]
for t in test_cases:
    print(f"'{t}' => '{canonical_sku_advanced(t)}'")

