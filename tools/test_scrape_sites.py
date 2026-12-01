import requests, json, re
from bs4 import BeautifulSoup
from urllib.parse import urlparse

def is_valid_store_url(url):
    if not url: return False
    u = url.lower()
    # Filter out social media and non-product pages
    bad_domains = ['instagram.com', 'facebook.com', 'pinterest.com', 'tiktok.com', 'twitter.com', 'x.com', 'youtube.com']
    if any(b in u for b in bad_domains):
        return False
    return True

def scrape_product_images(page_url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
    }
    html = ""
    try:
        r = requests.get(page_url, headers=headers, timeout=6, verify=False)
        if r.status_code == 200 and len(r.text) > 2000:
            html = r.text
    except Exception:
        pass

    if not html:
        try:
            s_url = f"http://api.scraperapi.com?api_key=d95f6ce90c5ea5bd4cbea9274d6ea65b&url={page_url}"
            r = requests.get(s_url, timeout=12)
            if r.status_code == 200:
                html = r.text
        except Exception:
            pass

    if not html:
        return []

    soup = BeautifulSoup(html, 'html.parser')
    images = []

    # 1. JSON-LD schema
    for s in soup.find_all('script', type='application/ld+json'):
        try:
            data = json.loads(s.string)
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and 'image' in item:
                        im = item['image']
                        if isinstance(im, list): images.extend([x for x in im if isinstance(x, str)])
                        elif isinstance(im, str): images.append(im)
            elif isinstance(data, dict):
                im = data.get('image')
                if isinstance(im, list): images.extend([x for x in im if isinstance(x, str)])
                elif isinstance(im, str): images.append(im)
        except Exception:
            pass

    # 2. OpenGraph & Twitter
    for meta in soup.find_all('meta'):
        prop = meta.get('property') or meta.get('name') or ''
        if prop in ['og:image', 'og:image:secure_url', 'twitter:image']:
            content = meta.get('content')
            if content and content.startswith('http'):
                images.append(content)

    # 3. High-res product images & srcset
    for img in soup.find_all('img'):
        src = (img.get('data-zoom-image') or img.get('data-large-image') or 
               img.get('data-original') or img.get('data-src') or img.get('src'))
        if not src:
            continue
        if src.startswith('//'): src = 'https:' + src
        if not src.startswith('http'): continue
        
        # Filter unwanted assets
        src_lower = src.lower()
        if any(b in src_lower for b in ['.svg', 'logo', 'icon', 'badge', 'banner', 'avatar', 'payment', 'flag', '1x1', 'loader', 'star']):
            continue

        images.append(src)

    # 4. Sources in <picture>
    for source in soup.find_all('source'):
        srcset = source.get('srcset')
        if srcset:
            parts = [p.strip().split(' ')[0] for p in srcset.split(',') if p.strip()]
            for p in parts:
                if p.startswith('//'): p = 'https:' + p
                if p.startswith('http') and not any(b in p.lower() for b in ['.svg', 'logo', 'icon', 'badge']):
                    images.append(p)

    # Deduplicate
    unique = []
    seen = set()
    for u in images:
        if not u.startswith('http'): continue
        # Normalize for deduplication
        base = u.split('?')[0].split('/')[-1].lower()
        slug = re.sub(r'[^a-z0-9]', '', base)
        if len(slug) > 6 and slug not in seen:
            seen.add(slug)
            unique.append(u)

    return unique

print("Module test loaded successfully.")

