import os, sys, requests, json
sys.path.insert(0, '.')
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
media_url = f"{cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')}/media"

img_path = r"Images\IH4303_011\IH4303_011_1.jpg"
with open(img_path, 'rb') as f:
    img_data = f.read()

headers = {'Content-Disposition': 'attachment; filename="lens_probe_real.jpg"', 'Content-Type': 'image/jpeg'}
r = requests.post(media_url, auth=auth, headers=headers, data=img_data, timeout=20, verify=False)
if not r.ok:
    print("WP upload failed:", r.status_code, r.text)
    exit(1)

uploaded_url = r.json().get('source_url')
media_id = r.json().get('id')
print(f"Uploaded real image to WP: {uploaded_url}")

serp_key = '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685'
res = requests.get('https://serpapi.com/search', params={'engine': 'google_lens', 'url': uploaded_url, 'api_key': serp_key}, timeout=25)

print("SerpApi Lens status:", res.status_code)
if res.ok:
    data = res.json()
    matches = data.get('visual_matches', [])
    print(f"Visual matches count: {len(matches)}")
    for m in matches[:5]:
        print(f"  * [{m.get('source')}] {m.get('title')} (Link: {m.get('link')})")

# Cleanup probe image
requests.delete(f"{media_url}/{media_id}?force=true", auth=auth, verify=False, timeout=10)
print("Probe media cleaned up.")

