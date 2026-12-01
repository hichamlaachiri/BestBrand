import requests, re

url = 'https://www.unisportstore.com/training-jackets/nike-running-jacket-nsw-air-run-photon-dusttropical-twist/385989/'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
r = requests.get(url, headers=headers)

# Find all occurrences of image URLs
all_urls = set(re.findall(r'https?://[^\s"\'<>]+\.(?:jpg|jpeg|png|webp)[^\s"\'<>]*', r.text))
prod_imgs = [m for m in all_urls if '385989' in m]
print(f"Total images with product id 385989: {len(prod_imgs)}")
for u in sorted(prod_imgs):
    print(" ", u)

# Also check any other product images in the page
all_uniid = [m for m in all_urls if 'product/' in m]
print(f"Total product images: {len(all_uniid)}")
for u in sorted(all_uniid):
    print(" ", u)

