import re

app_path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\frontend\src\App.jsx"

with open(app_path, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Update FAMILIES_19 with wcCatId
old_fam = """export const FAMILIES_19 = [
  { id: 'sneakers', label: 'Sneakers (Sperdina)', gestFamily: '08_SPERDINA', keywords: ['sneaker', 'sperdina', 'chaussure', 'basket'] },
  { id: 't-shirts', label: 'T-Shirts (Tshrt)', gestFamily: '11_TSHRT', keywords: ['t-shirt', 'tshirt', 'tshrt', 'polo', 'tee'] },
  { id: 'hoodies', label: 'Hoodies (Capotcha)', gestFamily: '02_CAPOTCHA', keywords: ['hoodie', 'capotcha', 'capuche', 'sweat'] },
  { id: 'jackets', label: 'Jackets (Kassadora)', gestFamily: '09_KASSADORA', keywords: ['jacket', 'kassadora', 'veste', 'doudoune', 'manteau', 'puffer', 'bomber'] },
  { id: 'vests', label: 'Vests & Gilets (Jely)', gestFamily: '10_JELY', keywords: ['vest', 'gilet', 'jely'] },
  { id: 'pants', label: 'Pants (Pantalon)', gestFamily: '03_PANTALON', keywords: ['pant', 'pantalon', 'jogging', 'cargo', 'bas'] },
  { id: 'chanclas', label: 'Chanclas & Slides', gestFamily: '14_CHANCLAS', keywords: ['chancla', 'slide', 'claquette', 'sandal', 'mule'] },
  { id: 'caps', label: 'Caps & Tarbouch', gestFamily: '07_TARBOCH', keywords: ['cap', 'tarbouch', 'casquette', 'bonnet', 'chapeau', 'hat'] },
  { id: 'bags', label: 'Bags & Sacs (Sack)', gestFamily: '04_SACK', keywords: ['bag', 'sack', 'sac', 'backpack', 'sacoche', 'pochette'] },
  { id: 'tracksuits', label: 'Tracksuits (Chandal)', gestFamily: '01_CHANDAL COMPLI', keywords: ['tracksuit', 'chandal', 'sportswear', 'survetement', 'ensemble'] },
  { id: 'underwear', label: 'Underwear (Onos)', gestFamily: '13_ONOS', keywords: ['underwear', 'onos', 'boxer', 'slip', 'caleçon'] },
  { id: 'shorts', label: 'Shorts & Bermudas (Chort)', gestFamily: '17_CHORT', keywords: ['short', 'chort', 'bermuda'] },
  { id: 'summer-sets', label: 'Summer Sets (Onsmbl Sayfi)', gestFamily: '16_ONSMBL SAYFI', keywords: ['summer-set', 'sayfi', 'ensemble ete', 'summer set', 'onsmbl'] },
  { id: 'socks', label: 'Socks & Chaussettes (T9achar)', gestFamily: '06_T9ACHAR', keywords: ['sock', 't9achar', 'chaussette'] },
  { id: 'suitcases', label: 'Suitcases & Valises (Maleta)', gestFamily: '05_MALETA', keywords: ['suitcase', 'maleta', 'valise'] },
  { id: 'belts', label: 'Belts & Ceintures (Semta)', gestFamily: '19_SEMTA', keywords: ['belt', 'semta', 'ceinture'] },
  { id: 'kids-shoes', label: 'Kids Shoes (Sp Kids)', gestFamily: '18_SP KIDS', keywords: ['kids', 'sp kids', 'enfant', 'kid'] },
  { id: 'watches', label: 'Watches & Montres (Maganat)', gestFamily: '15_MAGANAT', keywords: ['watch', 'maganat', 'montre'] },
  { id: 'perfumes', label: 'Perfumes & Parfums', gestFamily: '12_PARFUM', keywords: ['perfume', 'parfum', 'fragrance'] }
];"""

new_fam = """export const FAMILIES_19 = [
  { id: 'sneakers', label: 'Sneakers (Sperdina)', gestFamily: '08_SPERDINA', wcCatId: 19, keywords: ['sneaker', 'sperdina', 'chaussure', 'basket'] },
  { id: 't-shirts', label: 'T-Shirts (Tshrt)', gestFamily: '11_TSHRT', wcCatId: 22, keywords: ['t-shirt', 'tshirt', 'tshrt', 'polo', 'tee'] },
  { id: 'hoodies', label: 'Hoodies (Capotcha)', gestFamily: '02_CAPOTCHA', wcCatId: 20, keywords: ['hoodie', 'capotcha', 'capuche', 'sweat'] },
  { id: 'jackets', label: 'Jackets (Kassadora)', gestFamily: '09_KASSADORA', wcCatId: 29, keywords: ['jacket', 'kassadora', 'veste', 'doudoune', 'manteau', 'puffer', 'bomber'] },
  { id: 'vests', label: 'Vests & Gilets (Jely)', gestFamily: '10_JELY', wcCatId: 32, keywords: ['vest', 'gilet', 'jely'] },
  { id: 'pants', label: 'Pants (Pantalon)', gestFamily: '03_PANTALON', wcCatId: 33, keywords: ['pant', 'pantalon', 'jogging', 'cargo', 'bas'] },
  { id: 'chanclas', label: 'Chanclas & Slides', gestFamily: '14_CHANCLAS', wcCatId: 34, keywords: ['chancla', 'slide', 'claquette', 'sandal', 'mule'] },
  { id: 'caps', label: 'Caps & Tarbouch', gestFamily: '07_TARBOCH', wcCatId: 27, keywords: ['cap', 'tarbouch', 'casquette', 'bonnet', 'chapeau', 'hat'] },
  { id: 'bags', label: 'Bags & Sacs (Sack)', gestFamily: '04_SACK', wcCatId: 31, keywords: ['bag', 'sack', 'sac', 'backpack', 'sacoche', 'pochette'] },
  { id: 'tracksuits', label: 'Tracksuits (Chandal)', gestFamily: '01_CHANDAL COMPLI', wcCatId: 21, keywords: ['tracksuit', 'chandal', 'sportswear', 'survetement', 'ensemble'] },
  { id: 'underwear', label: 'Underwear (Onos)', gestFamily: '13_ONOS', wcCatId: 26, keywords: ['underwear', 'onos', 'boxer', 'slip', 'caleçon'] },
  { id: 'shorts', label: 'Shorts & Bermudas (Chort)', gestFamily: '17_CHORT', wcCatId: 33, keywords: ['short', 'chort', 'bermuda'] },
  { id: 'summer-sets', label: 'Summer Sets (Onsmbl Sayfi)', gestFamily: '16_ONSMBL SAYFI', wcCatId: 21, keywords: ['summer-set', 'sayfi', 'ensemble ete', 'summer set', 'onsmbl'] },
  { id: 'socks', label: 'Socks & Chaussettes (T9achar)', gestFamily: '06_T9ACHAR', wcCatId: 19, keywords: ['sock', 't9achar', 'chaussette'] },
  { id: 'suitcases', label: 'Suitcases & Valises (Maleta)', gestFamily: '05_MALETA', wcCatId: 31, keywords: ['suitcase', 'maleta', 'valise'] },
  { id: 'belts', label: 'Belts & Ceintures (Semta)', gestFamily: '19_SEMTA', wcCatId: 30, keywords: ['belt', 'semta', 'ceinture'] },
  { id: 'kids-shoes', label: 'Kids Shoes (Sp Kids)', gestFamily: '18_SP KIDS', wcCatId: 28, keywords: ['kids', 'sp kids', 'enfant', 'kid'] },
  { id: 'watches', label: 'Watches & Montres (Maganat)', gestFamily: '15_MAGANAT', wcCatId: 15, keywords: ['watch', 'maganat', 'montre'] },
  { id: 'perfumes', label: 'Perfumes & Parfums', gestFamily: '12_PARFUM', wcCatId: 15, keywords: ['perfume', 'parfum', 'fragrance'] }
];"""

assert old_fam in code, "Could not find old_fam"
code = code.replace(old_fam, new_fam)

# 2. Add New Model State
state_anchor = "  const [showAdminPinModal, setShowAdminPinModal] = useState(false);\n  const [adminPinInput, setAdminPinInput] = useState('');"

add_model_state = """  const [showAdminPinModal, setShowAdminPinModal] = useState(false);
  const [adminPinInput, setAdminPinInput] = useState('');
  
  // Add New Model State (Admin Feature)
  const [showAddModelModal, setShowAddModelModal] = useState(false);
  const [newModelCategory, setNewModelCategory] = useState('sneakers');
  const [newModelSku, setNewModelSku] = useState('');
  const [newModelName, setNewModelName] = useState('');
  const [newModelPrice, setNewModelPrice] = useState('');
  const [newModelSizes, setNewModelSizes] = useState(['40', '41', '42', '43', '44']);
  const [newModelCustomSize, setNewModelCustomSize] = useState('');
  const [newModelImageUrl, setNewModelImageUrl] = useState('');
  const [newModelImageFile, setNewModelImageFile] = useState(null);
  const [newModelImagePreview, setNewModelImagePreview] = useState('');
  const [newModelStatus, setNewModelStatus] = useState('publish');
  const [isCreatingModel, setIsCreatingModel] = useState(false);

  const SNEAKER_PRESETS = ['38', '38.5', '39', '40', '40.5', '41', '42', '42.5', '43', '44', '44.5', '45', '46'];
  const APPAREL_PRESETS = ['XS', 'S', 'M', 'L', 'XL', '2XL', '3XL', 'TU'];

  const handleOpenAddModel = (category) => {
    const catId = category && category !== 'all' ? category : 'sneakers';
    setNewModelCategory(catId);
    setNewModelSku('');
    setNewModelName('');
    setNewModelPrice('');
    if (catId === 'sneakers' || catId === 'kids-shoes' || catId === 'chanclas') {
      setNewModelSizes(['40', '41', '42', '43', '44']);
    } else if (catId === 'bags' || catId === 'suitcases' || catId === 'caps' || catId === 'watches' || catId === 'perfumes') {
      setNewModelSizes(['TU']);
    } else {
      setNewModelSizes(['S', 'M', 'L', 'XL']);
    }
    setNewModelImageUrl('');
    setNewModelImageFile(null);
    setNewModelImagePreview('');
    setNewModelStatus('publish');
    setShowAddModelModal(true);
  };

  const handleCategoryChangeForNewModel = (catId) => {
    setNewModelCategory(catId);
    if (catId === 'sneakers' || catId === 'kids-shoes' || catId === 'chanclas') {
      setNewModelSizes(['40', '41', '42', '43', '44']);
    } else if (catId === 'bags' || catId === 'suitcases' || catId === 'caps' || catId === 'watches' || catId === 'perfumes') {
      setNewModelSizes(['TU']);
    } else {
      setNewModelSizes(['S', 'M', 'L', 'XL']);
    }
  };

  const toggleSizeSelection = (size) => {
    setNewModelSizes(prev => 
      prev.includes(size) ? prev.filter(s => s !== size) : [...prev, size]
    );
  };

  const handleAddCustomSize = () => {
    const s = newModelCustomSize.trim().toUpperCase();
    if (s && !newModelSizes.includes(s)) {
      setNewModelSizes(prev => [...prev, s]);
      setNewModelCustomSize('');
    }
  };

  const handleCreateNewModelSubmit = async (e) => {
    e.preventDefault();
    if (!newModelSku.trim()) {
      alert('Veuillez entrer le SKU / Modèle Parent (ex: FD4290-001).');
      return;
    }
    if (!newModelName.trim()) {
      alert('Veuillez entrer le Nom / Titre du modèle.');
      return;
    }
    setIsCreatingModel(true);
    try {
      let mediaId = null;
      if (newModelImageFile) {
        const fd = new FormData();
        fd.append('file', newModelImageFile);
        const upRes = await fetch('/api/qa/upload_media_only', {
          method: 'POST',
          body: fd
        });
        if (upRes.ok) {
          const upData = await upRes.json();
          mediaId = upData.media_id;
        }
      }

      const famObj = FAMILIES_19.find(f => f.id === newModelCategory) || FAMILIES_19[0];
      const createRes = await fetch('/api/qa/create_model', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: newModelName.trim(),
          sku: newModelSku.trim().toUpperCase(),
          category_id: famObj.wcCatId || 19,
          price: parseFloat(newModelPrice) || 0,
          sizes: newModelSizes,
          image_url: newModelImageUrl.trim() || null,
          media_id: mediaId,
          status: newModelStatus
        })
      });

      if (!createRes.ok) {
        const errData = await createRes.json();
        throw new Error(errData.detail || 'Erreur lors de la création du modèle.');
      }

      const result = await createRes.json();
      const createdWc = result.product;

      const newProdFormatted = {
        id: createdWc.id,
        name: createdWc.name,
        sku: createdWc.sku || newModelSku.trim().toUpperCase(),
        price: (parseFloat(createdWc.price || createdWc.regular_price || newModelPrice) || 0).toFixed(2),
        categories: (createdWc.categories || [{ name: famObj.label }]).map(c => (c.name || '').toLowerCase()),
        images: (createdWc.images || []).map(img => img.src).filter(Boolean),
        sizes: newModelSizes,
        status: createdWc.status || newModelStatus,
        all_skus: [newModelSku.trim().toUpperCase()],
        barcodes: []
      };

      if (newProdFormatted.images.length === 0 && newModelImagePreview) {
        newProdFormatted.images = [newModelImagePreview];
      }

      setProducts(prev => [newProdFormatted, ...prev]);
      setToast(`✅ Modèle "${newModelName.trim()}" créé avec succès dans ${famObj.label} !`);
      setShowAddModelModal(false);
      setSelectedCategory(newModelCategory);

      if (qaMode) {
        setSelectedProduct(newProdFormatted);
        setQaDrawerOpen(true);
      }
    } catch (err) {
      alert(`Erreur: ${err.message}`);
    } finally {
      setIsCreatingModel(false);
    }
  };"""

assert state_anchor in code, "Could not find state_anchor"
code = code.replace(state_anchor, add_model_state)

# 3. Add button in Admin Navbar
old_nav_admin = """                <button 
                  className="anomalies-btn"
                  onClick={() => setShowAnomaliesModal(true)}
                  title="Rapport Anomalies Caisse (@CAISSE_ERRORS.txt)"
                >
                  <AlertTriangle size={16} color="#f59e0b" />
                  <span className="anomalies-btn-label">Anomalies</span>
                  {anomalies.length > 0 && <span className="anomalies-count-badge">{anomalies.length}</span>}
                </button>"""

new_nav_admin = """                <button 
                  className="btn-add-model"
                  onClick={() => handleOpenAddModel(selectedCategory)}
                  title="Ajouter un nouveau modèle manuellement"
                  style={{ padding: '0.45rem 1rem', fontSize: '0.8rem' }}
                >
                  <Plus size={15} />
                  <span>+ Nouveau Modèle</span>
                </button>

                <button 
                  className="anomalies-btn"
                  onClick={() => setShowAnomaliesModal(true)}
                  title="Rapport Anomalies Caisse (@CAISSE_ERRORS.txt)"
                >
                  <AlertTriangle size={16} color="#f59e0b" />
                  <span className="anomalies-btn-label">Anomalies</span>
                  {anomalies.length > 0 && <span className="anomalies-count-badge">{anomalies.length}</span>}
                </button>"""

assert old_nav_admin in code, "Could not find old_nav_admin"
code = code.replace(old_nav_admin, new_nav_admin)

# 4. Add button in Category Header
old_cat_header = """        {/* Category Header & Filter Bar */}
        <div className="catalog-header-wrap">
          <h2 className="catalog-heading">
            {selectedCategory === 'all'
              ? "All Collections & Drops"
              : (() => {
                  const fam = FAMILIES_19.find(f => f.id === selectedCategory);
                  return fam ? `Men's ${fam.label}` : "Men's Performance Apparel";
                })()} ({filteredProducts.length})
          </h2>"""

new_cat_header = """        {/* Category Header & Filter Bar */}
        <div className="catalog-header-wrap">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
            <h2 className="catalog-heading" style={{ margin: 0 }}>
              {selectedCategory === 'all'
                ? "All Collections & Drops"
                : (() => {
                    const fam = FAMILIES_19.find(f => f.id === selectedCategory);
                    return fam ? `Men's ${fam.label}` : "Men's Performance Apparel";
                  })()} ({filteredProducts.length})
            </h2>

            {isAdmin && (
              <button 
                className="btn-add-model"
                onClick={() => handleOpenAddModel(selectedCategory)}
                title={`Ajouter un nouveau modèle dans ${selectedCategory === 'all' ? 'le catalogue' : (FAMILIES_19.find(f => f.id === selectedCategory)?.label || '')}`}
              >
                <Plus size={17} />
                <span>+ Ajouter Nouveau Modèle {selectedCategory !== 'all' ? `(${FAMILIES_19.find(f => f.id === selectedCategory)?.label?.split(' ')[0] || ''})` : ''}</span>
              </button>
            )}
          </div>"""

assert old_cat_header in code, "Could not find old_cat_header"
code = code.replace(old_cat_header, new_cat_header)

# 5. Add Modal before closing tag of App
modal_code = """      {/* Modal Ajouter Nouveau Modèle Manuellement */}
      {showAddModelModal && (
        <div className="modal-overlay animate-fade-in" style={{ zIndex: 999998 }} onClick={() => setShowAddModelModal(false)}>
          <div className="add-model-card animate-scale-up" onClick={e => e.stopPropagation()}>
            <div className="add-model-header">
              <div>
                <h3 className="add-model-title">
                  <Sparkles size={20} color="#3b82f6" />
                  Ajouter un Nouveau Modèle
                </h3>
                <p className="add-model-subtitle">
                  Enregistrement manuel direct dans la caisse & le catalogue WooCommerce.
                </p>
              </div>
              <button className="modal-close-btn" onClick={() => setShowAddModelModal(false)}>
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleCreateNewModelSubmit}>
              <div className="add-model-grid">
                {/* Catégorie / Famille */}
                <div className="form-group-full">
                  <label className="add-model-label">1. Famille / Catégorie</label>
                  <select 
                    className="add-model-select"
                    value={newModelCategory}
                    onChange={e => handleCategoryChangeForNewModel(e.target.value)}
                  >
                    {FAMILIES_19.map(f => (
                      <option key={f.id} value={f.id}>
                        {f.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* SKU Parent */}
                <div>
                  <label className="add-model-label">2. Modèle Parent (SKU) *</label>
                  <input 
                    type="text"
                    required
                    placeholder="Ex: FD4290-001, 1364190..."
                    className="add-model-input"
                    value={newModelSku}
                    onChange={e => setNewModelSku(e.target.value)}
                  />
                </div>

                {/* Prix de Vente (MAD) */}
                <div>
                  <label className="add-model-label">3. Prix Caisse / Vente (MAD)</label>
                  <input 
                    type="number"
                    step="10"
                    placeholder="Ex: 1200"
                    className="add-model-input"
                    value={newModelPrice}
                    onChange={e => setNewModelPrice(e.target.value)}
                  />
                </div>

                {/* Nom / Titre du Modèle */}
                <div className="form-group-full">
                  <label className="add-model-label">4. Titre / Désignation Commerciale *</label>
                  <input 
                    type="text"
                    required
                    placeholder="Ex: Nike Air Max Plus Drift Phantom Black"
                    className="add-model-input"
                    value={newModelName}
                    onChange={e => setNewModelName(e.target.value)}
                  />
                </div>

                {/* Tailles / Pointures */}
                <div className="form-group-full">
                  <label className="add-model-label">5. Pointures / Tailles Disponibles</label>
                  <div className="size-chips-wrap">
                    {(newModelCategory === 'sneakers' || newModelCategory === 'chanclas' || newModelCategory === 'kids-shoes' ? SNEAKER_PRESETS : APPAREL_PRESETS).map(sz => {
                      const isSel = newModelSizes.includes(sz);
                      return (
                        <button
                          key={sz}
                          type="button"
                          className={`size-chip ${isSel ? 'selected' : ''}`}
                          onClick={() => toggleSizeSelection(sz)}
                        >
                          {sz} {isSel && '✓'}
                        </button>
                      );
                    })}
                  </div>
                  
                  {/* Custom Size Input */}
                  <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.6rem' }}>
                    <input 
                      type="text"
                      placeholder="Autre taille (ex: 47, 4XL, 14Y)..."
                      className="add-model-input"
                      style={{ padding: '0.45rem 0.75rem', fontSize: '0.85rem' }}
                      value={newModelCustomSize}
                      onChange={e => setNewModelCustomSize(e.target.value)}
                      onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); handleAddCustomSize(); } }}
                    />
                    <button 
                      type="button" 
                      onClick={handleAddCustomSize}
                      style={{
                        background: '#334155',
                        border: 'none',
                        color: '#fff',
                        borderRadius: '0.5rem',
                        padding: '0.45rem 0.85rem',
                        fontWeight: '700',
                        fontSize: '0.85rem',
                        cursor: 'pointer'
                      }}
                    >
                      + Ajouter
                    </button>
                  </div>
                </div>

                {/* Photo Option A: Upload File */}
                <div>
                  <label className="add-model-label">6. Photo (Upload Fichier)</label>
                  <input 
                    type="file"
                    accept="image/*"
                    className="add-model-input"
                    style={{ padding: '0.45rem', fontSize: '0.85rem' }}
                    onChange={e => {
                      const file = e.target.files?.[0];
                      if (file) {
                        setNewModelImageFile(file);
                        setNewModelImagePreview(URL.createObjectURL(file));
                      }
                    }}
                  />
                </div>

                {/* Photo Option B: Image URL */}
                <div>
                  <label className="add-model-label">OU Coller URL Image</label>
                  <input 
                    type="url"
                    placeholder="https://images.nike.com/..."
                    className="add-model-input"
                    value={newModelImageUrl}
                    onChange={e => {
                      setNewModelImageUrl(e.target.value);
                      if (e.target.value && !newModelImageFile) {
                        setNewModelImagePreview(e.target.value);
                      }
                    }}
                  />
                </div>

                {/* Image Preview if available */}
                {newModelImagePreview && (
                  <div className="form-group-full" style={{ textAlign: 'center', marginTop: '0.5rem' }}>
                    <div style={{ width: 120, height: 120, margin: '0 auto', border: '2px solid #3b82f6', borderRadius: '0.75rem', overflow: 'hidden', background: '#0f172a' }}>
                      <img src={newModelImagePreview} alt="Aperçu" style={{ width: '100%', height: '100%', objectFit: 'contain' }} />
                    </div>
                    <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>Aperçu de la photo</span>
                  </div>
                )}

                {/* Statut Initial */}
                <div className="form-group-full">
                  <label className="add-model-label">7. Statut du Produit</label>
                  <div style={{ display: 'flex', gap: '1rem' }}>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.9rem', cursor: 'pointer' }}>
                      <input 
                        type="radio" 
                        name="modelStatus" 
                        value="publish" 
                        checked={newModelStatus === 'publish'} 
                        onChange={() => setNewModelStatus('publish')} 
                      />
                      <span style={{ color: '#10b981', fontWeight: 600 }}>🟢 Publié directement (En Ligne)</span>
                    </label>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.9rem', cursor: 'pointer' }}>
                      <input 
                        type="radio" 
                        name="modelStatus" 
                        value="draft" 
                        checked={newModelStatus === 'draft'} 
                        onChange={() => setNewModelStatus('draft')} 
                      />
                      <span style={{ color: '#f59e0b', fontWeight: 600 }}>🟡 Brouillon (Draft - Masqué)</span>
                    </label>
                  </div>
                </div>
              </div>

              <div className="add-model-footer">
                <button 
                  type="button" 
                  className="btn-model-cancel" 
                  onClick={() => setShowAddModelModal(false)}
                >
                  Annuler
                </button>
                <button 
                  type="submit" 
                  className="btn-model-submit"
                  disabled={isCreatingModel}
                >
                  {isCreatingModel ? (
                    <>Création en cours...</>
                  ) : (
                    <>
                      <Plus size={16} />
                      Créer le Modèle 🚀
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}"""

target_end = "    </div>\n  );\n}"
assert target_end in code, "Could not find target_end"
code = code.replace(target_end, modal_code)

with open(app_path, "w", encoding="utf-8") as f:
    f.write(code)

print("App.jsx updated with Add New Model feature successfully!")

