import requests, json

api_key = 'c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9'

# Let's search using the Nike Revolution 7 FB2207-403 image
test_url = 'https://static.nike.com/a/images/t_PDP_1728_v1/f_auto,q_auto:eco/0cf7e2f5-b6d4-42ea-9e79-58b8f36c53fa/revolution-7-road-running-shoes-698Ccm.png'

r = requests.get('https://serpapi.com/search.json', params={
    'engine': 'google_lens',
    'url': test_url,
    'api_key': api_key
}, timeout=25)

print('status:', r.status_code)
d = r.json()
print("Keys in response:", list(d.keys()))

if 'knowledge_graph' in d:
    print("Knowledge graph:", d['knowledge_graph'])

matches = d.get('visual_matches', [])
print(f"Total visual_matches: {len(matches)}")
for i, m in enumerate(matches[:15]):
    print(f"{i+1}. Source: [{m.get('source')}] | Title: {m.get('title')}")
    print(f"   Link: {m.get('link')}")
    print(f"   Orig: {m.get('original')} | Thumb: {m.get('thumbnail')}")

