from pathlib import Path

app_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\frontend\src\App.jsx")
with open(app_path, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Fix isAccessory size stripping
old_size_logic = '''            const sizeAttr = p.attributes?.find(a => a.name.toLowerCase().includes('taille') || a.name.toLowerCase().includes('size'));
            const rawSizes = sizeAttr?.terms?.map(t => t.name) || [];
            const isAccessory = /sac|bag|duffle|backpack|casquette|cap|bonnet|chaussettes|socks|ceinture|semta|maleta/i.test(p.name) ||
                                p.categories?.some(c => /accessoire|bag|sac/i.test(c.name || ''));
            const sizes = isAccessory ? [] : rawSizes;'''

new_size_logic = '''            const sizeAttr = p.attributes?.find(a => a.name.toLowerCase().includes('taille') || a.name.toLowerCase().includes('size'));
            const rawSizes = sizeAttr?.terms?.map(t => t.name) || [];
            // Preserve real sizes (S, M, L, XL, XS, M/L) for all products including caps!
            const sizes = rawSizes.length > 0 ? rawSizes : [];'''

if old_size_logic in code:
    code = code.replace(old_size_logic, new_size_logic)
    print("Fixed size stripping in App.jsx!")
else:
    print("Could not match old_size_logic, checking...")

# 2. Fix Modal size display & remove "(Accessoire / Sac)"
old_modal_size = '''                {/* Size Selector Pills */}
                {selectedProduct.sizes && selectedProduct.sizes.length > 0 ? (
                  <>
                    <div className="size-select-label">
                      <span>SÉLECTIONNEZ VOTRE TAILLE (POINTURE / TAILLE)</span>
                      <span style={{ color: 'var(--text-secondary)', cursor: 'pointer', fontSize: '0.8rem', fontWeight: 600 }}>Guide des tailles</span>
                    </div>

                    <div className="size-pills-wrap">
                      {selectedProduct.sizes.map(s => (
                        <button
                          key={s}
                          className={`size-pill ${selectedSize === s ? 'active' : ''}`}
                          onClick={() => setSelectedSize(s)}
                        >
                          {s}
                        </button>
                      ))}
                    </div>
                  </>
                ) : (
                  <div style={{ marginBottom: '1.25rem', padding: '0.65rem 1rem', background: 'rgba(255,255,255,0.05)', borderRadius: '8px', border: '1px solid var(--border-subtle)', display: 'inline-flex', alignItems: 'center', gap: '0.5rem' }}>
                    <span style={{ fontSize: '0.88rem', fontWeight: 600, color: '#10b981' }}>✓ Taille Unique (Accessoire / Sac)</span>
                  </div>
                )}'''

new_modal_size = '''                {/* Size Selector Pills */}
                {selectedProduct.sizes && selectedProduct.sizes.length > 0 && !selectedProduct.sizes.every(s => s.toLowerCase().includes('unique')) ? (
                  <>
                    <div className="size-select-label">
                      <span>SÉLECTIONNEZ VOTRE TAILLE</span>
                      <span style={{ color: 'var(--text-secondary)', cursor: 'pointer', fontSize: '0.8rem', fontWeight: 600 }}>Guide des tailles</span>
                    </div>

                    <div className="size-pills-wrap">
                      {selectedProduct.sizes.map(s => (
                        <button
                          key={s}
                          className={`size-pill ${selectedSize === s ? 'active' : ''}`}
                          onClick={() => setSelectedSize(s)}
                        >
                          {s}
                        </button>
                      ))}
                    </div>
                  </>
                ) : (
                  <div style={{ marginBottom: '1.25rem', padding: '0.65rem 1rem', background: 'rgba(255,255,255,0.05)', borderRadius: '8px', border: '1px solid var(--border-subtle)', display: 'inline-flex', alignItems: 'center', gap: '0.5rem' }}>
                    <span style={{ fontSize: '0.88rem', fontWeight: 600, color: '#10b981' }}>✓ Taille Unique</span>
                  </div>
                )}'''

if old_modal_size in code:
    code = code.replace(old_modal_size, new_modal_size)
    print("Fixed modal size rendering in App.jsx!")
else:
    print("Could not match old_modal_size")

with open(app_path, "w", encoding="utf-8") as f:
    f.write(code)

print("App.jsx patch complete!")
