import requests
import json
import re

SERPAPI_KEYS = [
    '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685',
    '0fa657dff217b51f798ed3faaa7b6c0bc8d95fd899b2a302e240a02d41f8d258'
]

def query_serpapi(params):
    for k in SERPAPI_KEYS:
        params['api_key'] = k
        try:
            r = requests.get('https://serpapi.com/search', params=params, timeout=20)
            if r.status_code == 200:
                return r.json()
            elif r.status_code == 429:
                continue
        except Exception:
            continue
    return None

# Test with a sample sneaker image URL
sample_img = 'https://ghostwhite-chamois-737385.hostingersite.com/wp-content/uploads/2026/10/880843-006.jpg'
print("Querying Google Lens for sample image...")
lens_data = query_serpapi({'engine': 'google_lens', 'url': sample_img})
if not lens_data:
    print("Lens query failed.")
    exit(1)

matches = lens_data.get('visual_matches', [])
print(f"Visual matches found: {len(matches)}")

top_titles = []
for m in matches[:5]:
    print(f"  - Title: {m.get('title')} | Source: {m.get('source')} | Link: {m.get('link')}")
    if m.get('title'):
        top_titles.append(m.get('title'))

primary_title = top_titles[0] if top_titles else "Sneakers"
print(f"\nPrimary identified product: '{primary_title}'")

# Query Google Images for full angle coverage of the identified product
print("\nQuerying Google Images for angles...")
img_data = query_serpapi({'engine': 'google_images', 'q': primary_title, 'ijn': '0'})
images_res = img_data.get('images_results', []) if img_data else []
print(f"Google Images returned: {len(images_res)} results")

# Deduplicate and extract 10 distinct angle photos
distinct_angles = []
seen_urls = set()
seen_bases = set()

def get_angle_label(text):
    t = text.lower()
    if any(w in t for w in ['sole', 'outsole', 'bottom']):
        return 'Semelle (Sole)'
    elif any(w in t for w in ['heel', 'back', 'rear']):
        return 'Talon (Heel)'
    elif any(w in t for w in ['top', 'overhead', 'laces', 'tongue']):
        return 'Dessus (Top)'
    elif any(w in t for w in ['medial', 'inside', 'inner']):
        return 'Profil Intérieur'
    elif any(w in t for w in ['lateral', 'profile', 'side']):
        return 'Profil Extérieur'
    elif any(w in t for w in ['3/4', 'quarter', 'front', 'pair']):
        return 'Vue 3/4 Face'
    return 'Vue Détail'

# Combine candidates from visual matches and google images
candidates = []
for m in matches:
    img_url = m.get('original') or m.get('thumbnail')
    if img_url:
        candidates.append({
            'url': img_url,
            'title': m.get('title', ''),
            'source': m.get('source', '')
        })

for item in images_res:
    orig = item.get('original')
    if orig and orig.startswith('http'):
        candidates.append({
            'url': orig,
            'title': item.get('title', ''),
            'source': item.get('source', '')
        })

for c in candidates:
    url = c['url']
    if url in seen_urls:
        continue
    # Extract base filename for deduplication
    base = url.split('?')[0].split('/')[-1].lower()
    if len(base) > 5 and base in seen_bases:
        continue
    
    seen_urls.add(url)
    if len(base) > 5:
        seen_bases.add(base)

    label = get_angle_label(c['title'] + ' ' + url)
    distinct_angles.append({
        'url': url,
        'title': c['title'],
        'source': c['source'],
        'angle': label
    })
    if len(distinct_angles) >= 10:
        break

print(f"\nFinal 10 Distinct Angle Photos extracted:")
for idx, a in enumerate(distinct_angles):
    print(f"{idx+1}. [{a['angle']}] {a['source']}: {a['url'][:70]}...")

