import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests
from backend.config import WEB_API_URL, WP_USER, WP_APP_PASSWORD
AUTH = (WP_USER, WP_APP_PASSWORD)

for pid in [10455, 10461, 10464, 10871, 10883, 10872, 10873, 11046, 11047]:
    r = requests.get(f'{WEB_API_URL}/products/{pid}', auth=AUTH)
    if r.ok:
        p = r.json()
        print(f"ID #{pid}: SKU='{p.get('sku')}' | Name='{p.get('name')}' | Cats={[c.get('name') for c in p.get('categories', [])]}")
