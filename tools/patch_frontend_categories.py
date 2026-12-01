from pathlib import Path

# 1. Update frontend/src/App.jsx
app_jsx_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\frontend\src\App.jsx")
with open(app_jsx_path, "r", encoding="utf-8") as f:
    code = f.read()

# Update Nav links
old_nav = """            <ul className="nav-links">
              <li>
                <button 
                  className={selectedCategory === 'all' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('all')}
                >
                  ALL RELEASES
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'hoodies' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('hoodies')}
                >
                  HOODIES & TECH FLEECE
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'sneakers' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('sneakers')}
                >
                  SNEAKERS
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'sportswear' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('sportswear')}
                >
                  SPORTSWEAR
                </button>
              </li>
            </ul>"""

new_nav = """            <ul className="nav-links">
              <li>
                <button 
                  className={selectedCategory === 'all' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('all')}
                >
                  ALL RELEASES
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'underwear' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('underwear')}
                >
                  UNDERWEAR
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'caps' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('caps')}
                >
                  CAPS
                </button>
              </li>
            </ul>"""

if old_nav in code:
    code = code.replace(old_nav, new_nav)
    print("Updated nav-links to ALL RELEASES | UNDERWEAR | CAPS")
else:
    print("Could not match old_nav")

# Update Filter Bar tabs
old_tabs = """            <div className="category-tabs">
              <button 
                className={`cat-tab ${selectedCategory === 'all' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('all')}
              >
                All Items ({products.length})
              </button>
              <button 
                className={`cat-tab ${selectedCategory === 'sneakers' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('sneakers')}
              >
                Sneakers
              </button>
              <button 
                className={`cat-tab ${selectedCategory === 'hoodies' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('hoodies')}
              >
                Hoodies & Windrunners
              </button>
              <button 
                className={`cat-tab ${selectedCategory === 'sportswear' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('sportswear')}
              >
                Sportswear
              </button>
            </div>"""

new_tabs = """            <div className="category-tabs">
              <button 
                className={`cat-tab ${selectedCategory === 'all' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('all')}
              >
                All Items ({products.length})
              </button>
              <button 
                className={`cat-tab ${selectedCategory === 'underwear' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('underwear')}
              >
                Underwear ({products.filter(p => p.categories.some(c => c.includes('underwear'))).length})
              </button>
              <button 
                className={`cat-tab ${selectedCategory === 'caps' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('caps')}
              >
                Caps ({products.filter(p => p.categories.some(c => c.includes('cap') || c.includes('casquette'))).length})
              </button>
            </div>"""

if old_tabs in code:
    code = code.replace(old_tabs, new_tabs)
    print("Updated category-tabs to All Items | Underwear | Caps")
else:
    print("Could not match old_tabs")

# Update Catalog Heading
old_heading = """          <h2 className="catalog-heading">
            {selectedCategory === 'sneakers' 
              ? "Men's Shoes & Sneakers" 
              : selectedCategory === 'hoodies' 
              ? "Hoodies & Windrunners" 
              : selectedCategory === 'sportswear' 
              ? "Men's Sportswear Collection" 
              : "Men's Shoes & Sportswear"} ({filteredProducts.length})
          </h2>"""

new_heading = """          <h2 className="catalog-heading">
            {selectedCategory === 'underwear' 
              ? "Men's Underwear & Boxers" 
              : selectedCategory === 'caps' 
              ? "Men's Performance Caps & Hats" 
              : "Men's Performance Apparel"} ({filteredProducts.length})
          </h2>"""

if old_heading in code:
    code = code.replace(old_heading, new_heading)
    print("Updated catalog heading")
else:
    print("Could not match old_heading")

# Update Hero CTA
old_hero_cta = """              <button className="btn-primary" onClick={() => setSelectedCategory('hoodies')}>
                DÉCOUVRIR TECH FLEECE <ArrowRight size={18} />
              </button>"""

new_hero_cta = """              <button className="btn-primary" onClick={() => setSelectedCategory('underwear')}>
                DÉCOUVRIR UNDERWEAR <ArrowRight size={18} />
              </button>"""

if old_hero_cta in code:
    code = code.replace(old_hero_cta, new_hero_cta)
    print("Updated hero CTA button")

with open(app_jsx_path, "w", encoding="utf-8") as f:
    f.write(code)

print("App.jsx fully updated!")
