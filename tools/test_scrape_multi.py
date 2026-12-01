import requests, re
from bs4 import BeautifulSoup

url = 'https://www.voetbalshop.be/nike-sportswear-air-survetement-full-zip-woven-gris-turquoise-noir.html'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'}
r = requests.get(url, headers=headers, verify=False, timeout=10)
print('status:', r.status_code, 'len:', len(r.text))

soup = BeautifulSoup(r.text, 'html.parser')
for img in soup.find_all('img'):
    print('img src:', img.get('src') or img.get('data-src'))

matches = re.findall(r'https?://[^\s"\'<>]+\.(?:jpg|jpeg|png|webp)', r.text, re.I)
print(f'Total matches: {len(matches)}')
for m in set(matches):
    if any(k in m.lower() for k in ['product', 'media', 'catalog', 'upload', 'images']):
        print('  CDN:', m)

