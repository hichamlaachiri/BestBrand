import sys, os

file_path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\frontend\src\App.jsx"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Navbar tab: add SNEAKERS right after ALL RELEASES or before KIDS
old_nav = """              <li>
                <button 
                  className={selectedCategory === 'all' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('all')}
                >
                  ALL RELEASES
                </button>
              </li>"""

new_nav = """              <li>
                <button 
                  className={selectedCategory === 'all' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('all')}
                >
                  ALL RELEASES
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'sneakers' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('sneakers')}
                >
                  SNEAKERS
                </button>
              </li>"""

# 2. Heading
old_heading = """: selectedCategory === 'bags'
              ? "Men's Luxury Bags & Performance Backpacks"
              : "Men's Performance Apparel"} ({filteredProducts.length})"""

new_heading = """: selectedCategory === 'bags'
              ? "Men's Luxury Bags & Performance Backpacks"
              : selectedCategory === 'sneakers'
              ? "Men's Luxury Sneakers & Performance Footwear"
              : "Men's Performance Apparel"} ({filteredProducts.length})"""

# 3. Filter tabs: add Sneakers tab right after All Items
old_tab = """              <button 
                className={`cat-tab ${selectedCategory === 'all' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('all')}
              >
                All Items ({products.length})
              </button>"""

new_tab = """              <button 
                className={`cat-tab ${selectedCategory === 'all' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('all')}
              >
                All Items ({products.length})
              </button>
              <button 
                className={`cat-tab ${selectedCategory === 'sneakers' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('sneakers')}
              >
                Sneakers ({products.filter(p => p.categories.some(c => c.includes('sneaker'))).length})
              </button>"""

# 4. Card subtitle
old_sub = """prod.categories.some(c => c.includes('bag')) ? "Backpack & Bag" : prod.categories.some(c => c.includes('belt')) ? "Luxury Leather Belt" : prod.categories.some(c => c.includes('jacket')) ? "Performance Jacket / Vest" : prod.categories.some(c => c.includes('kid')) ? "Kids' Shoes" : prod.categories.some(c => c.includes('cap')) ? "Performance Cap" : "Sportswear\""""

new_sub = """prod.categories.some(c => c.includes('sneaker')) ? "Sneakers & Footwear" : prod.categories.some(c => c.includes('bag')) ? "Backpack & Bag" : prod.categories.some(c => c.includes('belt')) ? "Luxury Leather Belt" : prod.categories.some(c => c.includes('jacket')) ? "Performance Jacket / Vest" : prod.categories.some(c => c.includes('kid')) ? "Kids' Shoes" : prod.categories.some(c => c.includes('cap')) ? "Performance Cap" : "Sportswear\""""

replaced = 0
if old_nav in content:
    content = content.replace(old_nav, new_nav)
    replaced += 1
if old_heading in content:
    content = content.replace(old_heading, new_heading)
    replaced += 1
if old_tab in content:
    content = content.replace(old_tab, new_tab)
    replaced += 1
if old_sub in content:
    content = content.replace(old_sub, new_sub)
    replaced += 1

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print(f"Patched App.jsx for Sneakers! Replaced {replaced}/4 sections.")
