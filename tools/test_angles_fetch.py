import requests

serp_key = '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685'
query = "Nike Tech Men's Fleece Joggers IH4303-011"
res = requests.get('https://serpapi.com/search', params={'engine': 'google_images', 'q': query, 'api_key': serp_key}, timeout=20)
if res.ok:
    data = res.json()
    images = data.get('images_results', [])
    print(f"Images found: {len(images)}")
    for i, img in enumerate(images[:10]):
        print(f"{i+1}. Source: {img.get('source')} | Title: {img.get('title')[:40]} | URL: {img.get('original')[:70]}...")

