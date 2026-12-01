import os
import sys
import json
import time
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SSH_HOST = "147.93.93.160"
SSH_PORT = "65002"
SSH_USER = "u435659136"
SSH_KEY = r"C:\Users\Dell\.ssh\id_ed25519_bestbrand"
REMOTE_DIR = "domains/bestbrand007.com/public_html"

def run(cmd, cwd=None):
    print(f"> {cmd}")
    subprocess.run(cmd, cwd=cwd, shell=True, check=True)

def deploy(skip_catalog=False):
    # 1. Refresh catalog.json unless skipped
    if not skip_catalog:
        print("[1/3] Refreshing enriched catalog.json...")
        from qa_backend_service import _build_enriched_catalog
        products = _build_enriched_catalog()
        cat_path = os.path.join(ROOT, 'frontend', 'public', 'catalog.json')
        with open(cat_path, 'w', encoding='utf-8') as f:
            json.dump({'products': products, 'count': len(products), 'cached_at': time.time()}, f, ensure_ascii=False, separators=(',', ':'))
        print(f"  -> {len(products)} products written to catalog.json")

    # 2. Build frontend production bundle & clean ZIP
    print("[2/3] Building production bundle...")
    frontend_dir = os.path.join(ROOT, 'frontend')
    run('npm run build', cwd=frontend_dir)

    # Package clean deployment zip (excluding huge local-only files)
    import zipfile
    dist_dir = os.path.join(frontend_dir, 'dist')
    zip_path = os.path.join(ROOT, 'bestbrand007_hostinger.zip')
    exclude = {'caisse_sku_map.json', 'caisse_stock.json', 'caisse_barcodes.json', 'barcodes.json', 'SLIDER 2.mov', 'test_img.html'}
    if skip_catalog:
        exclude.add('catalog.json')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for dp, _, fns in os.walk(dist_dir):
            for fn in fns:
                if fn in exclude:
                    continue
                fp = os.path.join(dp, fn)
                zf.write(fp, os.path.relpath(fp, dist_dir))
    print(f"  -> Packaged {os.path.getsize(zip_path)/(1024*1024):.2f} MB")

    # 3. Upload via SCP & extract atomically on Hostinger via SSH
    print(f"[3/3] Deploying to Hostinger ({SSH_USER}@{SSH_HOST}:{SSH_PORT})...")
    ssh_opts = f'-i "{SSH_KEY}" -o StrictHostKeyChecking=no -o BatchMode=yes'
    run(f'scp {ssh_opts} -P {SSH_PORT} "{zip_path}" {SSH_USER}@{SSH_HOST}:~/{REMOTE_DIR}/bestbrand007_hostinger.zip')
    remote_cmd = (
        f"cd ~/{REMOTE_DIR} && "
        f"unzip -o bestbrand007_hostinger.zip && "
        f"rm -f bestbrand007_hostinger.zip && "
        f"echo DEPLOY_SUCCESS"
    )
    run(f'ssh {ssh_opts} -p {SSH_PORT} {SSH_USER}@{SSH_HOST} "{remote_cmd}"')
    print("\n✅ LIVE DEPLOY COMPLETE -> https://bestbrand007.com")

if __name__ == '__main__':
    skip_cat = '--fast' in sys.argv
    deploy(skip_catalog=skip_cat)
