import sys, os, requests, re, json
sys.path.append(os.path.abspath('.'))
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

def is_valid_store_url(url: str) -> bool:
    if not url: return False
    u = url.lower()
    bad = ['amazon.', 'ebay.', 'walmart.', 'aliexpress.', 'temu.', 'shein.', 'instagram.', 'facebook.', 'pinterest.', 'tiktok.', 'twitter.', 'x.com', 'youtube.', 'reddit.', 'linkedin.']
    return not any(b in u for b in bad)

def detect_angle_label(text: str, index: int = 0) -> str:
    t = text.lower()
    if any(w in t for w in ['back', 'rear', 'dos', 'arriere', 'arrière']):
        return 'Vue Dos'
    elif any(w in t for w in ['model', 'porte', 'portee', 'portée', 'onfeet', 'mannequin', 'look']):
        return 'Vue Portée'
    elif any(w in t for w in ['sole', 'outsole', 'bottom', 'semelle']):
        return 'Semelle (Sole)'
    elif any(w in t for w in ['heel', 'talon']):
        return 'Talon (Heel)'
    elif any(w in t for w in ['top', 'overhead', 'laces', 'tongue', 'dessus', 'hood', 'capuche']):
        return 'Vue Dessus'
    elif any(w in t for w in ['medial', 'inside', 'inner', 'interieur', 'intérieur']):
        return 'Profil Intérieur'
    elif any(w in t for w in ['lateral', 'profile', 'side', 'profil', 'exterieur', 'extérieur']):
        return 'Profil Extérieur'
    elif any(w in t for w in ['3/4', '34', 'quarter', 'pair']):
        return 'Vue 3/4 Face'
    elif any(w in t for w in ['detail', 'zoom', 'close', 'logo', 'zipper', 'texture', 'pocket']):
        return 'Vue Détail'
    elif any(w in t for w in ['front', 'face', 'flat']):
        return 'Vue Face'
    
    cycle = ['Vue Face', 'Vue Dos', 'Vue 3/4 Face', 'Vue Portée', 'Vue Détail', 'Profil Extérieur', 'Vue Zoom', 'Vue Dessus']
    return cycle[index % len(cycle)]

from tools.test_parallel_scrape import scrape_store_page_images

api_key = 'c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9'

def run_lens_pipeline(image_url: str):
    r = requests.get('https://serpapi.com/search.json', params={
        'engine': 'google_lens',
        'url': image_url,
        'api_key': api_key
    }, timeout=25)
    d = r.json()
    matches = d.get('visual_matches', [])
    print(f"Visual matches: {len(matches)}")
    
    detected_sku = ""
    detected_title = ""
    for m in matches[:15]:
        title = m.get('title', '').strip()
        m_nike = re.search(r'\b([A-Z0-9]{2}\d{4}[-\s]\d{3})\b', title, re.I)
        m_ua = re.search(r'\b(600\d{4}[-\s]\d{3}|13\d{5}[-\s]\d{3})\b', title, re.I)
        m_generic = re.search(r'\b([A-Z]{1,3}\d{4,6}[-\s]\d{2,4})\b', title, re.I)
        found_sku = None
        if m_nike: found_sku = m_nike.group(1).replace(' ', '-')
        elif m_ua: found_sku = m_ua.group(1).replace('-', ' ')
        elif m_generic: found_sku = m_generic.group(1)
        if found_sku and not detected_sku:
            detected_sku = found_sku
            detected_title = title
            break
        elif not detected_title and title:
            detected_title = title

    clean_title = re.sub(r'\s*\|\s*.*$', '', detected_title)
    clean_title = re.sub(r'\s*-\s*(StockX|GOAT|Nike|Foot Locker|JD Sports).*$', '', clean_title, flags=re.I).strip()
    brand = 'Nike' if 'nike' in clean_title.lower() or (detected_sku and re.match(r'^[A-Z0-9]{2}\d{4}', detected_sku)) else 'Under Armour'
    print(f"Detected SKU: {detected_sku} | Brand: {brand} | Title: {clean_title}")

    candidates = []

    # Strategy 1: Exact style code query (Produces 50-100 official images of exact colorway!)
    if detected_sku:
        q = f"{brand} {detected_sku}".strip()
        r_img = requests.get('https://serpapi.com/search.json', params={'engine': 'google_images', 'q': q, 'api_key': api_key}, timeout=20)
        for it in r_img.json().get('images_results', []):
            u = it.get('original')
            if not u or not u.startswith('http'): continue
            u_l = u.lower()
            if any(b in u_l for b in ['amazon.', 'ebay.', 'walmart.', 'aliexpress.', 'facebook.', 'instagram.', '.gif', '.svg', 'logo', 'icon', 'banner', 'pixel']):
                continue
            candidates.append({
                'url': u,
                'title': it.get('title', '') or clean_title,
                'source': it.get('source', '') or 'Official Studio'
            })

    # Strategy 2: Deep scrape clean e-commerce stores from Google Lens
    store_targets = []
    seen_domains = set()
    for m in matches:
        link = m.get('link', '')
        if not is_valid_store_url(link): continue
        try:
            domain = re.sub(r'^www\.', '', urlparse(link).netloc.lower())
            if domain not in seen_domains:
                seen_domains.add(domain)
                store_targets.append({'source': m.get('source') or domain.split('.')[0].capitalize(), 'url': link})
                if len(store_targets) >= 4: break
        except Exception: pass

    if store_targets:
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = {ex.submit(scrape_store_page_images, st['url'], st['source']): st for st in store_targets}
            for f in as_completed(futs):
                st = futs[f]
                try:
                    for im_u, src in f.result():
                        candidates.append({'url': im_u, 'title': clean_title, 'source': src})
                except Exception: pass

    # Strategy 3: Visual match images
    for m in matches[:15]:
        u = m.get('original') or m.get('thumbnail')
        if u and u.startswith('http'):
            u_l = u.lower()
            if not any(b in u_l for b in ['.gif', '.svg', 'banner', 'pixel', 'logo']):
                candidates.append({'url': u, 'title': m.get('title', '') or clean_title, 'source': m.get('source', '') or 'Google Lens'})

    distinct = []
    seen_urls = set()
    seen_slugs = set()
    for c in candidates:
        u = c['url']
        if u in seen_urls: continue
        base = u.split('?')[0].split('/')[-1].split('.')[0].lower()
        slug = re.sub(r'[^a-z0-9]', '', base)
        if len(slug) >= 6 and slug in seen_slugs: continue
        seen_urls.add(u)
        if len(slug) >= 6: seen_slugs.add(slug)
        angle = detect_angle_label(c['title'] + ' ' + u, len(distinct))
        distinct.append({'id': len(distinct) + 1, 'url': u, 'source': c['source'], 'angle': angle})
        if len(distinct) >= 10: break

    return distinct

# Test on the exact shoe image scanned by the user
test_shoe = 'https://ghostwhite-chamois-737385.hostingersite.com/wp-content/uploads/2026/11/bb_custom_fb2207_403_1794603308.jpg'
res = run_lens_pipeline(test_shoe)
print(f"\nFinal 10 slots for Nike Revolution 7:")
for d in res:
    print(f"  Slot {d['id']}: [{d['source']}] ({d['angle']}) -> {d['url'][:80]}...")
