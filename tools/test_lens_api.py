import requests, json

api_key = '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685'
test_url = 'https://thumblr.uniid.it/product/385989/3450c2a23322.jpg'

r = requests.get('https://serpapi.com/search.json', params={
    'engine': 'google_lens',
    'url': test_url,
    'api_key': api_key
}, timeout=25)

print('status:', r.status_code)
d = r.json()
exact = d.get('exact_matches', [])
visual = d.get('visual_matches', [])
print(f'exact_matches: {len(exact)}, visual_matches: {len(visual)}')

all_matches = exact + visual
for i, m in enumerate(all_matches[:20]):
    print(f"{i+1}. [{m.get('source')}] {m.get('title')} | Link: {m.get('link')}")
    print(f"    orig: {m.get('original')} | thumb: {m.get('thumbnail')}")

