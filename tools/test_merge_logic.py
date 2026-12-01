import json, os

sku_map_file = 'frontend/public/caisse_sku_map.json'
stock_file = 'frontend/public/caisse_stock.json'
barcodes_file = 'frontend/public/caisse_barcodes.json'

with open(sku_map_file, 'r', encoding='utf-8') as f:
    sku_map = json.load(f)

with open(stock_file, 'r', encoding='utf-8') as f:
    stock_map = json.load(f)

print(f"Loaded maps: sku_map={len(sku_map)}, stock_map={len(stock_map)}")
target_sku = 'HV0959-365'
source_sku = 'Hv0959 365'

t_entry = sku_map.get(target_sku) or {}
s_entry = sku_map.get(source_sku) or {}

print("Target entry canonical:", t_entry.get('canonical_parent'))
print("Source entry canonical:", s_entry.get('canonical_parent'))
print("Target sizes:", list(t_entry.get('sizes', {}).keys()))
print("Source sizes:", list(s_entry.get('sizes', {}).keys()))

