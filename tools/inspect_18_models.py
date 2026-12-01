import sys, struct, re
sys.path.insert(0, r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")

from backend.sync.ecommerce_client import WooCommerceBridgeClient
from backend.sync.sync_manager import normalize_sku_key

client = WooCommerceBridgeClient()

with open(r"C:\SMART gestcaisse\SMARTBASE-2026\Article.FIC", "rb") as f:
    data = f.read()

matches = [m.start() for m in re.finditer(b"AR[0-9]{7}", data)]
caisse_models = {}

for idx in matches:
    if data[idx-8:idx] == b"\xff\xff\xff\xff\xff\xff\xff\xff":
        continue
    fam_id = struct.unpack("<q", data[idx-16:idx-8])[0]
    if fam_id == 13:
        ref = data[idx-85:idx-10].decode("latin1", "ignore").split("\x00")[0].strip()
        code = data[idx:idx+9].decode("latin1", "ignore").strip()
        
        # Normalize parent
        p_sku = re.sub(r"[\s\-](XS|S|M|L|XL|XXL)$", "", ref, flags=re.I).strip()
        caisse_models.setdefault(p_sku, []).append({"code": code, "ref": ref})

print(f"Total Caisse Parent Models in Famille 13 (ONOS): {len(caisse_models)}")
for i, (m, arts) in enumerate(sorted(caisse_models.items()), 1):
    refs = [a["ref"] for a in arts]
    print(f"{i:2d}. Modèle: '{m}' ({len(arts)} articles): {refs}")

# Now fetch all published products in Underwear category (26)
wc_prods = client.session.get(f"{client.base_url}/products?category=26&status=publish&per_page=100", auth=client.auth).json()
print(f"\nTotal Published Underwear Models on Site: {len(wc_prods)}")
for i, p in enumerate(wc_prods, 1):
    sku = p.get("sku")
    name = p.get("name")
    attrs = [a.get("options", []) for a in p.get("attributes", []) if a.get("name", "").lower() in ("taille", "size")]
    sizes = attrs[0] if attrs else []
    print(f"{i:2d}. WC #{p.get('id')} | SKU: '{sku}' ({len(sizes)} tailles): {sizes}")
