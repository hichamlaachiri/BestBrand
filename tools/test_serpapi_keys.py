import requests

keys = [
    '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685',
    '0fa657dff217b51f798ed3faaa7b6c0bc8d95fd899b2a302e240a02d41f8d258'
]
test_img = 'https://images.stockx.com/images/Nike-Free-RN-Flyknit-2017-Black-White.jpg'
for idx, k in enumerate(keys):
    try:
        r = requests.get('https://serpapi.com/search', params={'engine': 'google_lens', 'url': test_img, 'api_key': k}, timeout=15)
        print(f"Key {idx+1} ({k[:8]}...): status={r.status_code}")
        if r.status_code != 200:
            print("  Response:", r.text[:200])
        else:
            data = r.json()
            matches = data.get('visual_matches', [])
            print(f"  OK! Visual matches found: {len(matches)}")
            if matches:
                print(f"  Sample 1: title='{matches[0].get('title')}', source='{matches[0].get('source')}'")
    except Exception as e:
        print(f"Key {idx+1} error: {e}")

