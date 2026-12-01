import requests, re, json
from bs4 import BeautifulSoup

sku = 'FB2207-403'
nike_url = f"https://www.nike.com/t/revolution-7-road-running-shoes-698Ccm/{sku}"
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9'
}

r = requests.get(f"https://api.nike.com/product_feed/threads/v3/?filter=marketplace(US)&filter=language(en)&filter=channelId(d9a5fc78-057a-453a-a493-272a00c6347f)&filter=productInfo.merchProduct.styleColor({sku})", headers=headers, timeout=10)
print('Nike API status:', r.status_code)
if r.status_code == 200:
    data = r.json()
    objects = data.get('objects', [])
    print(f"Nike API returned {len(objects)} objects")
    for obj in objects:
        for pinfo in obj.get('productInfo', []):
            merch = pinfo.get('merchProduct', {})
            print("Product:", merch.get('labelName'), merch.get('styleColor'))
            for node in pinfo.get('imageUrls', []):
                print("  Nike Image:", node)

