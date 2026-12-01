path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\sync_manager.py"
with open(path, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
skip = False
for i, line in enumerate(lines):
    if skip:
        skip = False
        continue
    if line.strip() == 'log(f"' and i + 1 < len(lines):
        next_line = lines[i+1].lstrip()
        new_lines.append(f'            log("{next_line}')
        skip = True
    else:
        new_lines.append(line)

with open(path, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print("Fixed unclosed strings!")
