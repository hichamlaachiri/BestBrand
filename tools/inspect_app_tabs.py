with open('frontend/src/App.jsx', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if any(k in line.lower() for k in ['sneaker', 'kids-shoes', 'selectedcategory', 'cat-tab']):
        print(f"{i+1:4d}: {line.strip()}")
