import re, sys, os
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

from tools.test_parallel_scrape import candidates

distinct_images = []
seen_urls = set()
seen_slugs = set()

for c in candidates:
    url = c['url']
    if url in seen_urls:
        continue
    base = url.split('?')[0].split('/')[-1].lower()
    slug = re.sub(r'[^a-z0-9]', '', base)
    if len(slug) > 8 and slug in seen_slugs:
        continue

    seen_urls.add(url)
    if len(slug) > 8:
        seen_slugs.add(slug)

    angle = detect_angle_label(c['url'], len(distinct_images))
    distinct_images.append({
        'id': len(distinct_images) + 1,
        'url': url,
        'source': c['source'],
        'angle': angle
    })
    if len(distinct_images) >= 10:
        break

print(f'Selected {len(distinct_images)} distinct images for 10 slots:')
for img in distinct_images:
    print(f"  Slot {img['id']}: [{img['source']}] ({img['angle']}) -> {img['url']}")
