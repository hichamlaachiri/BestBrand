import requests, re
from bs4 import BeautifulSoup

stores = [
    ('Unisport', 'https://www.unisportstore.com/training-jackets/nike-running-jacket-nsw-air-run-photon-dusttropical-twist/385989/'),
    ('Foot-store', 'https://foot-store.com/hm0187-025-waterproof-jacket-nike-air-run-photon-dust-tropical-twist'),
    ('Zalando', 'https://en.zalando.de/nike-sportswear-outdoor-jacket-white-zir03huqt-001.html'),
    ('ASOS', 'https://www.asos.com/nike/nike-air-run-jacket-in-grey-and-turquoise/prd/207054254'),
    ('R-GOL', 'https://www.r-gol.com/en/jacket-nike-air-woven,p-194938')
]

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7'
}

for name, url in stores:
    try:
        r = requests.get(url, headers=headers, timeout=10, verify=False)
        html = r.text if r.status_code == 200 else ""
        if not html:
            # Fallback scraperapi
            r_sc = requests.get(f"http://api.scraperapi.com?api_key=d95f6ce90c5ea5bd4cbea9274d6ea65b&url={url}", timeout=15)
            if r_sc.status_code == 200:
                html = r_sc.text
    except Exception as e:
        html = ""

    soup = BeautifulSoup(html, 'html.parser') if html else None
    imgs = []
    
    # 1. JSON-LD
    if soup:
        for s in soup.find_all('script', type='application/ld+json'):
            try:
                import json
                d = json.loads(s.string or '')
                items = d if isinstance(d, list) else [d]
                for it in items:
                    im = it.get('image')
                    if isinstance(im, list):
                        imgs.extend([x for x in im if isinstance(x, str)])
                    elif isinstance(im, str):
                        imgs.append(im)
            except Exception:
                pass

    # 2. Meta
    if soup:
        for m in soup.find_all('meta'):
            p = m.get('property') or m.get('name') or ''
            if p in ['og:image', 'twitter:image']:
                c = m.get('content')
                if c and c.startswith('http'): imgs.append(c)

    # 3. CDN regex
    cdn_links = re.findall(r'https?://[^\s"\'<>\\]+\.(?:jpg|jpeg|png|webp)', html, re.I)
    for cl in cdn_links:
        cl_l = cl.lower()
        if any(k in cl_l for k in ['thumblr.uniid.it/product', 'foot-store', 'zalando', 'ztat.net', 'asos-media', 'r-gol', 'static.nike.com', 'media-amazon']):
            imgs.append(cl)

    # Filter
    valid = []
    seen = set()
    for im in imgs:
        im_l = im.lower()
        if any(b in im_l for b in ['.svg', 'logo', 'icon', 'badge', 'banner', 'avatar', 'payment', 'flag', 'loader', 'star']):
            continue
        base = im.split('?')[0].split('/')[-1].split('.')[0].lower()
        if len(base) >= 5 and base not in seen:
            seen.add(base)
            valid.append(im)

    print(f"=== {name}: {len(valid)} product images found ===")
    for v in valid[:5]:
        print(f"   {v}")

