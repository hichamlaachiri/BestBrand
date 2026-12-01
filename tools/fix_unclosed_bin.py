path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\sync_manager.py"
with open(path, "rb") as f:
    bdata = f.read()

# Replace any multi-line broken log strings
bdata = bdata.replace(b'log(f"\xe2\x9c\x85 Synchronisation temps-r\xc3\xa9el termin\xc3\xa9e avec succ\xc3\xa8s.\n")', b'log("\xe2\x9c\x85 Synchronisation temps-r\xc3\xa9el termin\xc3\xa9e avec succ\xc3\xa8s.")')
bdata = bdata.replace(b'log(f"\xe2\x9c\x85 Synchronisation temps-r\xc3\xa9el termin\xc3\xa9e avec succ\xc3\xa8s.\r\n")', b'log("\xe2\x9c\x85 Synchronisation temps-r\xc3\xa9el termin\xc3\xa9e avec succ\xc3\xa8s.")')

with open(path, "wb") as f:
    f.write(bdata)

print("Binary replace completed!")
