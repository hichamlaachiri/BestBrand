import sys, os

file_path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\@CAISSE_ERRORS.txt"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# Update articles 4, 5, 6 with exact Caisse Article Codes
content = content.replace("4. Article Code : AR0000078\n   - Reference      : 2031E192 S", "4. Article Code : AR0000792\n   - Reference      : 2031E192 S")
content = content.replace("5. Article Code : AR0001099\n   - Reference      : GW8747  42", "5. Article Code : AR0001450\n   - Reference      : GW8747  42")
content = content.replace("6. Article Code : AR0000287\n   - Reference      : 354401125 44.5", "6. Article Code : AR0001138\n   - Reference      : 354401125 44.5")

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("Updated @CAISSE_ERRORS.txt with exact Caisse codes!")
