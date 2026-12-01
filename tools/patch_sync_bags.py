import sys, os

file_path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\sync_manager.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

target = """    elif any(k in t_lower for k in ("belt", "ceinture", "semta")):
        return [{"id": 30, "name": "Belts"}]"""

replacement = """    elif any(k in t_lower for k in ("belt", "ceinture", "semta")):
        return [{"id": 30, "name": "Belts"}]
    elif any(k in t_lower for k in ("bag", "sac", "backpack", "crossbody", "duffle", "waistpack", "tote", "camera bag", "sling", "sack")):
        return [{"id": 31, "name": "Bags"}]"""

if target in content:
    content = content.replace(target, replacement)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
    print("Patched sync_manager.py successfully!")
else:
    print("Target not found in sync_manager.py")
