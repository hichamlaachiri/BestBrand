import requests, json

api_key = 'c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9'
sku = 'FB2207-403'

r = requests.get('https://serpapi.com/search.json', params={
    'engine': 'google_images',
    'q': f'Nike {sku}',
    'api_key': api_key
}, timeout=25)

d = r.json()
items = d.get('images_results', [])
print(f"Total google_images for 'Nike {sku}': {len(items)}")
for i, it in enumerate(items[:15]):
    print(f"{i+1}. [{it.get('source')}] {it.get('title')} ({it.get('original')[:90]}...)")

