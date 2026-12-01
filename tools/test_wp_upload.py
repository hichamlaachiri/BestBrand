import sys
sys.path.insert(0, '.')
import backend.config as cfg
import requests
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wp_base = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
media_url = f'{wp_base}/media'
print('Testing WordPress media upload to:', media_url)

headers = {'Content-Disposition': 'attachment; filename="lens_probe.jpg"', 'Content-Type': 'image/jpeg'}
img_bytes = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c $.\' \",#\x1c\x1c(7),01444\x1f\'9=82<.342\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9'

r = requests.post(media_url, auth=auth, headers=headers, data=img_bytes, timeout=15, verify=False)
print('WP media upload status:', r.status_code)
if r.ok:
    media_id = r.json().get('id')
    source_url = r.json().get('source_url')
    print('Uploaded URL:', source_url)
    # delete test media
    requests.delete(f"{media_url}/{media_id}?force=true", auth=auth, verify=False, timeout=10)
    print("Cleaned up test media item.")

