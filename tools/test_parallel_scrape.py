import requests, re, json
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed

def is_valid_store_url(url: str) -> bool:
    if not url: return False
    u = url.lower()
    bad = ['instagram.', 'facebook.', 'pinterest.', 'tiktok.', 'twitter.', 'x.com', 'youtube.', 'reddit.', 'linkedin.']
    return not any(b in u for b in bad)

def scrape_store_page_images(page_url: str, source_name: str = "Store") -> list:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7'
    }
    html = ""
    try:
        r = requests.get(page_url, headers=headers, timeout=7, verify=False)
        if r.status_code == 200 and len(r.text) > 2500:
            html = r.text
    except Exception:
        pass

    if not html:
        return []

    soup = BeautifulSoup(html, 'html.parser')
    raw_candidates = []

    # 1. JSON-LD Schema
    for s in soup.find_all('script', type='application/ld+json'):
        try:
            raw_t = s.string or ""
            data = json.loads(raw_t)
            objs = data if isinstance(data, list) else [data]
            for o in objs:
                if isinstance(o, dict):
                    imgs = o.get('image')
                    if isinstance(imgs, list):
                        for im in imgs:
                            if isinstance(im, str) and im.startswith('http'):
                                raw_candidates.append(im)
                            elif isinstance(im, dict) and im.get('contentUrl'):
                                raw_candidates.append(im.get('contentUrl'))
                    elif isinstance(imgs, str) and imgs.startswith('http'):
                        raw_candidates.append(imgs)
        except Exception:
            pass

    # 2. OpenGraph / Twitter meta
    for m in soup.find_all('meta'):
        prop = m.get('property') or m.get('name') or ''
        if prop in ['og:image', 'og:image:secure_url', 'twitter:image']:
            c = m.get('content')
            if c and c.startswith('http'):
                raw_candidates.append(c)

    # 3. HTML <img> tags
    for img in soup.find_all('img'):
        src = (img.get('data-zoom-image') or img.get('data-large-image') or 
               img.get('data-original') or img.get('data-src') or img.get('src') or '')
        if src:
            if src.startswith('//'): src = 'https:' + src
            if src.startswith('http'): raw_candidates.append(src)

    # 4. Regex scan HTML for known CDNs
    cdn_matches = re.findall(r'https?://[^\s"\'<>\\]+\.(?:jpg|jpeg|png|webp)', html, re.I)
    for c_url in cdn_matches:
        c_lower = c_url.lower()
        if any(token in c_lower for token in [
            'thumblr.uniid.it/product', 'cdn.blazimg.com', 'gfx.r-gol.com',
            'mosaic', 'static.nike.com/a/images', 'images.stockx.com',
            'image.goat.com', 'm.media-amazon.com/images/i', 'cdn.shopify.com',
            'voetbalshop', 'foot-store', 'asphaltgold', 'footdistrict', 'kickscrew'
        ]):
            raw_candidates.append(c_url)

    # Filter out trash assets & SVGs
    bad_keywords = ['logo', 'icon', 'badge', 'banner', 'avatar', 'payment', 'flag', '1x1', 'loader', 'star', 'sprite', 'tracker', 'button', 'country', 'commons', '.svg']
    
    clean_list = []
    seen = set()

    for u in raw_candidates:
        u_lower = u.lower()
        if any(b in u_lower for b in bad_keywords):
            continue
        base = u.split('?')[0].split('/')[-1].split('.')[0].lower()
        if len(base) < 6:
            continue
        
        # Boost CDN resolution to ultra HD
        mod_url = u
        if 'thumblr.uniid.it' in mod_url:
            mod_url = re.sub(r'width=\d+', 'width=3840', mod_url)
        elif 'static.nike.com' in mod_url:
            mod_url = re.sub(r't_[A-Za-z0-9_]+', 't_PDP_1728_v1', mod_url)
        elif 'cdn.shopify.com' in mod_url:
            mod_url = re.sub(r'_\d+x\d+\.', '.', mod_url)

        if base not in seen:
            seen.add(base)
            clean_list.append((mod_url, source_name))

    return clean_list

# Test with Google Lens results
store_links = [
    {'source': 'Unisport', 'url': 'https://www.unisportstore.com/training-jackets/nike-running-jacket-nsw-air-run-photon-dusttropical-twist/385989/'},
    {'source': 'Foot-store', 'url': 'https://foot-store.com/hm0187-025-waterproof-jacket-nike-air-run-photon-dust-tropical-twist'},
    {'source': 'R-GOL', 'url': 'https://www.r-gol.com/en/jacket-nike-air-woven,p-194938'}
]

candidates = []
with ThreadPoolExecutor(max_workers=3) as ex:
    futs = {ex.submit(scrape_store_page_images, s['url'], s['source']): s for s in store_links}
    for f in as_completed(futs):
        st = futs[f]
        res = f.result()
        print(f"Scraped {st['source']}: {len(res)} images")
        for u, src in res:
            candidates.append({'url': u, 'source': src})

print(f"\nTOTAL HIGH-RES IMAGES FROM 3 STORES: {len(candidates)}")
for i, c in enumerate(candidates[:10]):
    print(f"Slot {i+1}: [{c['source']}] {c['url']}")
