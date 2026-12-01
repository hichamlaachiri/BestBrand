import requests, re

url = 'https://en.zalando.de/nike-sportswear-outdoor-jacket-white-zir03huqt-001.html'
r_sc = requests.get(f"http://api.scraperapi.com?api_key=d95f6ce90c5ea5bd4cbea9274d6ea65b&url={url}", timeout=20)
print('Scraperapi status:', r_sc.status_code, 'len:', len(r_sc.text))
zt = re.findall(r'https?://[^\s"\'<>]*(?:ztat\.net|zalando)[^\s"\'<>]+\.(?:jpg|jpeg|png|webp)', r_sc.text, re.I)
print(f'Zalando ztat matches: {len(zt)}')
for z in list(set(zt))[:10]:
    print(' ', z)
