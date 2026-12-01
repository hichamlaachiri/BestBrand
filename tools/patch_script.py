import os
from pathlib import Path

# 1. Update config.py
config_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\config.py")
with open(config_path, "r", encoding="utf-8") as f:
    config_code = f.read()

old_config_pattern = '''elif (BASE_DIR.parent / "SMART gestcaisse" / "SMARTBASE-2026").exists():
    APP_DIR = BASE_DIR.parent / "SMART gestcaisse"
elif (Path(r"C:\\SMART gestcaisse") / "SMARTBASE-2026").exists():
    APP_DIR = Path(r"C:\\SMART gestcaisse")'''

new_config_pattern = '''elif (Path(r"C:\\SMART gestcaisse") / "SMARTBASE-2026").exists():
    APP_DIR = Path(r"C:\\SMART gestcaisse")
elif (BASE_DIR.parent / "SMART gestcaisse" / "SMARTBASE-2026").exists():
    APP_DIR = BASE_DIR.parent / "SMART gestcaisse"'''

if old_config_pattern in config_code:
    config_code = config_code.replace(old_config_pattern, new_config_pattern)
    with open(config_path, "w", encoding="utf-8") as f:
        f.write(config_code)
    print("Updated config.py successfully!")
else:
    print("config.py pattern already updated or not found.")

# 2. Update local_reader.py to skip deleted records
local_reader_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\local_reader.py")
with open(local_reader_path, "r", encoding="utf-8") as f:
    reader_code = f.read()

old_reader_pattern = '''        for idx in matches:
            code_art = data[idx:idx+9].decode('latin1', 'ignore').strip()'''

new_reader_pattern = '''        for idx in matches:
            # GestCaisse HyperFileSQL tombstone: 8-byte pointer before code is 0xFF when deleted
            if data[idx-8:idx] == b'\\xff\\xff\\xff\\xff\\xff\\xff\\xff\\xff':
                continue
            code_art = data[idx:idx+9].decode('latin1', 'ignore').strip()'''

if old_reader_pattern in reader_code:
    reader_code = reader_code.replace(old_reader_pattern, new_reader_pattern)
    with open(local_reader_path, "w", encoding="utf-8") as f:
        f.write(reader_code)
    print("Updated local_reader.py successfully!")
else:
    print("local_reader.py pattern already updated or not found.")
