import sys, os

file_path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\frontend\src\App.jsx"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Navbar tab
old_nav = """                <button 
                  className={selectedCategory === 'belts' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('belts')}
                >
                  BELTS
                </button>
              </li>
            </ul>"""

new_nav = """                <button 
                  className={selectedCategory === 'belts' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('belts')}
                >
                  BELTS
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'bags' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('bags')}
                >
                  BAGS
                </button>
              </li>
            </ul>"""

# 2. Heading
old_heading = """: selectedCategory === 'belts'
              ? "Men's Luxury Leather Belts & Accessories"
              : "Men's Performance Apparel"} ({filteredProducts.length})"""

new_heading = """: selectedCategory === 'belts'
              ? "Men's Luxury Leather Belts & Accessories"
              : selectedCategory === 'bags'
              ? "Men's Luxury Bags & Performance Backpacks"
              : "Men's Performance Apparel"} ({filteredProducts.length})"""

# 3. Filter tabs
old_tab = """              <button 
                className={`cat-tab ${selectedCategory === 'belts' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('belts')}
              >
                Belts ({products.filter(p => p.categories.some(c => c.includes('belt'))).length})
              </button>
            </div>"""

new_tab = """              <button 
                className={`cat-tab ${selectedCategory === 'belts' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('belts')}
              >
                Belts ({products.filter(p => p.categories.some(c => c.includes('belt'))).length})
              </button>
              <button 
                className={`cat-tab ${selectedCategory === 'bags' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('bags')}
              >
                Bags ({products.filter(p => p.categories.some(c => c.includes('bag'))).length})
              </button>
            </div>"""

# 4. Card subtitle
old_sub = """prod.categories.some(c => c.includes('belt')) ? "Luxury Leather Belt" : prod.categories.some(c => c.includes('jacket')) ? "Performance Jacket / Vest" : prod.categories.some(c => c.includes('kid')) ? "Kids' Shoes" : prod.categories.some(c => c.includes('cap')) ? "Performance Cap" : "Sportswear\""""
new_sub = """prod.categories.some(c => c.includes('bag')) ? "Backpack & Bag" : prod.categories.some(c => c.includes('belt')) ? "Luxury Leather Belt" : prod.categories.some(c => c.includes('jacket')) ? "Performance Jacket / Vest" : prod.categories.some(c => c.includes('kid')) ? "Kids' Shoes" : prod.categories.some(c => c.includes('cap')) ? "Performance Cap" : "Sportswear\""""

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

print(f"Patched App.jsx successfully! Replaced {replaced}/4 sections.")
