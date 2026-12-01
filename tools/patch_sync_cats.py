from pathlib import Path

sync_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\sync_manager.py")
with open(sync_path, "r", encoding="utf-8") as f:
    code = f.read()

old_func = '''def determine_categories(title: str, variations: list[dict]) -> list[dict]:
    """Auto-detects WooCommerce categories from shoe sizes or apparel keywords."""
    sizes = [str(v.get("size", "")).strip() for v in variations if str(v.get("size", "")).strip()]
    is_shoe = any(re.match(r'^(3[5-9]|4[0-8])(\.5)?$', s) for s in sizes)
    if is_shoe:
        return [{"id": 19, "name": "Sneakers"}]

    t_lower = title.lower()
    if any(k in t_lower for k in ("hoodie", "fleece", "windrunner", "jacket", "veste", "sweat")):
        return [{"id": 20, "name": "Hoodies"}, {"id": 21, "name": "Sportswear"}]
    elif any(k in t_lower for k in ("t-shirt", "tee", "top")):
        return [{"id": 22, "name": "T-Shirts"}, {"id": 21, "name": "Sportswear"}]
    else:
        return [{"id": 21, "name": "Sportswear"}]'''

new_func = '''def determine_categories(title: str, variations: list[dict]) -> list[dict]:
    """Auto-detects WooCommerce categories (Underwear, Caps, etc.)."""
    t_lower = title.lower()
    if any(k in t_lower for k in ("boxer", "underwear", "brief", "boxerjock", "slip", "trunks")):
        return [{"id": 26, "name": "Underwear"}]
    elif any(k in t_lower for k in ("cap", "casquette", "hat", "bonnet", "beanie", "blitzing", "armourvent", "heritage")):
        return [{"id": 27, "name": "Caps"}]

    sizes = [str(v.get("size", "")).strip() for v in variations if str(v.get("size", "")).strip()]
    is_shoe = any(re.match(r'^(3[5-9]|4[0-8])(\.5)?$', s) for s in sizes)
    if is_shoe:
        return [{"id": 19, "name": "Sneakers"}]

    if any(k in t_lower for k in ("hoodie", "fleece", "windrunner", "jacket", "veste", "sweat")):
        return [{"id": 20, "name": "Hoodies"}, {"id": 21, "name": "Sportswear"}]
    elif any(k in t_lower for k in ("t-shirt", "tee", "top")):
        return [{"id": 22, "name": "T-Shirts"}, {"id": 21, "name": "Sportswear"}]
    else:
        return [{"id": 21, "name": "Sportswear"}]'''

if old_func in code:
    code = code.replace(old_func, new_func)
    with open(sync_path, "w", encoding="utf-8") as f:
        f.write(code)
    print("Updated determine_categories in sync_manager.py successfully!")
else:
    print("Could not match old_func")
