import requests, json

api_key = 'c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9'
test_url = 'https://ghostwhite-chamois-737385.hostingersite.com/wp-content/uploads/2026/11/bb_custom_fb2207_403_1794603308.jpg'

r = requests.get('https://serpapi.com/search.json', params={
    'engine': 'google_lens',
    'url': test_url,
    'api_key': api_key
}, timeout=25)

d = r.json()
print("Top-level keys:", list(d.keys()))

matches = d.get('visual_matches', [])
print(f"Total visual_matches: {len(matches)}")
for i, m in enumerate(matches[:20]):
    print(f"{i+1}. Source: [{m.get('source')}] | Title: {m.get('title')}")
    print(f"    Link: {m.get('link')}")
    print(f"    Orig: {m.get('original')} | Thumb: {m.get('thumbnail')}")

