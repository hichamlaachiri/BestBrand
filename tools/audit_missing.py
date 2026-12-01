import sys, struct, re
sys.path.insert(0, r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

from backend.sync.ecommerce_client import WooCommerceBridgeClient
from backend.sync.sync_manager import normalize_sku_key

client = WooCommerceBridgeClient()

with open(r"C:\SMART gestcaisse\SMARTBASE-2026\Article.FIC", "rb") as f:
    data = f.read()

matches = [m.start() for m in re.finditer(b"AR[0-9]{7}", data)]
fam7 = []
fam13 = []

for idx in matches:
    code = data[idx:idx+9].decode("latin1", "ignore").strip()
    ptr = data[idx-8:idx]
    if ptr == b"\xff\xff\xff\xff\xff\xff\xff\xff":
        continue
    fam_id = struct.unpack("<q", data[idx-16:idx-8])[0]
    ref = data[idx-85:idx-10].decode("latin1", "ignore").split("\x00")[0].strip()
    bc = data[idx+51:idx+75].decode("latin1", "ignore").split("\x00")[0].strip()
    
    if fam_id == 7:
        fam7.append({"code": code, "ref": ref, "bc": bc})
    elif fam_id == 13:
        fam13.append({"code": code, "ref": ref, "bc": bc})

# Fetch all published products from WC
page = 1
wc_pub = []
while True:
    res = client.session.get(f"{client.base_url}/products?per_page=100&page={page}&status=publish", auth=client.auth).json()
    if not res or not isinstance(res, list):
        break
    wc_pub.extend(res)
    if len(res) < 100:
        break
    page += 1

print(f"Total WC Published: {len(wc_pub)}")

# Check Famille 7 (TARBOUCH)
print(f"\n--- CHECKING {len(fam7)} TARBOUCH ARTICLES ---")
fam7_missing = []
for art in fam7:
    ref = art["ref"]
    code = art["code"]
    bc = art["bc"]
    matched = None
    for p in wc_pub:
        p_sku = p.get("sku", "")
        p_name = p.get("name", "")
        p_bcs = [m.get("value", "") for m in p.get("meta_data", []) if "_barcode" in m.get("key")]
        all_bc_str = ",".join(p_bcs)
        
        if bc and bc in all_bc_str:
            matched = p
            break
        if normalize_sku_key(p_sku) in normalize_sku_key(ref) or normalize_sku_key(ref) in normalize_sku_key(p_sku):
            matched = p
            break
    if matched:
        p_id = matched["id"]
        p_sku = matched["sku"]
        print(f"  ✅ {code} [{ref}] -> WC #{p_id} ({p_sku})")
    else:
        fam7_missing.append(art)
        print(f"  ❌ MISSING FROM SITE: {code} [{ref}] | BC: {bc}")

# Check Famille 13 (ONOS)
print(f"\n--- CHECKING {len(fam13)} ONOS ARTICLES ---")
fam13_missing = []
for art in fam13:
    ref = art["ref"]
    code = art["code"]
    bc = art["bc"]
    matched = None
    for p in wc_pub:
        p_sku = p.get("sku", "")
        p_name = p.get("name", "")
        p_bcs = [m.get("value", "") for m in p.get("meta_data", []) if "_barcode" in m.get("key")]
        all_bc_str = ",".join(p_bcs)
        
        if bc and bc in all_bc_str:
            matched = p
            break
        if normalize_sku_key(p_sku) in normalize_sku_key(ref) or normalize_sku_key(ref) in normalize_sku_key(p_sku):
            matched = p
            break
    if matched:
        p_id = matched["id"]
        p_sku = matched["sku"]
        print(f"  ✅ {code} [{ref}] -> WC #{p_id} ({p_sku})")
    else:
        fam13_missing.append(art)
        print(f"  ❌ MISSING FROM SITE: {code} [{ref}] | BC: {bc}")

print(f"\nSummary:")
print(f"  TARBOUCH missing count: {len(fam7_missing)}")
print(f"  ONOS missing count    : {len(fam13_missing)}")
