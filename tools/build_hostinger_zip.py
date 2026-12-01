import os
import sys
import json
import time
import zipfile
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from qa_backend_service import _build_enriched_catalog

print("[1/3] Generating fresh enriched catalog.json...")
products = _build_enriched_catalog()
cat_path = os.path.join(ROOT, 'frontend', 'public', 'catalog.json')
with open(cat_path, 'w', encoding='utf-8') as f:
    json.dump({'products': products, 'count': len(products), 'cached_at': time.time()}, f, ensure_ascii=False, separators=(',', ':'))
print(f"  -> Saved {cat_path}: {os.path.getsize(cat_path)//1024} KB ({len(products)} products)")

print("[2/3] Building Vite production bundle...")
frontend_dir = os.path.join(ROOT, 'frontend')
subprocess.run('npm run build', cwd=frontend_dir, shell=True, check=True)

print("[3/3] Packaging bestbrand007_hostinger.zip...")
dist_dir = os.path.join(frontend_dir, 'dist')
zip_path = os.path.join(ROOT, 'bestbrand007_hostinger.zip')
exclude = {'caisse_sku_map.json', 'caisse_stock.json', 'caisse_barcodes.json', 'barcodes.json', 'SLIDER 2.mov', 'test_img.html'}

file_count = 0
with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
    for dp, _, fns in os.walk(dist_dir):
        for fn in fns:
            if fn in exclude:
                continue
            fp = os.path.join(dp, fn)
            arc = os.path.relpath(fp, dist_dir)
            zf.write(fp, arc)
            file_count += 1

print(f"\nDONE! Created {zip_path} ({os.path.getsize(zip_path)/(1024*1024):.2f} MB, {file_count} files)")
