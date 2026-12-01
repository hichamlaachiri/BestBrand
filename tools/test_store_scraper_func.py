import requests, json, re
from bs4 import BeautifulSoup
from urllib.parse import urlparse

def is_shopping_link(url):
    if not url: return False
    u = url.lower()
    bad = ['instagram.', 'facebook.', 'pinterest.', 'tiktok.', 'twitter.', 'x.com', 'youtube.', 'reddit.', 'linkedin.']
    if any(b in u for b in bad):
        return False
    return True

def scrape_store_gallery_images(page_url, source_name="Store"):
    print(f"Scraping [{source_name}]: {page_url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7'
    }
    html = ""
    try:
        r = requests.get(page_url, headers=headers, timeout=6, verify=False)
        if r.status_code == 200 and len(r.text) > 3000:
            html = r.text
    except Exception:
        pass

    if not html:
        try:
            s_url = f"http://api.scraperapi.com?api_key=d95f6ce90c5ea5bd4cbea9274d6ea65b&url={page_url}"
            r = requests.get(s_url, timeout=12)
            if r.status_code == 200 and len(r.text) > 3000:
                html = r.text
        except Exception:
            pass

    if not html:
        return []

    soup = BeautifulSoup(html, 'html.parser')
    candidates = []

    # 1. JSON-LD Schema product images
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
                                candidates.append(im)
                            elif isinstance(im, dict) and im.get('contentUrl'):
                                candidates.append(im.get('contentUrl'))
                    elif isinstance(imgs, str) and imgs.startswith('http'):
                        candidates.append(imgs)
        except Exception:
            pass

    # 2. Extract from img tags (prioritizing zoom, large, data-src)
    for img in soup.find_all('img'):
        src = (img.get('data-zoom-image') or img.get('data-large-image') or 
               img.get('data-original') or img.get('data-src') or img.get('src') or '')
        if not src:
            continue
        if src.startswith('//'): src = 'https:' + src
        if not src.startswith('http'): continue
        
        src_lower = src.lower()
        if any(b in src_lower for b in ['.svg', 'logo', 'icon', 'badge', 'banner', 'avatar', 'payment', 'flag', '1x1', 'loader', 'star', 'rating', 'sprite']):
            continue

        # Check for dimensions if available
        w = img.get('width')
        h = img.get('height')
        if w and w.isdigit() and int(w) < 180: continue
        if h and h.isdigit() and int(h) < 180: continue

        candidates.append(src)

    # 3. Extract from picture source srcset
    for source in soup.find_all('source'):
        srcset = source.get('srcset')
        if srcset:
            parts = [p.strip().split(' ')[0] for p in srcset.split(',') if p.strip()]
            for p in parts:
                if p.startswith('//'): p = 'https:' + p
                if p.startswith('http') and not any(b in p.lower() for b in ['.svg', 'logo', 'icon', 'badge']):
                    candidates.append(p)

    # Clean & normalize image URLs (e.g. upgrade resolution if parameters exist)
    clean_list = []
    seen = set()
    for u in candidates:
        # Boost resolution for known CDNs (Unisport, Nike, Shopify, etc.)
        mod_url = u
        if 'thumblr.uniid.it' in mod_url:
            mod_url = re.sub(r'width=\d+', 'width=3840', mod_url)
        elif 'static.nike.com' in mod_url:
            mod_url = re.sub(r't_[A-Za-z0-9_]+', 't_PDP_1728_v1', mod_url)
        elif 'cdn.shopify.com' in mod_url:
            mod_url = re.sub(r'_\d+x\d+\.', '.', mod_url)

        base = mod_url.split('?')[0].split('/')[-1].lower()
        slug = re.sub(r'[^a-z0-9]', '', base)
        if len(slug) >= 6 and slug not in seen:
            seen.add(slug)
            clean_list.append(mod_url)

    print(f"  -> Extracted {len(clean_list)} clean images from {source_name}")
    return clean_list

# Test with Unisport URL
imgs = scrape_store_gallery_images("https://www.unisportstore.com/training-pants/nike-tech/429696/", "Unisport")
for i, img in enumerate(imgs[:5]):
    print(f"  {i+1}. {img}")

