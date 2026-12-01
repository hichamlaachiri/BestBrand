path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\sync_manager.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace('log(f"\\n\\n🔄 Local Sync Agent: Processing', 'log(f"🔄 Local Sync Agent: Processing')
text = text.replace('log(f"\\n\\n⚡ [REAL-TIME', 'log(f"⚡ [REAL-TIME')
text = text.replace('log(f"\n🔄 Local Sync Agent: Processing', 'log(f"🔄 Local Sync Agent: Processing')
text = text.replace('log(f"\n⚡ [REAL-TIME', 'log(f"⚡ [REAL-TIME')

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Fixed broken newlines in sync_manager.py")
