import sys, os, requests, re, json
sys.path.append(os.path.abspath('.'))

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

api_key = 'c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9'
sku = 'FB2207-403'
brand = 'Nike'

# 1. Fetch exact style code images (Nike FB2207-403)
r = requests.get('https://serpapi.com/search.json', params={
    'engine': 'google_images',
    'q': f'{brand} {sku}',
    'api_key': api_key
}, timeout=25)

items = r.json().get('images_results', [])
print(f"Total images found: {len(items)}")

bad_domains = ['amazon.', 'ebay.', 'walmart.', 'aliexpress.', 'facebook.', 'instagram.']
bad_exts = ['.gif', '.svg', '.ico']

clean_candidates = []
seen = set()

for it in items:
    url = it.get('original')
    if not url or not url.startswith('http'):
        continue
    url_l = url.lower()
    if any(b in url_l for b in bad_domains) or any(url_l.endswith(e) or e in url_l for e in bad_exts):
        continue
    if any(b in url_l for b in ['banner', 'logo', 'icon', 'badge', 'loader', 'pixel']):
        continue
    
    base = url.split('?')[0].split('/')[-1].split('.')[0].lower()
    slug = re.sub(r'[^a-z0-9]', '', base)
    if len(slug) >= 6 and slug not in seen:
        seen.add(slug)
        clean_candidates.append({
            'url': url,
            'title': it.get('title', ''),
            'source': it.get('source', '')
        })

print(f"Clean candidates after filtering: {len(clean_candidates)}")

distinct_images = []
for idx, c in enumerate(clean_candidates[:10]):
    angle = detect_angle_label(c['title'] + ' ' + c['url'], idx)
    distinct_images.append({
        'slot': idx + 1,
        'source': c['source'],
        'angle': angle,
        'url': c['url']
    })

for d in distinct_images:
    print(f"Slot {d['slot']}: [{d['source']}] ({d['angle']}) -> {d['url']}")
