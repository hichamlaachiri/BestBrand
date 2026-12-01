import requests, re, json
from bs4 import BeautifulSoup

def extract_product_images_from_url(page_url):
    print(f"Scraping product page: {page_url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
    }
    html = ""
    try:
        r = requests.get(page_url, headers=headers, timeout=8, verify=False)
        if r.status_code == 200 and len(r.text) > 2000:
            html = r.text
        else:
            print(f"  Direct get returned status {r.status_code}")
    except Exception as e:
        print(f"  Direct error: {e}")

    # Fallback to ScraperAPI if direct request failed
    if not html:
        try:
            print("  Trying ScraperAPI fallback...")
            s_url = f"http://api.scraperapi.com?api_key=d95f6ce90c5ea5bd4cbea9274d6ea65b&url={page_url}"
            r = requests.get(s_url, timeout=15)
            if r.status_code == 200:
                html = r.text
        except Exception as e:
            print(f"  ScraperAPI error: {e}")

    if not html:
        return []

    soup = BeautifulSoup(html, 'html.parser')
    images = []

    # 1. Search meta og:image or JSON-LD schema
    for s in soup.find_all('script', type='application/ld+json'):
        try:
            data = json.loads(s.string)
            if isinstance(data, dict):
                imgs = data.get('image')
                if isinstance(imgs, list):
                    for im in imgs:
                        if isinstance(im, str) and im.startswith('http'):
                            images.append(im)
                elif isinstance(imgs, str) and imgs.startswith('http'):
                    images.append(imgs)
        except Exception:
            pass

    # 2. Search all <img> tags, especially gallery/product images
    for img in soup.find_all('img'):
        src = img.get('src') or img.get('data-src') or img.get('data-zoom-image') or img.get('data-large-image') or img.get('data-original')
        if not src:
            continue
        if src.startswith('//'):
            src = 'https:' + src
        if not src.startswith('http'):
            continue
        # Filter out icons, svgs, logos, tracking pixels
        src_lower = src.lower()
        if any(bad in src_lower for bad in ['.svg', 'logo', 'icon', 'badge', 'banner', 'payment', 'avatar', 'flag', '1x1', 'loader', 'pixel']):
            continue
        # Filter out tiny thumbnails if width/height is specified
        w = img.get('width')
        h = img.get('height')
        if w and w.isdigit() and int(w) < 150:
            continue
        if h and h.isdigit() and int(h) < 150:
            continue
        images.append(src)

    # 3. Search large picture / srcset
    for source in soup.find_all('source'):
        srcset = source.get('srcset')
        if srcset:
            parts = [p.strip().split(' ')[0] for p in srcset.split(',') if p.strip()]
            for p in parts:
                if p.startswith('//'): p = 'https:' + p
                if p.startswith('http') and not any(bad in p.lower() for bad in ['.svg', 'logo', 'icon', 'badge']):
                    images.append(p)

    # Deduplicate while preserving order
    unique = []
    seen = set()
    for u in images:
        clean = u.split('?')[0] if 'thumblr' not in u else u # keep params for CDNs like unisport
        base = u.split('?')[0].split('/')[-1]
        if base not in seen and len(base) > 4:
            seen.add(base)
            unique.append(u)

    print(f"  -> Extracted {len(unique)} candidate product images.")
    return unique

# Test with Unisport URL
test_url = "https://www.unisportstore.com/training-pants/nike-tech/429696/"
imgs = extract_product_images_from_url(test_url)
for i in imgs[:7]:
    print("  *", i)

