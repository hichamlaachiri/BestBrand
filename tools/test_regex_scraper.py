import requests, re

def scrape_images_regex(html, page_url):
    raw_urls = set(re.findall(r'https?://[^\s"\'<>\\]+\.(?:jpg|jpeg|png|webp)', html, re.I))
    clean_urls = []
    seen = set()
    
    # Filter out trash
    bad_keywords = ['logo', 'icon', 'badge', 'banner', 'avatar', 'payment', 'flag', '1x1', 'loader', 'star', 'sprite', 'tracker', 'button']
    
    for u in raw_urls:
        u_lower = u.lower()
        if any(b in u_lower for b in bad_keywords):
            continue
        # Extract base filename
        base = u.split('/')[-1].split('.')[0].lower()
        if len(base) < 6:
            continue
        
        # Boost CDN resolution
        mod_url = u
        if 'thumblr.uniid.it' in mod_url:
            mod_url = re.sub(r'width=\d+', 'width=3840', mod_url)
        elif 'static.nike.com' in mod_url:
            mod_url = re.sub(r't_[A-Za-z0-9_]+', 't_PDP_1728_v1', mod_url)
        elif 'cdn.shopify.com' in mod_url:
            mod_url = re.sub(r'_\d+x\d+\.', '.', mod_url)

        if base not in seen:
            seen.add(base)
            clean_urls.append(mod_url)
            
    return clean_urls

url = 'https://www.unisportstore.com/training-jackets/nike-running-jacket-nsw-air-run-photon-dusttropical-twist/385989/'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
r = requests.get(url, headers=headers)
imgs = scrape_images_regex(r.text, url)
print(f"Extracted {len(imgs)} images:")
for i in imgs:
    print(" ", i)

