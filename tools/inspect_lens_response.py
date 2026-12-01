import requests, json

api_key = 'c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9'
test_url = 'https://static.nike.com/a/images/t_PDP_1728_v1/f_auto,q_auto:eco/0cf7e2f5-b6d4-42ea-9e79-58b8f36c53fa/revolution-7-road-running-shoes-698Ccm.png'

r = requests.get('https://serpapi.com/search.json', params={
    'engine': 'google_lens',
    'url': test_url,
    'api_key': api_key
}, timeout=25)

d = r.json()
print("Top-level keys:", list(d.keys()))
for k in d:
    if k not in ['search_metadata', 'search_parameters']:
        v = d[k]
        if isinstance(v, list):
            print(f"Key '{k}': list with {len(v)} items")
            if v and isinstance(v[0], dict):
                print(f"   First item keys: {list(v[0].keys())}")
        elif isinstance(v, dict):
            print(f"Key '{k}': dict with keys {list(v.keys())}")
            print(f"   Sample: {str(v)[:200]}")
        else:
            print(f"Key '{k}': {str(v)[:100]}")

