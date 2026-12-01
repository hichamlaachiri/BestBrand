import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { 
  ShoppingBag, 
  Search, 
  X, 
  Plus, 
  Minus, 
  ArrowRight, 
  CheckCircle2, 
  RotateCcw, 
  ShieldCheck, 
  Layers,
  MessageCircle,
  Truck,
  Phone,
  MapPin,
  User,
  ArrowLeft,
  Menu,
  AlertTriangle,
  FileText,
  Trash2,
  Edit3,
  Lock,
  Unlock,
  Save,
  Star,
  Sparkles,
  ImagePlus,
  Check,
  RefreshCw,
  UploadCloud,
  Wand2,
  Crop,
  Clipboard,
  Sun,
  Moon,
  Maximize2,
  ChevronLeft,
  ChevronRight,
  Barcode,
  Camera,
  Images,
  Link2,
  GitMerge,
  Heart
} from 'lucide-react';
import './App.css';
import HeroSlider from './HeroSlider';

const REMOTE_STORE_API_URL = 'https://ghostwhite-chamois-737385.hostingersite.com/wp-json/wc/store/v1/products';
const STORE_API_URL = (typeof window !== 'undefined' && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1' || window.location.hostname.endsWith('.trycloudflare.com')))
  ? '/wp-json/wc/store/v1/products'
  : REMOTE_STORE_API_URL;
const WHATSAPP_PHONE = '212690642481'; // Store WhatsApp number (0690642481)

// 19 Official Families Configuration (Pure English Labels)
export const FAMILIES_19 = [
  { id: 'sneakers', label: 'Sneakers', gestFamily: '08_SPERDINA', wcCatId: 19, keywords: ['sneaker', 'sperdina', 'chaussure', 'basket'] },
  { id: 't-shirts', label: 'T-Shirts', gestFamily: '11_TSHRT', wcCatId: 22, keywords: ['t-shirt', 'tshirt', 'tshrt', 'polo', 'tee'] },
  { id: 'hoodies', label: 'Hoodies', gestFamily: '02_CAPOTCHA', wcCatId: 20, keywords: ['hoodie', 'capotcha', 'capuche', 'sweat'] },
  { id: 'jackets', label: 'Jackets', gestFamily: '09_KASSADORA', wcCatId: 29, keywords: ['jacket', 'kassadora', 'veste', 'doudoune', 'manteau', 'puffer', 'bomber'] },
  { id: 'vests', label: 'Vests', gestFamily: '10_JELY', wcCatId: 32, keywords: ['vest', 'gilet', 'jely'] },
  { id: 'pants', label: 'Pants', gestFamily: '03_PANTALON', wcCatId: 33, keywords: ['pant', 'pantalon', 'jogging', 'cargo', 'bas'] },
  { id: 'chanclas', label: 'Slides', gestFamily: '14_CHANCLAS', wcCatId: 34, keywords: ['chancla', 'slide', 'claquette', 'sandal', 'mule'] },
  { id: 'caps', label: 'Caps', gestFamily: '07_TARBOCH', wcCatId: 27, keywords: ['cap', 'tarbouch', 'casquette', 'bonnet', 'chapeau', 'hat'] },
  { id: 'bags', label: 'Bags', gestFamily: '04_SACK', wcCatId: 31, keywords: ['bag', 'sack', 'sac', 'backpack', 'sacoche', 'pochette'] },
  { id: 'tracksuits', label: 'Tracksuits', gestFamily: '01_CHANDAL COMPLI', wcCatId: 35, keywords: ['tracksuit', 'chandal', 'sportswear', 'survetement', 'ensemble'] },
  { id: 'underwear', label: 'Underwear', gestFamily: '13_ONOS', wcCatId: 26, keywords: ['underwear', 'onos', 'boxer', 'slip', 'caleçon'] },
  { id: 'shorts', label: 'Shorts', gestFamily: '17_CHORT', wcCatId: 38, keywords: ['short', 'chort', 'bermuda'] },
  { id: 'summer-sets', label: 'Summer Sets', gestFamily: '16_ONSMBL SAYFI', wcCatId: 37, keywords: ['summer-set', 'sayfi', 'ensemble ete', 'summer set', 'onsmbl'] },
  { id: 'socks', label: 'Socks', gestFamily: '06_T9ACHAR', wcCatId: 39, keywords: ['sock', 't9achar', 'chaussette'] },
  { id: 'suitcases', label: 'Suitcases', gestFamily: '05_MALETA', wcCatId: 41, keywords: ['suitcase', 'maleta', 'valise'] },
  { id: 'belts', label: 'Belts', gestFamily: '19_SEMTA', wcCatId: 30, keywords: ['belt', 'semta', 'ceinture'] },
  { id: 'kids-shoes', label: 'Kids Shoes', gestFamily: '18_SP KIDS', wcCatId: 28, keywords: ['kids', 'sp kids', 'enfant', 'kid'] },
  { id: 'watches', label: 'Watches', gestFamily: '15_MAGANAT', wcCatId: 40, keywords: ['watch', 'maganat', 'montre'] },
  { id: 'perfumes', label: 'Perfumes', gestFamily: '12_PARFUM', wcCatId: 36, keywords: ['perfume', 'parfum', 'fragrance'] }
];

export default function App() {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [selectedSize, setSelectedSize] = useState('M');
  const [activeImgIndex, setActiveImgIndex] = useState(0);
  const [cart, setCart] = useState([]);
  const [isCartOpen, setIsCartOpen] = useState(false);
  const [toast, setToast] = useState('');
  const [barcodesMap, setBarcodesMap] = useState({});
  const [skuMap, setSkuMap] = useState({});
  const [stockMap, setStockMap] = useState({});
  const [newArrivals, setNewArrivals] = useState({});
  const [filterNewOnly, setFilterNewOnly] = useState(false);
  const [filterFavOnly, setFilterFavOnly] = useState(false);
  const [isFavOpen, setIsFavOpen] = useState(false);
  const [activeDrawerGroup, setActiveDrawerGroup] = useState(null);
  const [favorites, setFavorites] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('bb_favorites_v1') || '[]');
      return Array.isArray(saved) ? saved : [];
    } catch {
      return [];
    }
  });

  const toggleFavorite = useCallback((prodId, e) => {
    if (e) e.stopPropagation();
    setFavorites(prev => {
      const next = prev.includes(prodId) ? prev.filter(id => id !== prodId) : [...prev, prodId];
      try { localStorage.setItem('bb_favorites_v1', JSON.stringify(next)); } catch {}
      return next;
    });
  }, []);

  // Google Lens Camera & Multi-Angle States
  const [lensModalOpen, setLensModalOpen] = useState(false);
  const [lensScanning, setLensScanning] = useState(false);
  const [lensResult, setLensResult] = useState(null);
  const [lensSelectedImages, setLensSelectedImages] = useState([]);
  const [lensStudioProcessing, setLensStudioProcessing] = useState(false);
  const [targetProductForLens, setTargetProductForLens] = useState(null);
  const [lensPickerOpen, setLensPickerOpen] = useState(false);
  const lensCameraInputRef = React.useRef(null);
  const lensGalleryInputRef = React.useRef(null);

  // Dark / Light Theme State (Light Mode default)
  const [theme, setTheme] = useState(() => {
    return localStorage.getItem('bestbrand_theme_v2') || 'light';
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('bestbrand_theme_v2', theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme(prev => (prev === 'dark' ? 'light' : 'dark'));
  };

  // Mobile Drawer State
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  // COD Checkout Form State
  const [showCodForm, setShowCodForm] = useState(false);
  const [codData, setCodData] = useState({
    fullName: '',
    phone: '',
    city: 'Casablanca',
    address: ''
  });
  const [orderSuccess, setOrderSuccess] = useState(null);

  // Anomalies Section State
  const [anomalies, setAnomalies] = useState([]);
  const [showAnomaliesModal, setShowAnomaliesModal] = useState(false);

  // SmartBase Sync & Arrivage State
  const [isSyncingSmartbase, setIsSyncingSmartbase] = useState(false);
  const [syncResultModal, setSyncResultModal] = useState(null);

  async function handleSyncSmartbase() {
    setIsSyncingSmartbase(true);
    setToast('🔄 Synchronisation avec SmartBase GestCaisse en cours...');
    try {
      const res = await fetch('/api/smartbase/sync', { method: 'POST' });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Erreur lors du sync');
      }
      const data = await res.json();
      setSyncResultModal(data);
      setToast(`✅ SmartBase Synchronisé ! ${data.new_articles_in_stock_count} nouveaux articles détectés.`);
      try {
        await fetchCatalog(true);
      } catch (e) {}
    } catch (err) {
      alert('Erreur lors du sync SmartBase: ' + err.message);
      setToast('❌ Erreur synchronisation SmartBase');
    } finally {
      setIsSyncingSmartbase(false);
    }
  }
  const [anomalyFamilyFilter, setAnomalyFamilyFilter] = useState('all');
  const [anomalySearch, setAnomalySearch] = useState('');

  // Mode QA & Retouche Photos State
  // Admin & QA State (QA tools strictly enabled only in Admin mode)
  const [isAdmin, setIsAdmin] = useState(() => {
    return window.location.search.includes('admin') || localStorage.getItem('bb_is_admin') === 'true';
  });
  const [qaMode, setQaMode] = useState(() => {
    return window.location.search.includes('admin') || localStorage.getItem('bb_is_admin') === 'true';
  });
  useEffect(() => {
    setQaMode(isAdmin);
  }, [isAdmin]);

  // Lock background page scroll on mobile when a modal or drawer is open
  useEffect(() => {
    const isModalOpen = Boolean(selectedProduct || isCartOpen || isMobileMenuOpen || isFavOpen);
    document.body.style.overflow = isModalOpen ? 'hidden' : '';
    return () => { document.body.style.overflow = ''; };
  }, [selectedProduct, isCartOpen, isMobileMenuOpen, isFavOpen]);
  const [showAdminPinModal, setShowAdminPinModal] = useState(false);
  const [adminPinInput, setAdminPinInput] = useState('');
  
  // Add New Model State (Admin Feature)
  const [showAddModelModal, setShowAddModelModal] = useState(false);
  const [newModelCategory, setNewModelCategory] = useState('sneakers');
  const [newModelSku, setNewModelSku] = useState('');
  const [newModelBarcode, setNewModelBarcode] = useState('');
  const [newModelName, setNewModelName] = useState('');
  const [newModelPrice, setNewModelPrice] = useState('');
  const [newModelSizes, setNewModelSizes] = useState(['40', '41', '42', '43', '44']);
  const [newModelCustomSize, setNewModelCustomSize] = useState('');
  const [newModelImageUrl, setNewModelImageUrl] = useState('');
  const [newModelImageFile, setNewModelImageFile] = useState(null);
  const [newModelImagePreview, setNewModelImagePreview] = useState('');
  const [newModelStatus, setNewModelStatus] = useState('publish');
  const [isCreatingModel, setIsCreatingModel] = useState(false);

  // Barcode inline edit state in Admin Drawer
  const [editingBarcodePid, setEditingBarcodePid] = useState(null);
  const [barcodeInputValue, setBarcodeInputValue] = useState('');
  const [isSavingBarcode, setIsSavingBarcode] = useState(false);

  const SNEAKER_PRESETS = ['38', '38.5', '39', '40', '40.5', '41', '42', '42.5', '43', '44', '44.5', '45', '46'];
  const APPAREL_PRESETS = ['XS', 'S', 'M', 'L', 'XL', '2XL', '3XL', 'TU'];

  const handleOpenAddModel = (category) => {
    const catId = category && category !== 'all' ? category : 'sneakers';
    setNewModelCategory(catId);
    setNewModelSku('');
    setNewModelBarcode('');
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

  // Product Merging / 2-in-1 Migration State
  const [dragSourceProduct, setDragSourceProduct] = useState(null);
  const [dragOverPid, setDragOverPid] = useState(null);
  const [activeMobileMergeSource, setActiveMobileMergeSource] = useState(null);
  const [mergeModalOpen, setMergeModalOpen] = useState(false);
  const [mergeSourceProduct, setMergeSourceProduct] = useState(null);
  const [mergeTargetProduct, setMergeTargetProduct] = useState(null);
  const [mergeChosenPrice, setMergeChosenPrice] = useState('');
  const [mergeChosenTitle, setMergeChosenTitle] = useState('');
  const [mergePhotoChoice, setMergePhotoChoice] = useState('target'); // 'target' | 'source' | 'both'
  const [isMerging, setIsMerging] = useState(false);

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

  const handleLensCapture = async (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    e.target.value = '';

    setLensScanning(true);
    setToast('🔍 Analyse Google Lens en direct...');

    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/qa/lens_scan', {
        method: 'POST',
        body: fd
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setLensResult(data);
        const imgUrls = (data.images || []).map(i => i.url);
        setLensSelectedImages(imgUrls);
        setLensModalOpen(true);
        setToast(`✅ Google Lens: ${data.detected_title || 'Modèle identifié'} (${imgUrls.length} angles sans doublons)`);
      } else {
        alert(data.detail || 'Erreur lors du scan Google Lens.');
        setToast('⚠️ Échec scan Google Lens.');
      }
    } catch (err) {
      console.error('Lens scan error:', err);
      alert('Erreur réseau lors de la communication avec Google Lens.');
      setToast('⚠️ Erreur réseau Google Lens.');
    } finally {
      setLensScanning(false);
    }
  };

  const handleApplyLensToProduct = () => {
    if (!lensResult) return;
    
    let cat = 'sneakers';
    const textLower = `${lensResult.detected_title} ${lensResult.detected_brand}`.toLowerCase();
    if (textLower.includes('bag') || textLower.includes('sac') || textLower.includes('backpack')) {
      cat = 'bags';
    } else if (textLower.includes('pant') || textLower.includes('pantalon') || textLower.includes('jogger')) {
      cat = 'pants';
    } else if (textLower.includes('hoodie') || textLower.includes('fleece') || textLower.includes('capotcha')) {
      cat = 'hoodies';
    } else if (textLower.includes('jacket') || textLower.includes('vest') || textLower.includes('kassadora')) {
      cat = 'jackets';
    } else if (textLower.includes('t-shirt') || textLower.includes('tshirt') || textLower.includes('tee')) {
      cat = 't-shirts';
    } else if (textLower.includes('tracksuit') || textLower.includes('chandal')) {
      cat = 'tracksuits';
    }

    setNewModelCategory(cat);
    setNewModelSku(lensResult.detected_sku || '');
    setNewModelName(lensResult.detected_title || '');
    if (lensSelectedImages.length > 0) {
      setNewModelImageUrl(lensSelectedImages[0]);
      setNewModelImagePreview(lensSelectedImages[0]);
    }

    if (cat === 'sneakers' || cat === 'kids-shoes' || cat === 'chanclas') {
      setNewModelSizes(['40', '41', '42', '43', '44']);
    } else if (cat === 'bags' || cat === 'suitcases' || cat === 'caps' || cat === 'watches' || cat === 'perfumes') {
      setNewModelSizes(['TU']);
    } else {
      setNewModelSizes(['S', 'M', 'L', 'XL']);
    }

    setLensModalOpen(false);
    setShowAddModelModal(true);
    setToast('✨ Modèle pré-rempli avec les angles Google Lens !');
  };

  const handleOpenLensPicker = (prod = null) => {
    setTargetProductForLens(prod);
    setLensPickerOpen(true);
  };

  const handleTriggerCamera = () => {
    setLensPickerOpen(false);
    if (lensCameraInputRef.current) {
      lensCameraInputRef.current.click();
    }
  };

  const handleTriggerGallery = () => {
    setLensPickerOpen(false);
    if (lensGalleryInputRef.current) {
      lensGalleryInputRef.current.click();
    }
  };

  const handleCardLensScan = (prod, mode = 'picker') => {
    setTargetProductForLens(prod);
    if (mode === 'camera') {
      lensCameraInputRef.current?.click();
    } else if (mode === 'gallery') {
      lensGalleryInputRef.current?.click();
    } else {
      setLensPickerOpen(true);
    }
  };

  const handleReplaceProductImagesWithLens = async (replaceExisting = true) => {
    if (!targetProductForLens || lensSelectedImages.length === 0) return;
    setLensStudioProcessing(true);
    setToast(`⏳ Remplacement de ${lensSelectedImages.length} photo(s) en Studio HD...`);

    try {
      const res = await fetch('/api/qa/validate_batch_images', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: targetProductForLens.id,
          sku: targetProductForLens.sku,
          title: lensResult?.detected_title || targetProductForLens.name,
          images: lensSelectedImages.map(u => ({ url: u })),
          replace_all: replaceExisting
        })
      });

      const data = await res.json();
      if (res.ok && data.success) {
        const newImages = (data.images || []).map(img => img.src);
        setProducts(prev => prev.map(p => p.id === targetProductForLens.id ? { ...p, images: newImages } : p));
        if (selectedProduct && selectedProduct.id === targetProductForLens.id) {
          setSelectedProduct(prev => ({ ...prev, images: newImages }));
        }
        setToast(`✅ ${data.added_count || lensSelectedImages.length} photo(s) ${replaceExisting ? 'remplacée(s)' : 'ajoutée(s)'} avec succès pour ${targetProductForLens.sku} !`);
        setLensModalOpen(false);
        setTargetProductForLens(null);
      } else {
        alert(data.detail || 'Erreur lors du remplacement des photos.');
        setToast('⚠️ Échec de la mise à jour des photos.');
      }
    } catch (err) {
      console.error('Lens image replace error:', err);
      alert('Erreur réseau lors de la mise à jour WooCommerce.');
      setToast('⚠️ Erreur réseau.');
    } finally {
      setLensStudioProcessing(false);
    }
  };

  const initiateMerge = (sourceProd, targetProd) => {
    if (!sourceProd || !targetProd || sourceProd.id === targetProd.id) return;
    setMergeSourceProduct(sourceProd);
    setMergeTargetProduct(targetProd);
    setMergeChosenPrice(targetProd.price || sourceProd.price || '');
    setMergeChosenTitle(targetProd.name || '');
    setMergePhotoChoice('target');
    setMergeModalOpen(true);
    setActiveMobileMergeSource(null);
    setDragOverPid(null);
    setDragSourceProduct(null);
  };

  const toggleMobileMerge = (prod, e) => {
    if (e) e.stopPropagation();
    if (activeMobileMergeSource && activeMobileMergeSource.id === prod.id) {
      setActiveMobileMergeSource(null);
      setToast('Mode fusion annulé.');
    } else {
      setActiveMobileMergeSource(prod);
      setToast(`🔗 Mode Fusion: Touchez l'autre produit pour fusionner avec "${(prod.name || prod.sku).slice(0, 25)}..."`);
    }
  };

  const handleConfirmMerge = async () => {
    if (!mergeSourceProduct || !mergeTargetProduct) return;
    setIsMerging(true);
    try {
      const res = await fetch('/api/qa/merge_products', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          target_pid: mergeTargetProduct.id,
          source_pid: mergeSourceProduct.id,
          target_sku: mergeTargetProduct.sku || mergeTargetProduct.name,
          source_sku: mergeSourceProduct.sku || mergeSourceProduct.name,
          chosen_price: parseFloat(mergeChosenPrice) || parseFloat(mergeTargetProduct.price) || 0,
          chosen_title: mergeChosenTitle.trim() || mergeTargetProduct.name,
          photo_choice: mergePhotoChoice,
          keep_source_photos: mergePhotoChoice === 'both'
        })
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Erreur lors de la fusion des produits.');
      }

      // Determine images based on user selection or backend response
      let combinedImages = [];
      if (data.images && data.images.length > 0) {
        combinedImages = data.images;
      } else if (mergePhotoChoice === 'target') {
        combinedImages = mergeTargetProduct.images || [];
      } else if (mergePhotoChoice === 'source') {
        combinedImages = mergeSourceProduct.images || [];
      } else {
        combinedImages = [...new Set([...(mergeTargetProduct.images || []), ...(mergeSourceProduct.images || [])])];
      }

      // Barcodes merge
      const combinedBarcodes = data.all_barcodes && data.all_barcodes.length > 0
        ? data.all_barcodes
        : Array.from(new Set([...(mergeTargetProduct.barcodes || []), ...(mergeSourceProduct.barcodes || [])])).filter(Boolean);

      // SKUs merge
      const combinedSkus = data.all_skus && data.all_skus.length > 0
        ? data.all_skus
        : Array.from(new Set([
            mergeTargetProduct.sku,
            mergeSourceProduct.sku,
            ...(mergeTargetProduct.all_skus || []),
            ...(mergeSourceProduct.all_skus || [])
          ])).filter(Boolean);

      // Stock & Sizes merge
      const combinedStockSizes = { ...(mergeTargetProduct.stockSizes || {}) };
      Object.entries(mergeSourceProduct.stockSizes || {}).forEach(([sz, qty]) => {
        combinedStockSizes[sz] = (combinedStockSizes[sz] || 0) + (qty || 0);
      });
      if (data.merged_sizes && Object.keys(data.merged_sizes).length > 0) {
        Object.assign(combinedStockSizes, data.merged_sizes);
      }

      const combinedStock = data.merged_stock ?? (
        Object.keys(combinedStockSizes).length > 0
          ? Object.values(combinedStockSizes).reduce((a, b) => a + b, 0)
          : ((parseFloat(mergeTargetProduct.stockQty || 0) || 0) + (parseFloat(mergeSourceProduct.stockQty || 0) || 0) || 2)
      );

      const combinedSizes = Array.from(new Set([
        ...(mergeTargetProduct.sizes || []),
        ...(mergeSourceProduct.sizes || []),
        ...Object.keys(combinedStockSizes)
      ])).filter(Boolean);

      const finalPrice = parseFloat(mergeChosenPrice) || mergeTargetProduct.price;
      const finalTitle = mergeChosenTitle.trim() || mergeTargetProduct.name;

      setProducts(prev => prev
        .filter(p => p.id !== mergeSourceProduct.id)
        .map(p => {
          if (p.id === mergeTargetProduct.id) {
            return {
              ...p,
              price: finalPrice,
              name: finalTitle,
              images: combinedImages.length > 0 ? combinedImages : p.images,
              stockQty: combinedStock,
              stockSizes: combinedStockSizes,
              sizes: combinedSizes,
              barcodes: combinedBarcodes,
              all_skus: combinedSkus
            };
          }
          return p;
        })
      );

      if (selectedProduct) {
        if (selectedProduct.id === mergeSourceProduct.id) {
          setSelectedProduct(null);
        } else if (selectedProduct.id === mergeTargetProduct.id) {
          setSelectedProduct(prev => ({
            ...prev,
            price: finalPrice,
            name: finalTitle,
            images: combinedImages.length > 0 ? combinedImages : prev.images,
            stockQty: combinedStock,
            stockSizes: combinedStockSizes,
            sizes: combinedSizes,
            barcodes: combinedBarcodes,
            all_skus: combinedSkus
          }));
        }
      }

      setMergeModalOpen(false);
      setMergeSourceProduct(null);
      setMergeTargetProduct(null);
      setToast('✅ Fusion réussie ! Les 2 produits ont été regroupés en 1 seul.');
      alert(`✅ ${data.message || 'Produits fusionnés avec succès !'}`);
    } catch (err) {
      console.error('Merge error:', err);
      alert(`❌ Erreur fusion: ${err.message}`);
      setToast('❌ Erreur lors de la fusion');
    } finally {
      setIsMerging(false);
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
      const cleanBc = newModelBarcode.trim();
      const createRes = await fetch('/api/qa/create_model', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: newModelName.trim(),
          sku: newModelSku.trim().toUpperCase(),
          category_id: famObj.wcCatId || 19,
          price: parseFloat(newModelPrice) || 0,
          barcode: cleanBc || null,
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
        barcodes: cleanBc ? [cleanBc] : []
      };

      if (newProdFormatted.images.length === 0 && newModelImagePreview) {
        newProdFormatted.images = [newModelImagePreview];
      }

      setProducts(prev => {
        const idx = prev.findIndex(p => p.id === newProdFormatted.id || p.sku === newProdFormatted.sku);
        if (idx !== -1) {
          const next = [...prev];
          next[idx] = { ...next[idx], ...newProdFormatted };
          return next;
        }
        return [newProdFormatted, ...prev];
      });

      if (cleanBc) {
        const skuUpper = newModelSku.trim().toUpperCase();
        const skuNorm = skuUpper.replace(/[^A-Z0-9]/g, '');
        setBarcodesMap(prev => ({
          ...prev,
          [skuUpper]: [cleanBc],
          [skuNorm]: [cleanBc]
        }));
      }

      if (result.updated) {
        setToast(`🔄 Modèle existant "${newModelSku.trim().toUpperCase()}" (ID: ${createdWc.id}) mis à jour avec succès !`);
      } else {
        setToast(`✅ Modèle "${newModelName.trim()}" créé avec succès dans ${famObj.label} !`);
      }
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
  };

  const handleSaveBarcode = async (product) => {
    const val = barcodeInputValue.trim();
    if (!val) {
      alert('Veuillez entrer un code-barres GestCaisse.');
      return;
    }
    setIsSavingBarcode(true);
    try {
      const res = await fetch('/api/qa/update_barcode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: product.id,
          sku: product.sku || '',
          barcode: val
        })
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Erreur lors de la mise à jour du code-barres.');
      }
      const data = await res.json();
      const updatedBc = [data.barcode];

      setSelectedProduct(prev => prev ? { ...prev, barcodes: updatedBc } : prev);
      setProducts(prev => prev.map(p => p.id === product.id ? { ...p, barcodes: updatedBc } : p));

      const skuUpper = (product.sku || '').toUpperCase();
      const skuNorm = skuUpper.replace(/[^A-Z0-9]/g, '');
      setBarcodesMap(prev => ({
        ...prev,
        [skuUpper]: updatedBc,
        [skuNorm]: updatedBc
      }));

      setEditingBarcodePid(null);
      setToast(`✅ Code-barres GestCaisse enregistré : ${data.barcode}`);
    } catch (err) {
      alert(`Erreur: ${err.message}`);
    } finally {
      setIsSavingBarcode(false);
    }
  };
  
  // Product Title & Price Editing State
  const [editTitle, setEditTitle] = useState('');
  const [editPrice, setEditPrice] = useState('');
  const [isSavingDetails, setIsSavingDetails] = useState(false);
  const [anomalyComment, setAnomalyComment] = useState('');
  const [isSendingAnomaly, setIsSendingAnomaly] = useState(false);
  const [qaCandidates, setQaCandidates] = useState([]);
  const [qaLoading, setQaLoading] = useState(false);
  const [qaCurrentIndex, setQaCurrentIndex] = useState(0);
  const [qaSearchQuery, setQaSearchQuery] = useState('');
  const [qaComment, setQaComment] = useState('');
  const [qaDrawerOpen, setQaDrawerOpen] = useState(false);
  const [qaActionLoading, setQaActionLoading] = useState(false);
  const [draggedImgIdx, setDraggedImgIdx] = useState(null);
  const [dragOverIdx, setDragOverIdx] = useState(null);
  const [isDraggingFile, setIsDraggingFile] = useState(false);
  const [qaCandidatePage, setQaCandidatePage] = useState(1);
  const [selectedCandidateUrls, setSelectedCandidateUrls] = useState([]); // 1, 2, or 3 (5 choices each)

    // Helper to determine product brand for precision SerpApi search
  function getProductBrand(prod) {
    if (!prod) return '';
    const name = (prod.name || '').toUpperCase();
    const sku = (prod.sku || '').toUpperCase();
    if (name.includes('NIKE') || sku.startsWith('HV') || sku.startsWith('HJ') || sku.startsWith('IH') || sku.startsWith('IM') || sku.startsWith('FZ') || sku.startsWith('FN') || sku.startsWith('727324')) return 'Nike';
    if (name.includes('UNDER ARMOUR') || name.includes('UA ') || sku.startsWith('13') || sku.startsWith('600') || sku.startsWith('302')) return 'Under Armour';
    if (name.includes('ADIDAS') || sku.startsWith('IB') || sku.startsWith('JF') || sku.startsWith('JM')) return 'Adidas';
    if (name.includes('NEW BALANCE') || name.includes('NB ') || sku.startsWith('MT') || sku.startsWith('MJ') || sku.startsWith('U1906')) return 'New Balance';
    if (name.includes('ASICS') || sku.startsWith('120') || sku.startsWith('201') || sku.startsWith('203')) return 'Asics';
    if (name.includes('LACOSTE')) return 'Lacoste';
    if (name.includes('ANTONY MORATO') || sku.startsWith('MMFL')) return 'Antony Morato';
    if (name.includes('OFF-WHITE') || sku.includes('OF620')) return 'Off-White';
    return '';
  }

  // Strict family matcher by WooCommerce category ID (eliminates title keyword bleeding)
  function productMatchesFamily(p, fam) {
    if (!p || !fam) return false;
    if (Array.isArray(p.categoryIds) && p.categoryIds.length > 0) {
      return p.categoryIds.includes(fam.wcCatId);
    }
    const cats = (p.categories || []).map(c => (typeof c === 'string' ? c : c.name || '').toLowerCase());
    return cats.some(c => c === fam.id || fam.keywords.some(k => c.includes(k)));
  }

  // Helper to determine product family keyword for precision search
  function getProductFamilyObj(prod) {
    if (!prod) return null;
    if (selectedCategory && selectedCategory !== 'all') {
      const fam = FAMILIES_19.find(f => f.id === selectedCategory);
      if (fam) return fam;
    }
    for (const fam of FAMILIES_19) {
      if (productMatchesFamily(prod, fam)) {
        return fam;
      }
    }
    return FAMILIES_19[0];
  }

  function getProductFamilyKeyword(prod) {
    const fam = getProductFamilyObj(prod);
    return fam ? fam.keywords[0] : 'apparel';
  }

  function getProductFamilyName(prod) {
    const fam = getProductFamilyObj(prod);
    return fam ? fam.label : 'Divers';
  }

  // Fetch anomalies from caisse_anomalies.json
  useEffect(() => {
    async function loadAnomalies() {
      try {
        const res = await fetch('/caisse_anomalies.json');
        if (res.ok) {
          const data = await res.json();
          setAnomalies(data);
        }
      } catch (err) {
        console.warn('Could not load anomalies:', err);
      }
    }
    loadAnomalies();
  }, []);

  // Progressive grid rendering state (loads 24 cards initially, auto-expands on scroll)
  const [visibleCount, setVisibleCount] = useState(24);
  const loadMoreRef = useRef(null);

  // Fast single-request catalog fetcher (with instant localStorage stale-while-revalidate cache)
  const fetchCatalog = useCallback(async (forceRefresh = false) => {
    const CACHE_KEY = 'bb_catalog_cache_v2';
    let hadCached = false;

    if (!forceRefresh) {
      try {
        const rawCache = localStorage.getItem(CACHE_KEY);
        if (rawCache) {
          const parsed = JSON.parse(rawCache);
          if (parsed && Array.isArray(parsed.products) && parsed.products.length > 0) {
            setProducts(parsed.products);
            setLoading(false);
            hadCached = true;
          }
        }
      } catch (e) {}
    }

    try {
      if (!hadCached) setLoading(true);
      // 1. Try local/backend enriched /api/catalog first
      const url = forceRefresh ? '/api/catalog?refresh=true' : '/api/catalog';
      try {
        const res = await fetch(url);
        const contentType = res.headers.get('content-type') || '';
        if (res.ok && contentType.includes('application/json')) {
          const payload = await res.json();
          if (payload && Array.isArray(payload.products) && payload.products.length > 0) {
            setProducts(payload.products);
            try {
              localStorage.setItem(CACHE_KEY, JSON.stringify({
                ts: Date.now(),
                products: payload.products
              }));
            } catch (e) {}
            return;
          }
        }
      } catch (e) {}

      // 2. Static Hostinger fast snapshot (/catalog.json) for instant paint (<100ms)
      try {
        const snapRes = await fetch('/catalog.json?t=' + Math.floor(Date.now() / 60000));
        const snapType = snapRes.headers.get('content-type') || '';
        if (snapRes.ok && snapType.includes('application/json')) {
          const snapPayload = await snapRes.json();
          if (snapPayload && Array.isArray(snapPayload.products) && snapPayload.products.length > 0) {
            setProducts(snapPayload.products);
            setLoading(false);
            try {
              localStorage.setItem(CACHE_KEY, JSON.stringify({
                ts: Date.now(),
                products: snapPayload.products
              }));
            } catch (e) {}
            return;
          }
        }
      } catch (e) {}

      // 3. Direct WooCommerce Store API fallback (parallel pages)
      let allProducts = [];
      let page = 1;
      while (true) {
        const fbRes = await fetch(`${STORE_API_URL}?per_page=100&page=${page}`);
        if (!fbRes.ok) break;
        const data = await fbRes.json();
        if (!Array.isArray(data) || data.length === 0) break;
        allProducts = allProducts.concat(data);
        if (data.length < 100) break;
        page++;
      }
      if (allProducts.length > 0) {
        const formatted = allProducts.map(p => {
          const sizeAttr = p.attributes?.find(a => a.name.toLowerCase().includes('taille') || a.name.toLowerCase().includes('size'));
          const rawSizes = sizeAttr?.terms?.map(t => t.name) || [];
          const rawPrice = p.prices?.price ? (parseInt(p.prices.price) / 100).toFixed(2) : '0.00';
          return {
            id: p.id,
            name: (p.name || p.sku || '').replace(/&amp;/g, '&'),
            sku: p.sku || `PROD-${p.id}`,
            all_skus: p.sku ? [p.sku] : [],
            sizeDetails: {},
            barcodes: [],
            stockQty: null,
            stockSizes: null,
            price: rawPrice,
            images: p.images?.map(img => img.src) || [],
            categories: p.categories?.map(c => c.name.toLowerCase()) || [],
            categoryIds: p.categories?.map(c => c.id) || [],
            sizes: rawSizes,
            inStock: p.is_in_stock ?? true,
            isNew: false,
            permalink: p.permalink
          };
        });
        setProducts(formatted);
      }
    } catch (err) {
      console.warn('Catalog API connection blip:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchCatalog(false);
  }, [fetchCatalog]);

  // Reset visible card count when filters or search change
  useEffect(() => {
    setVisibleCount(24);
  }, [selectedCategory, searchQuery, filterNewOnly]);

  // Precompute family counts and new-arrival count in ONE memoized pass
  const { familyCounts, newModelsCount } = useMemo(() => {
    const counts = {};
    let newCount = 0;
    for (const fam of FAMILIES_19) counts[fam.id] = 0;
    for (const p of products) {
      if (p.isNew) newCount++;
      for (const fam of FAMILIES_19) {
        if (productMatchesFamily(p, fam)) counts[fam.id]++;
      }
    }
    return { familyCounts: counts, newModelsCount: newCount };
  }, [products]);

  // Filter products by category, search, and exclude 'To check' & 0.00 MAD items (memoized)
  const filteredProducts = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const qNorm = q.replace(/[^a-z0-9]/g, '');
    const selectedFamObj = selectedCategory === 'all' ? null : FAMILIES_19.find(f => f.id === selectedCategory);

    return products.filter(p => {
      if (filterNewOnly && !p.isNew) return false;
      if (filterFavOnly && !favorites.includes(p.id)) return false;
      if (p.categories.some(c => c.includes('to check') || c.includes('check'))) return false;
      if (parseFloat(p.price) <= 0) return false;
      const lowerName = p.name.toLowerCase();
      if (lowerName.includes('diaper') || lowerName.includes('water pump') || lowerName.includes('spindle') || lowerName.includes('cereal') || lowerName.includes('crisp')) return false;

      if (selectedCategory !== 'all') {
        const matchesCategory = selectedFamObj
          ? productMatchesFamily(p, selectedFamObj)
          : p.categories.some(c => c.includes(selectedCategory));
        if (!matchesCategory) return false;
      }

      if (!q) return true;
      const pSkuNorm = (p.sku || '').toLowerCase().replace(/[^a-z0-9]/g, '');
      return (
        lowerName.includes(q) ||
        p.sku.toLowerCase().includes(q) ||
        (qNorm.length >= 3 && pSkuNorm.includes(qNorm)) ||
        (p.all_skus && p.all_skus.some(s => {
          const sLower = s.toLowerCase();
          const sNorm = sLower.replace(/[^a-z0-9]/g, '');
          return sLower.includes(q) || (qNorm.length >= 3 && sNorm.includes(qNorm));
        })) ||
        (p.barcodes && p.barcodes.some(b => {
          const bLower = b.toLowerCase();
          const bNorm = bLower.replace(/[^a-z0-9]/g, '');
          return bLower.includes(q) || (qNorm.length >= 3 && bNorm.includes(qNorm));
        }))
      );
    });
  }, [products, filterNewOnly, filterFavOnly, favorites, selectedCategory, searchQuery]);

  // Infinite scroll observer to smoothly load +24 cards as user scrolls down
  useEffect(() => {
    const el = loadMoreRef.current;
    if (!el || visibleCount >= filteredProducts.length) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          setVisibleCount(prev => Math.min(prev + 24, filteredProducts.length));
        }
      },
      { rootMargin: '400px' }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [visibleCount, filteredProducts.length]);

  // QA Candidates Fetcher
  async function fetchQaCandidates(prod, customQuery = null) {
    if (!prod) return;
    setQaLoading(true);
    setQaDrawerOpen(true);
    setQaCandidatePage(1);
    setQaCurrentIndex(0);
    setQaComment('');

    const fam = getProductFamilyKeyword(prod);
    const cleanSku = (prod.sku || '').trim();
    const brand = getProductBrand(prod);
    // Precision SerpApi query: Brand + exact SKU (prevents query pollution while avoiding generic tractor/machinery ambiguity)
    const defaultQ = brand && !cleanSku.toUpperCase().includes(brand.toUpperCase())
      ? `${brand} ${cleanSku}`.trim()
      : cleanSku;
    const queryToUse = customQuery !== null && customQuery !== undefined && customQuery.trim() !== '' ? customQuery.trim() : defaultQ;
    setQaSearchQuery(queryToUse);

    try {
      const qParam = `&custom_query=${encodeURIComponent(queryToUse)}&family=${encodeURIComponent(fam)}`;
      const res = await fetch(`/api/qa/candidates?sku=${encodeURIComponent(prod.sku)}&pid=${prod.id}${qParam}`);
      if (res.ok) {
        const data = await res.json();
        setQaCandidates(data.candidates || []);
        if (data.query) setQaSearchQuery(data.query);
        setTimeout(() => {
          document.querySelector('.qa-candidates-card')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }, 200);
      } else {
        alert('Erreur lors de la recherche des photos via SerpApi.');
      }
    } catch (err) {
      console.error('QA candidates error:', err);
      alert('Service QA non disponible ou en cours de démarrage.');
    } finally {
      setQaLoading(false);
    }
  }

    // Batch Validate and Add Multiple Selected Candidate Images
  async function handleSubmitBatchCandidates() {
    if (!selectedProduct || selectedCandidateUrls.length === 0) return;
    setQaActionLoading(true);
    try {
      const selectedObjects = qaCandidates.filter(c => selectedCandidateUrls.includes(c.url));
      const res = await fetch('/api/qa/validate_batch_images', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          sku: selectedProduct.sku,
          title: selectedProduct.name,
          images: selectedObjects.map(c => ({
            url: c.url,
            thumb_url: c.thumb_url || null,
            title: c.title || ''
          }))
        })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast(`✅ ${data.added_count || selectedCandidateUrls.length} photo(s) ajoutée(s) et publiée(s) sur le site !`);
        setTimeout(() => setToast(''), 4000);
        const newImages = (data.images || []).map(img => img.src);
        setSelectedProduct(prev => ({ ...prev, images: newImages }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
        setActiveImgIndex(newImages.length - 1);
        setQaDrawerOpen(false);
        setSelectedCandidateUrls([]);
      } else {
        setToast('⚠️ ' + (data.detail || 'Erreur lors de l\'ajout des photos'));
        setTimeout(() => setToast(''), 4500);
      }
    } catch (err) {
      console.error('Batch add images error:', err);
      setToast('⚠️ Erreur réseau lors de l\'ajout des photos.');
      setTimeout(() => setToast(''), 4000);
    } finally {
      setQaActionLoading(false);
    }
  }

  // Validate and Add Candidate Image to WooCommerce with robust fallback
  async function handleValidateCandidate(candidate) {
    if (!selectedProduct || !candidate) return;
    setQaActionLoading(true);
    try {
      const res = await fetch('/api/qa/validate_image', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          sku: selectedProduct.sku,
          image_url: candidate.url,
          thumb_url: candidate.thumb_url || null,
          title: selectedProduct.name,
          comment: qaComment
        })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast('✅ Photo validée et publiée sur le site !');
        setTimeout(() => setToast(''), 3500);
        const newImages = data.images.map(img => img.src);
        setSelectedProduct(prev => ({ ...prev, images: newImages }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
        setActiveImgIndex(newImages.length - 1);
        setQaDrawerOpen(false);
      } else {
        setToast('⚠️ ' + (data.detail || 'Impossible de télécharger cette photo'));
        setTimeout(() => setToast(''), 4500);
      }
    } catch (err) {
      setToast('⚠️ Erreur réseau lors de la validation.');
      setTimeout(() => setToast(''), 4000);
    } finally {
      setQaActionLoading(false);
    }
  }

  // Handle Paste Image from Clipboard (Click Button or Ctrl+V)
  async function handlePasteFromClipboard() {
    if (!selectedProduct) return;
    try {
      if (navigator.clipboard && navigator.clipboard.read) {
        const clipboardItems = await navigator.clipboard.read();
        for (const item of clipboardItems) {
          const imageType = item.types.find(type => type.startsWith('image/'));
          if (imageType) {
            const blob = await item.getType(imageType);
            const ext = imageType.split('/')[1] || 'png';
            const file = new File([blob], `pasted_image_${Date.now()}.${ext}`, { type: imageType });
            await handleCustomFileUpload(file);
            return;
          }
        }
      }

      // Fallback: check if text in clipboard is an image URL
      if (navigator.clipboard && navigator.clipboard.readText) {
        const text = (await navigator.clipboard.readText() || '').trim();
        if (text.startsWith('http://') || text.startsWith('https://')) {
          setQaActionLoading(true);
          setToast('⏳ Téléchargement de l\'image depuis le lien copié...');
          try {
            const res = await fetch('/api/qa/validate_image', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                pid: selectedProduct.id,
                sku: selectedProduct.sku,
                title: selectedProduct.name,
                image_url: text
              })
            });
            const data = await res.json();
            if (res.ok && data.success) {
              setToast('✅ Image collée ajoutée avec succès !');
              setTimeout(() => setToast(''), 3500);
              const newImages = data.images.map(img => img.src);
              setSelectedProduct(prev => ({ ...prev, images: newImages }));
              setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
              setActiveImgIndex(newImages.length - 1);
              return;
            } else {
              alert(data.detail || 'Impossible de télécharger l\'image depuis ce lien.');
            }
          } catch (e) {
            alert('Erreur réseau lors du téléchargement de l\'image.');
          } finally {
            setQaActionLoading(false);
          }
          return;
        }
      }

      alert("📋 Aucune image détectée dans le presse-papier.\n\nAstuce : Copiez une image sur le web (Clic droit > 'Copier l\'image') ou capturez l\'écran (Win + Shift + S), puis cliquez sur 'Coller Image' ou faites directement Ctrl+V sur votre clavier !");
    } catch (err) {
      console.warn('Clipboard read error:', err);
      alert("👉 Pour coller l\'image, faites simplement le raccourci clavier Ctrl+V !");
    }
  }

  // Global Ctrl+V Paste Handler while viewing Product in QA mode
  useEffect(() => {
    if (!qaMode || !selectedProduct) return;

    const handleWindowPaste = (e) => {
      // Don't intercept if user is typing into input or textarea
      const tag = document.activeElement?.tagName;
      const isInput = tag === 'INPUT' || tag === 'TEXTAREA';

      if (e.clipboardData?.items) {
        for (let i = 0; i < e.clipboardData.items.length; i++) {
          const item = e.clipboardData.items[i];
          if (item.type.startsWith('image/')) {
            e.preventDefault();
            e.stopPropagation();
            const blob = item.getAsFile();
            if (blob) {
              handleCustomFileUpload(blob);
              return;
            }
          }
        }
      }

      // If outside text input, also check for direct image URLs
      if (!isInput && e.clipboardData) {
        const text = e.clipboardData.getData('text')?.trim();
        if (text && (text.startsWith('http://') || text.startsWith('https://')) && text.match(/\.(png|jpe?g|webp|avif)(\?.*)?$/i)) {
          e.preventDefault();
          setQaActionLoading(true);
          setToast('⏳ Importation de l\'image collée...');
          fetch('/api/qa/validate_image', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              pid: selectedProduct.id,
              sku: selectedProduct.sku,
              title: selectedProduct.name,
              image_url: text
            })
          })
          .then(res => res.json())
          .then(data => {
            if (data.success) {
              setToast('✅ Image collée ajoutée avec succès !');
              setTimeout(() => setToast(''), 3500);
              const newImages = data.images.map(img => img.src);
              setSelectedProduct(prev => ({ ...prev, images: newImages }));
              setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
              setActiveImgIndex(newImages.length - 1);
            }
          })
          .catch(err => console.error(err))
          .finally(() => setQaActionLoading(false));
        }
      }
    };

    window.addEventListener('paste', handleWindowPaste);
    return () => window.removeEventListener('paste', handleWindowPaste);
  }, [qaMode, selectedProduct]);


  // Handle AI Background Removal (Suppression de l'arrière-plan sans altération)
  async function handleRemoveBackground(targetImgUrl = null, targetIdx = null) {
    if (!selectedProduct) return;
    const imgUrl = targetImgUrl || selectedProduct.images[activeImgIndex];
    const idx = targetIdx !== null ? targetIdx : activeImgIndex;
    if (!imgUrl) return;

    setQaActionLoading(true);
    setToast('🪄 Détourage IA en cours... Suppression de l\'arrière-plan');
    try {
      const res = await fetch('/api/qa/remove_background', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          image_url: imgUrl,
          image_index: idx
        })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast('✨ Arrière-plan détouré avec succès !');
        setTimeout(() => setToast(''), 3500);
        const newImages = data.images.map(img => img.src);
        setSelectedProduct(prev => ({ ...prev, images: newImages }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
      } else {
        alert(data.detail || 'Erreur lors du détourage.');
      }
    } catch (err) {
      alert('Erreur réseau lors du détourage.');
    } finally {
      setQaActionLoading(false);
    }
  }

  // Handle Studio Resize & Centering (Ajustement et Centrage 1200x1200px Sans IA)
  async function handleResizeStudio(targetImgUrl = null, targetIdx = null) {
    if (!selectedProduct) return;
    const imgUrl = targetImgUrl || selectedProduct.images[activeImgIndex];
    const idx = targetIdx !== null ? targetIdx : activeImgIndex;
    if (!imgUrl) return;

    setQaActionLoading(true);
    setToast('📐 Ajustement et centrage studio 1200x1200px en cours...');
    try {
      const res = await fetch('/api/qa/resize_studio', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          image_url: imgUrl,
          image_index: idx
        })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast('✨ Image ajustée et centrée sur fond studio 1200x1200px avec succès !');
        setTimeout(() => setToast(''), 3500);
        const newImages = data.images.map(img => img.src);
        setSelectedProduct(prev => ({ ...prev, images: newImages }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
      } else {
        alert(data.detail || 'Erreur lors du redimensionnement studio.');
      }
    } catch (err) {
      alert('Erreur réseau lors du redimensionnement studio.');
    } finally {
      setQaActionLoading(false);
    }
  }

  // Handle Grey Studio Background -> Pure White HD (Sans Flou)
  async function handleWhitenStudio(targetImgUrl = null, targetIdx = null) {
    if (!selectedProduct) return;
    const imgUrl = targetImgUrl || selectedProduct.images[activeImgIndex];
    const idx = targetIdx !== null ? targetIdx : activeImgIndex;
    if (!imgUrl) return;

    setQaActionLoading(true);
    setToast('🤍 Conversion Fond Gris → Blanc Studio HD (Sans Flou)...');
    try {
      const res = await fetch('/api/qa/whiten_studio', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          image_url: imgUrl,
          image_index: idx
        })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast('✨ Fond gris converti en blanc studio HD avec succès !');
        setTimeout(() => setToast(''), 3500);
        const newImages = data.images.map(img => img.src);
        setSelectedProduct(prev => ({ ...prev, images: newImages }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
      } else {
        alert(data.detail || 'Erreur lors de la conversion fond blanc HD.');
      }
    } catch (err) {
      alert('Erreur réseau lors de la conversion fond blanc HD.');
    } finally {
      setQaActionLoading(false);
    }
  }

  // Handle 100% Full Box Fill (crop margins & fill 1200x1200px edge-to-edge)
  async function handleFillBox(imgUrl, idx) {
    if (!selectedProduct) return;
    if (!confirm('Remplir le cadre a 100% ? Les marges blanches externes seront rognees pour que la photo remplisse toute la boite (1200x1200px plein cadre).')) return;
    setQaActionLoading(true);
    try {
      const res = await fetch('/api/qa/fill_box', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          image_url: imgUrl,
          image_index: idx
        })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast('Image ajustee en Plein Cadre (100% du box) avec succes !');
        setTimeout(() => setToast(''), 3500);
        const newImages = data.images.map(img => img.src);
        setSelectedProduct(prev => ({ ...prev, images: newImages }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
      } else {
        alert(data.detail || 'Erreur lors du plein cadre.');
      }
    } catch (err) {
      alert('Erreur reseau lors du plein cadre.');
    } finally {
      setQaActionLoading(false);
    }
  }

  // Handle Custom File Upload from PC (via file input OR direct drag-and-drop file from PC OR clipboard paste)
  async function handleCustomFileUpload(fileOrEvent) {
    setIsDraggingFile(false);
    let file = null;
    if (fileOrEvent instanceof File) {
      file = fileOrEvent;
    } else if (fileOrEvent instanceof Blob) {
      const ext = fileOrEvent.type.split('/')[1] || 'png';
      file = new File([fileOrEvent], `pasted_image_${Date.now()}.${ext}`, { type: fileOrEvent.type || 'image/png' });
    } else if (fileOrEvent?.target?.files?.[0]) {
      file = fileOrEvent.target.files[0];
    } else if (fileOrEvent?.dataTransfer?.files?.[0]) {
      file = fileOrEvent.dataTransfer.files[0];
    }

    if (!file || !selectedProduct) return;
    if (!file.type.startsWith('image/')) {
      alert('Veuillez sélectionner ou déposer une image valide (JPG, PNG, WEBP).');
      return;
    }

    setQaActionLoading(true);
    setToast('⏳ Importation et formatage HD 1200x1200px en cours...');
    const formData = new FormData();
    formData.append('pid', selectedProduct.id);
    formData.append('sku', selectedProduct.sku);
    formData.append('file', file);
    try {
      const res = await fetch('/api/qa/upload_custom_file', {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast('✅ Photo déposée importée et publiée avec succès !');
        setTimeout(() => setToast(''), 3500);
        const newImages = data.images.map(img => img.src);
        setSelectedProduct(prev => ({ ...prev, images: newImages }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
        setActiveImgIndex(newImages.length - 1);
        setQaDrawerOpen(false);
      } else {
        alert(data.detail || 'Erreur upload.');
      }
    } catch (err) {
      alert('Erreur réseau lors de l\'upload.');
    } finally {
      setQaActionLoading(false);
    }
  }

  // Reject Candidate Image (NOK) and Proceed to Next
  async function handleRejectCandidate(candidate) {
    if (!selectedProduct || !candidate) return;
    try {
      fetch('/api/qa/reject_image', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          sku: selectedProduct.sku,
          image_url: candidate.url,
          comment: qaComment || 'NOK utilisateur'
        })
      });
    } catch (e) {}

    setQaComment('');
    if (qaCurrentIndex < qaCandidates.length - 1) {
      setQaCurrentIndex(prev => prev + 1);
    } else {
      alert("🏁 Fin des suggestions Google pour cette requête. Vous pouvez modifier les mots-clés ci-dessus pour explorer d'autres images.");
    }
  }

  // Delete Image from WooCommerce (1-Click instant sans blocage confirm)
  async function handleDeleteImage(imgUrl, imgIndex = null) {
    if (!selectedProduct) return;
    setQaActionLoading(true);
    try {
      const idx = imgIndex !== null ? imgIndex : activeImgIndex;
      const res = await fetch('/api/qa/delete_image', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          image_url: imgUrl,
          image_index: idx,
          reason: 'Suppression utilisateur QA'
        })
      });
      const data = await res.json();
      if (data.success) {
        setToast('🗑️ Photo supprimée avec succès du site !');
        setTimeout(() => setToast(''), 3500);
        const newImages = data.images.map(img => img.src);
        setSelectedProduct(prev => ({ ...prev, images: newImages }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: newImages } : p));
        setActiveImgIndex(0);
      } else {
        alert(data.detail || 'Erreur lors de la suppression.');
      }
    } catch (err) {
      alert('Erreur réseau lors de la suppression.');
    } finally {
      setQaActionLoading(false);
    }
  }

  // Set image as 1st / Cover (Principale)
  async function handleSetAsPrimary(targetIdx) {
    if (!selectedProduct || targetIdx === 0 || targetIdx >= selectedProduct.images.length) return;
    const currentImgs = [...selectedProduct.images];
    const [moved] = currentImgs.splice(targetIdx, 1);
    currentImgs.unshift(moved);

    // Optimistic UI update
    setSelectedProduct(prev => ({ ...prev, images: currentImgs }));
    setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: currentImgs } : p));
    setActiveImgIndex(0);
    setToast('⭐ Photo définie comme principale (1ère position) !');
    setTimeout(() => setToast(''), 3500);

    try {
      await fetch('/api/qa/reorder_images', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          image_urls: currentImgs
        })
      });
    } catch (e) {
      console.warn('Reorder sync error:', e);
    }
  }

  // Handle Drag & Drop Reordering
  async function handleDropReorder(dropTargetIdx, explicitFrom = null) {
    let fromIdx = explicitFrom !== null && explicitFrom !== undefined ? explicitFrom : draggedImgIdx;
    if (fromIdx === null || fromIdx === undefined || fromIdx === dropTargetIdx || !selectedProduct) return;
    const currentImgs = [...selectedProduct.images];
    if (fromIdx < 0 || fromIdx >= currentImgs.length || dropTargetIdx < 0 || dropTargetIdx >= currentImgs.length) return;

    const [draggedItem] = currentImgs.splice(fromIdx, 1);
    currentImgs.splice(dropTargetIdx, 0, draggedItem);
    setDraggedImgIdx(null);
    setDragOverIdx(null);

    // Optimistic UI update
    setSelectedProduct(prev => ({ ...prev, images: currentImgs }));
    setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, images: currentImgs } : p));
    setActiveImgIndex(dropTargetIdx);
    setToast(dropTargetIdx === 0 ? '⭐ Photo glissée en 1ère position (Principale) !' : 'Ordre des photos mis à jour !');
    setTimeout(() => setToast(''), 3500);

    try {
      await fetch('/api/qa/reorder_images', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          image_urls: currentImgs
        })
      });
    } catch (e) {
      console.warn('Reorder sync error:', e);
    }
  }

  // Send product to anomalies register and set to draft
  async function handleSendToAnomalies() {
    if (!selectedProduct) return;
    const reason = anomalyComment.trim() || 'Classé par erreur dans cette famille (Signalé en QA)';
    setIsSendingAnomaly(true);
    try {
      const famName = getProductFamilyName(selectedProduct);
      const res = await fetch('/api/qa/send_to_anomalies', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          sku: selectedProduct.sku,
          family: famName,
          reason: reason,
          details: `${selectedProduct.name} • Prix: ${selectedProduct.price} MAD • Tailles: ${selectedProduct.sizes?.join(', ') || 'N/A'}`
        })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast(`⚠️ Article ${selectedProduct.sku} envoyé aux anomalies et masqué du site !`);
        setTimeout(() => setToast(''), 4500);

        // Refresh anomalies list in header badge
        try {
          const aRes = await fetch('/caisse_anomalies.json?t=' + Date.now());
          if (aRes.ok) {
            const aData = await aRes.json();
            setAnomalies(aData);
          }
        } catch (e) {}

        // Remove from current product catalog
        setProducts(prev => prev.filter(p => p.id !== selectedProduct.id));
        setSelectedProduct(null);
        setAnomalyComment('');
      } else {
        alert(data.detail || 'Erreur lors de l\'envoi aux anomalies.');
      }
    } catch (err) {
      alert('Erreur réseau lors de l\'envoi aux anomalies.');
    } finally {
      setIsSendingAnomaly(false);
    }
  }

  // Navigation photos (Swipe / Drag / Clavier)
  const handleNextImage = () => {
    if (!selectedProduct || !selectedProduct.images || selectedProduct.images.length <= 1) return;
    setActiveImgIndex(prev => (prev + 1) % selectedProduct.images.length);
  };

  const handlePrevImage = () => {
    if (!selectedProduct || !selectedProduct.images || selectedProduct.images.length <= 1) return;
    setActiveImgIndex(prev => (prev - 1 + selectedProduct.images.length) % selectedProduct.images.length);
  };

  const touchStartXRef = React.useRef(0);
  const touchStartYRef = React.useRef(0);
  const isDraggingMouseRef = React.useRef(false);
  const mouseStartXRef = React.useRef(0);

  const handleTouchStart = (e) => {
    if (!e.touches || e.touches.length === 0) return;
    touchStartXRef.current = e.touches[0].clientX;
    touchStartYRef.current = e.touches[0].clientY;
  };

  const handleTouchEnd = (e) => {
    if (!e.changedTouches || e.changedTouches.length === 0) return;
    const diffX = e.changedTouches[0].clientX - touchStartXRef.current;
    const diffY = e.changedTouches[0].clientY - touchStartYRef.current;
    if (Math.abs(diffX) > 40 && Math.abs(diffX) > Math.abs(diffY)) {
      if (diffX < 0) {
        handleNextImage(); // Swipe Left -> Image Suivante
      } else {
        handlePrevImage(); // Swipe Right -> Image Precedente
      }
    }
  };

  const handleMouseDown = (e) => {
    if (e.target.closest('button')) return;
    isDraggingMouseRef.current = true;
    mouseStartXRef.current = e.clientX;
  };

  const handleMouseUp = (e) => {
    if (!isDraggingMouseRef.current) return;
    isDraggingMouseRef.current = false;
    const diffX = e.clientX - mouseStartXRef.current;
    if (Math.abs(diffX) > 45) {
      if (diffX < 0) {
        handleNextImage(); // Drag Left -> Next
      } else {
        handlePrevImage(); // Drag Right -> Back
      }
    }
  };

  // Clavier : fleches Gauche / Droite pour naviguer dans les photos
  useEffect(() => {
    if (!selectedProduct) return;
    const onKeyDown = (e) => {
      if (['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName)) return;
      if (e.key === 'ArrowRight') handleNextImage();
      if (e.key === 'ArrowLeft') handlePrevImage();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [selectedProduct, activeImgIndex]);

  // Open modal for a product
  function openProductModal(prod, autoOpenQa = false) {
    setSelectedProduct(prod);
    setSelectedSize(prod.sizes?.[0] || 'M');
    setActiveImgIndex(0);
    setEditTitle(prod.name || '');
    setEditPrice(prod.price || '');
    setQaDrawerOpen(false);
    setQaCandidates([]);
    setQaComment('');
    if (autoOpenQa) {
      fetchQaCandidates(prod);
    }
  }

  // Save updated title and price to WooCommerce
  async function handleSaveTitleAndPrice() {
    if (!selectedProduct) return;
    setIsSavingDetails(true);
    try {
      const res = await fetch('/api/qa/update_product_details', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pid: selectedProduct.id,
          name: editTitle,
          price: editPrice
        })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setToast('✅ Titre et Prix enregistrés avec succès !');
        setTimeout(() => setToast(''), 3500);
        setSelectedProduct(prev => ({ ...prev, name: editTitle, price: editPrice }));
        setProducts(prev => prev.map(p => p.id === selectedProduct.id ? { ...p, name: editTitle, price: editPrice } : p));
      } else {
        alert(data.detail || 'Erreur lors de la sauvegarde du titre/prix.');
      }
    } catch (err) {
      alert('Erreur réseau lors de la sauvegarde.');
    } finally {
      setIsSavingDetails(false);
    }
  }

  // Handle Admin PIN Unlock
  function handleAdminPinSubmit(e) {
    e.preventDefault();
    if (adminPinInput === '1234' || adminPinInput === 'bestbrand') {
      setIsAdmin(true);
      setQaMode(true);
      localStorage.setItem('bb_is_admin', 'true');
      setShowAdminPinModal(false);
      setAdminPinInput('');
      setToast('🔓 Mode Admin Déverrouillé avec succès !');
      setTimeout(() => setToast(''), 3500);
    } else {
      alert('❌ Code PIN incorrect.');
      setAdminPinInput('');
    }
  }

  function handleLogoutAdmin() {
    setIsAdmin(false);
    setQaMode(false);
    localStorage.removeItem('bb_is_admin');
    setToast('🔒 Mode Admin Verrouillé (Vue Client Active)');
    setTimeout(() => setToast(''), 3500);
  }

  // Add to Bag
  function handleAddToBag(prod, size) {
    if (!size) {
      alert('Veuillez sélectionner une taille.');
      return;
    }
    const cartItemId = `${prod.id}-${size}`;
    setCart(prev => {
      const existing = prev.find(item => item.cartItemId === cartItemId);
      if (existing) {
        return prev.map(item => 
          item.cartItemId === cartItemId ? { ...item, quantity: item.quantity + 1 } : item
        );
      } else {
        return [...prev, { cartItemId, product: prod, size, quantity: 1 }];
      }
    });

    setToast(`Ajouté au panier : ${prod.name.slice(0, 26)}... (${size})`);
    setTimeout(() => setToast(''), 3500);
    setIsCartOpen(true);
  }

  // Cart Qty updates
  function updateCartQty(cartItemId, delta) {
    setCart(prev => prev.map(item => {
      if (item.cartItemId === cartItemId) {
        const newQty = item.quantity + delta;
        return newQty > 0 ? { ...item, quantity: newQty } : null;
      }
      return item;
    }).filter(Boolean));
  }

  const totalCartCount = cart.reduce((acc, item) => acc + item.quantity, 0);
  const totalCartPrice = cart.reduce((acc, item) => acc + (parseFloat(item.product.price) * item.quantity), 0).toFixed(2);

  // WhatsApp Order Handler (with OpenGraph main image preview link)
  function handleWhatsAppOrder(customInfo = null) {
    if (cart.length === 0) return;
    const info = customInfo || codData;
    const firstItem = cart[0];
    const previewLink = `https://bestbrand007.com/p.php?id=${firstItem.product.id}`;

    const itemsList = cart.map((item, idx) =>
      `${idx + 1}. *${item.product.name}*\nSize: ${item.size} | Qty: ${item.quantity} | Price: ${item.product.price} MAD\nRef: ${item.product.sku}`
    ).join('\n\n');

    let msg = `${previewLink}\n\nSalam Best Brand! Bghit n-commander:\n\n${itemsList}\n\n*Total: ${totalCartPrice} MAD* (Cash on Delivery)`;
    
    if (info && info.fullName && info.phone) {
      msg += `\n\n*Client:* ${info.fullName}\n*Phone:* ${info.phone}\n*City:* ${info.city}\n*Address:* ${info.address || 'City center'}`;
    }

    const waUrl = `https://wa.me/${WHATSAPP_PHONE}?text=${encodeURIComponent(msg)}`;
    window.open(waUrl, '_blank');
  }

  // Express COD Form Submit Handler
  function handleCodSubmit(e) {
    e.preventDefault();
    if (!codData.fullName.trim() || !codData.phone.trim()) {
      alert('Veuillez renseigner votre nom et votre numéro de téléphone WhatsApp.');
      return;
    }

    const generatedId = 'BB-' + Math.floor(100000 + Math.random() * 900000);
    setOrderSuccess({
      orderId: generatedId,
      ...codData,
      total: totalCartPrice,
      itemsCount: totalCartCount
    });

    handleWhatsAppOrder(codData);
    setCart([]);
    setShowCodForm(false);
  }

  return (
    <div className="app-layout">
      {/* Toast Notification */}
      {toast && (
        <div className="toast-msg animate-slide-in">
          <CheckCircle2 size={20} color="#ffffff" />
          <span>{toast}</span>
        </div>
      )}

      {/* Top Banner Bar */}
      <div className="top-announcement-bar">
        <span>BEST BRAND • 100% AUTHENTIC • CASH ON DELIVERY ACROSS MOROCCO</span>
      </div>

      {/* Sticky Navigation Bar */}
      <header className="navbar-sticky glass-nav">
        <div className="container-max nav-inner">
          <div className="brand-logo" onClick={() => { setSelectedCategory('all'); setSearchQuery(''); }}>
            <img src="/logo.jpg" alt="BEST BRAND" className="brand-logo-img" />
            <h1>BEST BRAND</h1>
          </div>

          <nav>
            <ul className="nav-links">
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
                  className={selectedCategory === 'sneakers' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('sneakers')}
                >
                  SNEAKERS
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 't-shirts' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('t-shirts')}
                >
                  T-SHIRTS
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'hoodies' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('hoodies')}
                >
                  HOODIES
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'jackets' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('jackets')}
                >
                  JACKETS
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'vests' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('vests')}
                >
                  VESTS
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
                  className={selectedCategory === 'bags' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('bags')}
                >
                  BAGS
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'pants' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('pants')}
                >
                  PANTS
                </button>
              </li>
              <li>
                <button 
                  className={selectedCategory === 'chanclas' ? 'active' : ''} 
                  onClick={() => setSelectedCategory('chanclas')}
                >
                  CHANCLAS
                </button>
              </li>
            </ul>
          </nav>

          <div className="nav-actions">
            {/* Admin Controls (Visible only to Admin) */}
            {isAdmin ? (
              <>
                <button 
                  className={`qa-mode-btn ${qaMode ? 'active' : ''}`}
                  onClick={() => setQaMode(!qaMode)}
                  title="Activer/Désactiver le Mode QA & Retouche Photos"
                >
                  <Sparkles size={16} color={qaMode ? "#60a5fa" : "#94a3b8"} />
                  <span className="qa-btn-label">Mode QA {qaMode ? 'ON' : 'OFF'}</span>
                </button>

                <button 
                  className="btn-add-model"
                  onClick={() => handleOpenAddModel(selectedCategory)}
                  title="Ajouter un nouveau modèle manuellement"
                  style={{ padding: '0.45rem 1rem', fontSize: '0.8rem' }}
                >
                  <Plus size={15} />
                  <span>+ Nouveau Modèle</span>
                </button>

                <button 
                  className="btn-add-model btn-lens-admin"
                  onClick={() => handleOpenLensPicker(null)}
                  title="Scanner un article avec Google Lens (Caméra / Galerie)"
                  style={{ padding: '0.45rem 1rem', fontSize: '0.8rem', background: 'linear-gradient(135deg, #1e3a8a, #0284c7)' }}
                >
                  <Camera size={15} />
                  <span>📷 Scanner avec Lens</span>
                </button>

                <button 
                  className="anomalies-btn"
                  onClick={() => setShowAnomaliesModal(true)}
                  title="Rapport Anomalies Caisse (@CAISSE_ERRORS.txt)"
                >
                  <AlertTriangle size={16} color="#f59e0b" />
                  <span className="anomalies-btn-label">Anomalies</span>
                  {anomalies.length > 0 && <span className="anomalies-count-badge">{anomalies.length}</span>}
                </button>

                <button 
                  className="sync-smartbase-btn"
                  onClick={handleSyncSmartbase}
                  disabled={isSyncingSmartbase}
                  title="Synchroniser avec SmartBase GestCaisse (Arrivages & Stock)"
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '0.4rem',
                    padding: '0.45rem 0.9rem',
                    borderRadius: '8px',
                    background: 'linear-gradient(135deg, #10b981 0%, #059669 100%)',
                    color: '#ffffff',
                    border: 'none',
                    fontWeight: 600,
                    fontSize: '0.8rem',
                    cursor: isSyncingSmartbase ? 'not-allowed' : 'pointer',
                    boxShadow: '0 2px 8px rgba(16, 185, 129, 0.35)',
                    transition: 'all 0.2s ease'
                  }}
                >
                  <RefreshCw size={14} className={isSyncingSmartbase ? 'animate-spin' : ''} />
                  <span>{isSyncingSmartbase ? 'Sync en cours...' : '🔄 Sync SmartBase'}</span>
                </button>

                <button
                  className="admin-logout-btn"
                  onClick={handleLogoutAdmin}
                  title="Quitter le Mode Admin (Revenir à la vue client)"
                >
                  <Lock size={15} />
                  <span>Quitter Admin</span>
                </button>
              </>
            ) : null}

            {/* Hidden Direct Camera Input (Opens Rear Camera Directly) */}
            <input 
              type="file" 
              accept="image/*" 
              capture="environment" 
              ref={lensCameraInputRef} 
              style={{ display: 'none' }} 
              onChange={handleLensCapture} 
            />

            {/* Hidden Photo Library Input (Opens Gallery / Library) */}
            <input 
              type="file" 
              accept="image/*" 
              ref={lensGalleryInputRef} 
              style={{ display: 'none' }} 
              onChange={handleLensCapture} 
            />

            {/* Search Bar - Visible on Mobile & Desktop */}
            <div className="search-bar-wrap">
              <Search className="search-icon" size={16} />
              <input 
                type="text" 
                placeholder="Recherche nom, SKU, code-barres..." 
                className="search-input"
                value={searchQuery}
                onChange={e => setSearchQuery(e.target.value)}
              />
              {isAdmin && (
                <button 
                  type="button" 
                  className="lens-search-btn" 
                  title="Scanner avec Google Lens (Caméra / Galerie)"
                  onClick={() => handleOpenLensPicker(null)}
                >
                  <Camera size={15} />
                  <span className="lens-btn-text">Lens</span>
                </button>
              )}
            </div>

            {/* 3 Dyal Row (☰ Hamburger Menu Button) - Placed directly next to search bar on mobile */}
            <button 
              className="menu-toggle-btn"
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              aria-label="Menu des Collections"
              title="Menu des Collections"
            >
              {isMobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>

            {/* Theme Switcher Button */}
            <button 
              className="theme-toggle-btn" 
              onClick={toggleTheme} 
              aria-label={`Passer en mode ${theme === 'dark' ? 'clair' : 'sombre'}`}
              title={`Mode ${theme === 'dark' ? 'Clair' : 'Sombre'}`}
            >
              {theme === 'dark' ? <Sun size={19} /> : <Moon size={19} />}
            </button>

            {/* Favorites Basket Button */}
            <button
              className="cart-btn"
              onClick={() => setIsFavOpen(true)}
              aria-label="View Favorites"
              title="Favorites"
            >
              <Heart size={20} fill={favorites.length > 0 ? '#ef4444' : 'none'} color={favorites.length > 0 ? '#ef4444' : 'currentColor'} />
              {favorites.length > 0 && <span className="cart-count-badge" style={{ background: '#ef4444' }}>{favorites.length}</span>}
            </button>

            {/* Shopping Cart Button */}
            <button className="cart-btn" onClick={() => setIsCartOpen(true)} aria-label="View Shopping Bag">
              <ShoppingBag size={20} />
              {totalCartCount > 0 && <span className="cart-count-badge">{totalCartCount}</span>}
            </button>
          </div>
        </div>

        {/* Zalando-Style Row 2 Mobile Bar: ☰ Menu + Full-Width Search */}
        <div className="zalando-mobile-bar">
          <button
            type="button"
            className="zalando-hamburger-btn"
            onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
            aria-label="Browse by category"
          >
            {isMobileMenuOpen ? <X size={22} /> : <Menu size={22} />}
          </button>
          <div className="zalando-search-field">
            <input
              type="text"
              placeholder="Search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            {searchQuery ? (
              <button
                type="button"
                className="zalando-search-clear"
                onClick={() => setSearchQuery('')}
                aria-label="Clear search"
              >
                <X size={17} />
              </button>
            ) : (
              <Search size={19} className="zalando-search-ico" />
            )}
          </div>
        </div>
      </header>

      {/* Slide-over Favorites Drawer */}
      {isFavOpen && (
        <div className="mobile-drawer-overlay animate-fade-in" onClick={() => setIsFavOpen(false)}>
          <div className="mobile-drawer animate-slide-right" onClick={e => e.stopPropagation()}>
            <div className="drawer-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
                <Heart size={20} fill="#ef4444" color="#ef4444" />
                <h2 style={{ fontSize: '1.15rem', fontWeight: 800, margin: 0 }}>Favorites ({favorites.length})</h2>
              </div>
              <button className="modal-close-btn" onClick={() => setIsFavOpen(false)}>
                <X size={20} />
              </button>
            </div>

            {favorites.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '3.5rem 1rem', opacity: 0.7 }}>
                <Heart size={42} style={{ marginBottom: '0.75rem', opacity: 0.35 }} />
                <p style={{ fontWeight: 600, margin: '0 0 0.25rem' }}>No favorites yet</p>
                <p style={{ fontSize: '0.85rem', margin: 0 }}>Tap the heart icon on any product to save it here.</p>
              </div>
            ) : (
              <div className="fav-drawer-list">
                {products.filter(p => favorites.includes(p.id)).map(prod => (
                  <div key={prod.id} className="fav-drawer-item">
                    <img
                      src={prod.images[0] || '/logo.jpg'}
                      alt={prod.name}
                      className="fav-drawer-thumb"
                      onClick={() => {
                        setIsFavOpen(false);
                        openProductModal(prod);
                      }}
                    />
                    <div className="fav-drawer-info" onClick={() => {
                      setIsFavOpen(false);
                      openProductModal(prod);
                    }}>
                      <div className="fav-drawer-title">{prod.name}</div>
                      <div className="fav-drawer-price">{prod.price} MAD</div>
                    </div>
                    <button
                      type="button"
                      className="fav-drawer-remove"
                      onClick={(e) => toggleFavorite(prod.id, e)}
                      aria-label="Remove favorite"
                      title="Remove"
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Slide-over Browse by Category Drawer (Zalando Visual Grid + Children) */}
      {isMobileMenuOpen && (() => {
        const CATEGORY_GROUPS = [
          { id: 'all', label: 'All Releases', directCat: 'all', sampleCat: 'sneakers', children: [] },
          { id: 'clothing', label: 'Clothing', sampleCat: 't-shirts', children: ['t-shirts', 'hoodies', 'jackets', 'vests', 'pants', 'shorts', 'underwear'] },
          { id: 'shoes', label: 'Shoes', sampleCat: 'sneakers', children: ['sneakers', 'chanclas', 'kids-shoes'] },
          { id: 'tracksuits-sets', label: 'Tracksuits & Sets', sampleCat: 'tracksuits', children: ['tracksuits', 'summer-sets'] },
          { id: 'bags-travel', label: 'Bags & Travel', sampleCat: 'bags', children: ['bags', 'suitcases'] },
          { id: 'accessories', label: 'Accessories', sampleCat: 'caps', children: ['caps', 'socks', 'belts', 'watches'] },
          { id: 'perfumes', label: 'Perfumes', directCat: 'perfumes', sampleCat: 'perfumes', children: [] },
        ];

        const getGroupThumb = (catId) => {
          const fam = FAMILIES_19.find(f => f.id === catId);
          if (!fam) return products[0]?.images?.[0] || '/hero/hero-1.jpg';
          const match = products.find(p => productMatchesFamily(p, fam) && p.images && p.images.length > 0);
          return match?.images?.[0] || '/hero/hero-1.jpg';
        };

        const selectAndClose = (catId) => {
          setSelectedCategory(catId);
          setFilterFavOnly(false);
          setFilterNewOnly(false);
          setActiveDrawerGroup(null);
          setIsMobileMenuOpen(false);
          const catalogEl = document.getElementById('catalog-section');
          if (catalogEl) catalogEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
        };

        const currentGroup = CATEGORY_GROUPS.find(g => g.id === activeDrawerGroup);

        return (
          <div className="mobile-drawer-overlay animate-fade-in" onClick={() => { setIsMobileMenuOpen(false); setActiveDrawerGroup(null); }}>
            <div className="mobile-drawer animate-slide-right" onClick={e => e.stopPropagation()}>
              <div className="drawer-header">
                {currentGroup ? (
                  <button
                    type="button"
                    className="zalando-back-btn"
                    onClick={() => setActiveDrawerGroup(null)}
                  >
                    <ChevronLeft size={20} />
                    <span>{currentGroup.label}</span>
                  </button>
                ) : (
                  <h2 style={{ fontSize: '1.15rem', fontWeight: 800, margin: 0 }}>Browse by category</h2>
                )}
                <button className="modal-close-btn" onClick={() => { setIsMobileMenuOpen(false); setActiveDrawerGroup(null); }}>
                  <X size={20} />
                </button>
              </div>

              {/* Theme Toggle in Drawer */}
              <div className="drawer-theme-wrap">
                <button className="drawer-theme-btn" onClick={toggleTheme}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                    {theme === 'dark' ? <Sun size={18} color="#f59e0b" /> : <Moon size={18} color="#3b82f6" />}
                    <span style={{ fontWeight: 700, fontSize: '0.88rem' }}>
                      {theme === 'dark' ? 'Light Mode' : 'Dark Mode'}
                    </span>
                  </div>
                  <span className="drawer-theme-pill">{theme.toUpperCase()}</span>
                </button>
              </div>

              {/* Anomalies Entry: Admin Only */}
              {isAdmin && (
                <div className="drawer-anomalies-wrap">
                  <button 
                    className="drawer-anomalies-btn"
                    onClick={() => {
                      setIsMobileMenuOpen(false);
                      setShowAnomaliesModal(true);
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                      <AlertTriangle size={18} color="#f59e0b" />
                      <span style={{ fontWeight: 700 }}>Anomalies Caisse</span>
                    </div>
                    <span className="anomalies-pill">{anomalies.length}</span>
                  </button>
                </div>
              )}

              {/* Admin Lock / Access inside the 3-lines Drawer */}
              <div className="drawer-admin-wrap">
                {isAdmin ? (
                  <button
                    type="button"
                    className="drawer-theme-btn"
                    onClick={() => {
                      handleLogoutAdmin();
                      setIsMobileMenuOpen(false);
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                      <Lock size={17} color="#ef4444" />
                      <span style={{ fontWeight: 700, fontSize: '0.88rem' }}>Exit Admin Mode</span>
                    </div>
                    <span className="drawer-theme-pill" style={{ background: '#ef4444', color: '#fff' }}>ADMIN</span>
                  </button>
                ) : (
                  <button
                    type="button"
                    className="drawer-theme-btn"
                    onClick={() => {
                      setIsMobileMenuOpen(false);
                      setShowAdminPinModal(true);
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                      <Lock size={17} style={{ opacity: 0.7 }} />
                      <span style={{ fontWeight: 700, fontSize: '0.88rem' }}>Admin Access</span>
                    </div>
                    <ChevronRight size={16} style={{ opacity: 0.5 }} />
                  </button>
                )}
              </div>

              {/* Zalando-style Parent Categories Grid OR Children List */}
              {!currentGroup ? (
                <div className="zalando-cat-grid">
                  {CATEGORY_GROUPS.map(group => (
                    <button
                      key={group.id}
                      type="button"
                      className="zalando-cat-card"
                      onClick={() => {
                        if (group.directCat) {
                          selectAndClose(group.directCat);
                        } else {
                          setActiveDrawerGroup(group.id);
                        }
                      }}
                    >
                      <div className="zalando-cat-img-wrap">
                        <img
                          src={`/categories/${group.id}.jpg`}
                          alt={group.label}
                          loading="lazy"
                          onError={(e) => { e.currentTarget.src = getGroupThumb(group.sampleCat); }}
                        />
                      </div>
                      <span className="zalando-cat-label">{group.label}</span>
                    </button>
                  ))}
                </div>
              ) : (
                <div className="zalando-children-list">
                  {currentGroup.children.map(childId => {
                    const fam = FAMILIES_19.find(f => f.id === childId);
                    if (!fam) return null;
                    const count = familyCounts[fam.id] || 0;
                    return (
                      <button
                        key={fam.id}
                        type="button"
                        className={`zalando-child-row ${selectedCategory === fam.id ? 'active' : ''}`}
                        onClick={() => selectAndClose(fam.id)}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                          <img src={getGroupThumb(fam.id)} alt={fam.label} className="zalando-child-thumb" loading="lazy" />
                          <span style={{ fontWeight: 700 }}>{fam.label}</span>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                          {isAdmin && <span className="drawer-cat-count">{count}</span>}
                          <ChevronRight size={17} style={{ opacity: 0.55 }} />
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        );
      })()}

      {/* Nike / Under Armour Style Editorial Hero Slider */}
      <HeroSlider
        isAdmin={isAdmin}
        totalProducts={products.length}
        onSelectCategory={(catId) => {
          setSelectedCategory(catId);
          setFilterNewOnly(false);
        }}
      />

      {/* Main Content Area */}
      <main id="catalog-section" className="container-max">
        {/* Category Header & Filter Bar */}
        <div className="catalog-header-wrap">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
            <h2 className="catalog-heading" style={{ margin: 0 }}>
              {selectedCategory === 'all'
                ? "All Collections & Drops"
                : (() => {
                    const fam = FAMILIES_19.find(f => f.id === selectedCategory);
                    return fam ? `Men's ${fam.label}` : "Men's Performance Apparel";
                  })()}{isAdmin ? ` (${filteredProducts.length})` : ''}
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
          </div>

          <div className="filter-bar">
            <div className="category-tabs">
              <button 
                className={`cat-tab ${selectedCategory === 'all' && !filterNewOnly && !filterFavOnly ? 'active' : ''}`}
                onClick={() => { setSelectedCategory('all'); setFilterNewOnly(false); setFilterFavOnly(false); }}
              >
                All Items{isAdmin ? ` (${products.length})` : ''}
              </button>
              {favorites.length > 0 && (
                <button
                  className={`cat-tab ${filterFavOnly ? 'active' : ''}`}
                  onClick={() => { setFilterFavOnly(prev => !prev); setFilterNewOnly(false); }}
                  style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}
                >
                  <Heart size={13} fill={filterFavOnly ? 'currentColor' : '#ef4444'} color={filterFavOnly ? 'currentColor' : '#ef4444'} />
                  Favorites ({favorites.length})
                </button>
              )}
              {isAdmin && (
                <button
                  className={`cat-tab ${filterNewOnly ? 'active' : ''}`}
                  onClick={() => setFilterNewOnly(!filterNewOnly)}
                  style={{
                    background: filterNewOnly ? 'linear-gradient(135deg, #f59e0b 0%, #d97706 100%)' : 'rgba(245, 158, 11, 0.12)',
                    color: filterNewOnly ? '#000' : '#f59e0b',
                    borderColor: '#f59e0b',
                    fontWeight: '800'
                  }}
                  title="Afficher uniquement les modèles récemment ajoutés / synchronisés"
                >
                  ✨ Nouveaux Modèles ({newModelsCount})
                </button>
              )}
              {FAMILIES_19.map(fam => {
                const count = familyCounts[fam.id] || 0;
                return (
                  <button 
                    key={fam.id}
                    className={`cat-tab ${selectedCategory === fam.id ? 'active' : ''}`}
                    onClick={() => { setSelectedCategory(fam.id); setFilterFavOnly(false); }}
                  >
                    {fam.label}{isAdmin ? ` (${count})` : ''}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Active Mobile Merge Sticky Banner */}
        {activeMobileMergeSource && (
          <div className="active-merge-banner animate-fade-in">
            <div className="active-merge-info">
              <Link2 size={20} className="merge-pulse-icon" />
              <div>
                <strong>Mode Fusion 2 en 1 Actif :</strong>
                <span> Touchez le 2ème modèle à fusionner avec <em>"{activeMobileMergeSource.name.slice(0, 32)}..."</em></span>
              </div>
            </div>
            <button 
              type="button" 
              className="active-merge-cancel-btn" 
              onClick={() => setActiveMobileMergeSource(null)}
            >
              <X size={16} /> Annuler
            </button>
          </div>
        )}

        {/* Products Grid */}
        {loading ? (
          <div style={{ padding: '6rem 0', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <div style={{ display: 'inline-block', width: 40, height: 40, border: '3px solid rgba(255,255,255,0.1)', borderTopColor: '#ffffff', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
            <p style={{ marginTop: '1.25rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Connexion au catalogue live...</p>
          </div>
        ) : filteredProducts.length === 0 ? (
          <div style={{ padding: '6rem 0', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <Layers size={48} style={{ opacity: 0.3, marginBottom: '1rem' }} />
            <h3>Aucun produit trouvé</h3>
            <p style={{ color: 'var(--text-muted)' }}>Essayez de modifier votre recherche ou filtre.</p>
          </div>
        ) : (
          <>
          <div className="products-grid">
            {filteredProducts.slice(0, visibleCount).map((prod, idx) => (
              <div 
                key={prod.id} 
                className={`product-card ${dragOverPid === prod.id ? 'drop-target-active' : ''} ${dragSourceProduct?.id === prod.id ? 'drag-source-active' : ''} ${activeMobileMergeSource?.id === prod.id ? 'mobile-source-active' : ''}`}
                draggable={isAdmin || qaMode}
                onDragStart={(e) => {
                  if (!isAdmin && !qaMode) return;
                  setDragSourceProduct(prod);
                  e.dataTransfer.setData('text/plain', String(prod.id));
                  e.dataTransfer.effectAllowed = 'copyMove';
                }}
                onDragEnd={() => {
                  setDragSourceProduct(null);
                  setDragOverPid(null);
                }}
                onDragOver={(e) => {
                  if (!dragSourceProduct || dragSourceProduct.id === prod.id) return;
                  e.preventDefault();
                  e.dataTransfer.dropEffect = 'move';
                  if (dragOverPid !== prod.id) {
                    setDragOverPid(prod.id);
                  }
                }}
                onDragLeave={() => {
                  if (dragOverPid === prod.id) {
                    setDragOverPid(null);
                  }
                }}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOverPid(null);
                  if (dragSourceProduct && dragSourceProduct.id !== prod.id) {
                    initiateMerge(dragSourceProduct, prod);
                  }
                }}
                onClick={() => {
                  if (activeMobileMergeSource) {
                    if (activeMobileMergeSource.id !== prod.id) {
                      initiateMerge(activeMobileMergeSource, prod);
                    } else {
                      setActiveMobileMergeSource(null);
                    }
                    return;
                  }
                  openProductModal(prod);
                }}
              >
                {/* Visual Overlay when dragging over this card */}
                {dragOverPid === prod.id && (
                  <div className="card-drop-overlay animate-fade-in">
                    <Link2 size={32} />
                    <span>Déposer pour fusionner (2 en 1)</span>
                  </div>
                )}

                <div className="card-media">
                  <div className="card-badge">
                    {prod.isNew && (
                      <span className="badge-tag new-badge-mini" style={{
                        background: '#111827',
                        color: '#ffffff',
                        fontWeight: '800',
                        fontSize: '0.6rem',
                        padding: '2px 6px',
                        borderRadius: '4px',
                        letterSpacing: '0.06em',
                        lineHeight: 1.2,
                        boxShadow: '0 2px 6px rgba(0, 0, 0, 0.18)'
                      }}>
                        NEW
                      </span>
                    )}
                    {isAdmin && qaMode && prod.stockQty !== null && prod.stockQty !== undefined && (
                      <span
                        className="badge-tag"
                        style={{
                          background: prod.stockQty >= 1 ? 'rgba(16, 185, 129, 0.92)' : 'rgba(239, 68, 68, 0.92)',
                          color: '#ffffff',
                          fontWeight: '800',
                          fontSize: '0.68rem',
                          padding: '2px 7px',
                          borderRadius: '4px'
                        }}
                        title="Quantité totale en stock (SmartCaisse)"
                      >
                        QTY: {prod.stockQty}
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    className={`card-fav-btn ${favorites.includes(prod.id) ? 'active' : ''}`}
                    onClick={(e) => toggleFavorite(prod.id, e)}
                    aria-label={favorites.includes(prod.id) ? 'Remove from favorites' : 'Add to favorites'}
                    title={favorites.includes(prod.id) ? 'Remove from favorites' : 'Add to favorites'}
                  >
                    <Heart
                      size={18}
                      fill={favorites.includes(prod.id) ? '#ef4444' : 'none'}
                      color={favorites.includes(prod.id) ? '#ef4444' : '#52525b'}
                      strokeWidth={1.8}
                    />
                  </button>
                  <img 
                    src={prod.images[0] || 'https://images.unsplash.com/photo-1556906781-9a412961c28c?w=600&auto=format&fit=crop&q=80'} 
                    alt={prod.name}
                    className="card-img card-img-primary"
                    loading={idx < 8 ? 'eager' : 'lazy'}
                    decoding="async"
                    fetchPriority={idx < 4 ? 'high' : 'auto'}
                  />
                  {prod.images[1] && (
                    <img 
                      src={prod.images[1]} 
                      alt={`${prod.name} alternate view`}
                      className="card-img card-img-hover"
                      loading="lazy"
                      decoding="async"
                    />
                  )}
                </div>

                <div className="card-details">
                  <h3 className="card-title">{prod.name}</h3>
                  <div className="card-subtitle">
                    {prod.categories.some(c => c.includes('t-shirt') || c.includes('tshirt')) ? "Performance T-Shirt" : prod.categories.some(c => c.includes('sneaker')) ? "Sneakers & Footwear" : prod.categories.some(c => c.includes('bag')) ? "Backpack & Bag" : prod.categories.some(c => c.includes('vest') || c.includes('gilet')) ? "Performance Gilet / Vest" : prod.categories.some(c => c.includes('jacket')) ? "Performance Jacket / Doudoune" : "Sportswear"}
                  </div>

                  <div className="card-sizes-preview">
                    {prod.sizes && prod.sizes.length > 0 ? (
                      <>
                        {prod.sizes.slice(0, 3).map(s => {
                          const szQty = prod.stockSizes ? (prod.stockSizes[s] ?? prod.stockSizes[s.replace('.', ',')] ?? prod.stockSizes[s.replace(',', '.')]) : undefined;
                          return (
                            <span key={s} className="size-tag-mini">
                              {s}
                              {isAdmin && qaMode && szQty !== undefined && (
                                <strong style={{ marginLeft: '3px', color: szQty >= 1 ? '#10b981' : '#ef4444' }}>
                                  ({szQty})
                                </strong>
                              )}
                            </span>
                          );
                        })}
                        {prod.sizes.length > 3 && <span className="size-tag-mini">+{prod.sizes.length - 3}</span>}
                      </>
                    ) : (
                      <span className="size-tag-mini" style={{ color: 'var(--text-secondary)' }}>
                        Taille Unique{isAdmin && qaMode && prod.stockQty !== null && prod.stockQty !== undefined ? ` (${prod.stockQty})` : ''}
                      </span>
                    )}
                  </div>

                  <div className="card-price">
                    {prod.price} <span className="currency">MAD</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
          {visibleCount < filteredProducts.length && (
            <div ref={loadMoreRef} style={{ textAlign: 'center', padding: '2rem 0' }}>
              <button
                type="button"
                className="cat-tab"
                onClick={() => setVisibleCount(prev => Math.min(prev + 24, filteredProducts.length))}
                style={{ padding: '0.75rem 2rem', fontWeight: 700 }}
              >
                Afficher plus ({filteredProducts.length - visibleCount} restants)
              </button>
            </div>
          )}
          </>
        )}
      </main>

      {/* Detailed Product Modal */}
      {selectedProduct && (() => {
        const renderQaGalleryToolbar = (variantClass = '') => (
          <div className={`qa-gallery-toolbar ${variantClass} animate-fade-in`}>
            <button
              type="button"
              className="qa-btn-lens-camera"
              onClick={() => handleCardLensScan(selectedProduct)}
              disabled={lensScanning || qaActionLoading}
              title="Prendre en photo l'article physique avec la caméra du téléphone et chercher 10 angles avec Google Lens"
            >
              <Camera size={16} />
              <span>{lensScanning ? 'Scan Lens en cours...' : 'Scanner avec Lens (Caméra)'}</span>
            </button>

            <button
              className="qa-btn-search-google"
              onClick={() => fetchQaCandidates(selectedProduct)}
              disabled={qaLoading || qaActionLoading}
            >
              <ImagePlus size={16} />
              <span>{qaLoading ? 'Recherche Google en cours...' : '+ Chercher Photo (Google)'}</span>
            </button>

            <button
              className="qa-btn-whiten-toolbar"
              onClick={() => handleWhitenStudio(selectedProduct.images[activeImgIndex], activeImgIndex)}
              disabled={qaActionLoading || !selectedProduct.images[activeImgIndex]}
              title="Convertir le fond gris studio (Nike/Adidas) en fond blanc pur HD sans rendre la photo floue"
            >
              <Sparkles size={15} />
              <span>{qaActionLoading ? 'Traitement...' : 'Fond Gris → Blanc HD'}</span>
            </button>

            <button
              className="qa-btn-rembg-toolbar"
              onClick={() => handleRemoveBackground(selectedProduct.images[activeImgIndex], activeImgIndex)}
              disabled={qaActionLoading || !selectedProduct.images[activeImgIndex]}
              title="Detourer l'image active avec l'IA HD (Supprimer l'arriere-plan)"
            >
              <Wand2 size={15} />
              <span>{qaActionLoading ? 'Detourage...' : 'Détourer (Enlever Fond)'}</span>
            </button>

            <button
              className="qa-btn-resize-toolbar"
              onClick={() => handleResizeStudio(selectedProduct.images[activeImgIndex], activeImgIndex)}
              disabled={qaActionLoading || !selectedProduct.images[activeImgIndex]}
              title="Ajuster et centrer l'image active sur fond blanc studio 1200x1200px (Sans IA)"
            >
              <Crop size={15} />
              <span>{qaActionLoading ? 'Ajustement...' : 'Resize Studio (1200x1200)'}</span>
            </button>

            <button
              className="qa-btn-fillbox-toolbar"
              onClick={() => handleFillBox(selectedProduct.images[activeImgIndex], activeImgIndex)}
              disabled={qaActionLoading || !selectedProduct.images[activeImgIndex]}
              title="Ajuster en plein cadre 100% sans bordures blanches (Zoom Plein Box)"
            >
              <Maximize2 size={15} />
              <span>{qaActionLoading ? 'Cadrage...' : 'Plein Cadre (Remplir Box)'}</span>
            </button>

            <label 
              className={`qa-btn-upload-file ${isDraggingFile ? 'active-drop' : ''}`}
              onDragOver={(e) => {
                if (e.dataTransfer.types.includes('Files')) {
                  e.preventDefault();
                  e.stopPropagation();
                  setIsDraggingFile(true);
                }
              }}
              onDragLeave={(e) => {
                e.preventDefault();
                e.stopPropagation();
                setIsDraggingFile(false);
              }}
              onDrop={(e) => {
                if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                  e.preventDefault();
                  e.stopPropagation();
                  setIsDraggingFile(false);
                  handleCustomFileUpload(e.dataTransfer.files[0]);
                }
              }}
            >
              <UploadCloud size={15} />
              <span>📁 Importer Image (PC)</span>
              <input 
                type="file" 
                accept="image/*" 
                style={{ display: 'none' }}
                onChange={handleCustomFileUpload}
              />
            </label>

            <button
              type="button"
              className="qa-btn-merge-toolbar"
              onClick={() => {
                toggleMobileMerge(selectedProduct);
                setSelectedProduct(null);
              }}
              title="Fusionner ce modèle avec un autre en 2-en-1"
            >
              <Link2 size={15} />
              <span>🔗 Fusionner avec un autre modèle (2 en 1)</span>
            </button>
          </div>
        );

        return (
        <div className="modal-overlay" onClick={() => setSelectedProduct(null)}>
          <div className="modal-container animate-fade-in" onClick={e => e.stopPropagation()}>
            <button className="modal-close-btn" onClick={() => setSelectedProduct(null)}>
              <X size={20} />
            </button>

            <div className="modal-grid">
              <div className="modal-gallery">
                <div 
                  className={`main-preview-img-wrap ${isDraggingFile ? 'file-drag-active' : ''}`} 
                  style={{ position: 'relative', cursor: selectedProduct.images.length > 1 ? 'grab' : 'default', userSelect: 'none' }}
                  onTouchStart={handleTouchStart}
                  onTouchEnd={handleTouchEnd}
                  onMouseDown={handleMouseDown}
                  onMouseUp={handleMouseUp}
                  onDragOver={(e) => {
                    if (!qaMode) return;
                    if (e.dataTransfer.types.includes('Files')) {
                      e.preventDefault();
                      e.stopPropagation();
                      setIsDraggingFile(true);
                    }
                  }}
                  onDragLeave={(e) => {
                    if (!qaMode) return;
                    e.preventDefault();
                    e.stopPropagation();
                    setIsDraggingFile(false);
                  }}
                  onDrop={(e) => {
                    if (!qaMode) return;
                    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                      e.preventDefault();
                      e.stopPropagation();
                      setIsDraggingFile(false);
                      handleCustomFileUpload(e.dataTransfer.files[0]);
                    }
                  }}
                >
                  {isDraggingFile && (
                    <div className="modal-file-drop-overlay animate-fade-in">
                      <UploadCloud size={48} color="#3b82f6" />
                      <span className="drop-overlay-title">Déposer la photo du PC ici</span>
                      <span className="drop-overlay-sub">Formatage automatique 1200x1200px Studio HD</span>
                    </div>
                  )}
                  <img 
                    src={selectedProduct.images[activeImgIndex] || selectedProduct.images[0] || 'https://images.unsplash.com/photo-1556906781-9a412961c28c?w=600&auto=format&fit=crop&q=80'} 
                    alt={selectedProduct.name}
                    className="main-preview-img"
                  />
                  {/* Actions QA sur la photo principale : Uniquement Supprimer */}
                  {qaMode && selectedProduct.images.length > 0 && (
                    <div className="qa-main-img-overlay-actions">
                      <button
                        className="qa-delete-main-btn"
                        onClick={() => handleDeleteImage(selectedProduct.images[activeImgIndex] || selectedProduct.images[0], activeImgIndex)}
                        title="Supprimer cette photo du produit"
                        disabled={qaActionLoading}
                      >
                        <Trash2 size={13} /> Supprimer
                      </button>
                    </div>
                  )}
                </div>

                {/* En Mode Client : Indicateurs discrets de swipe/slide style Puma */}
                {!qaMode && selectedProduct.images.length > 1 && (
                  <div className="puma-carousel-indicators">
                    {selectedProduct.images.map((_, i) => (
                      <button
                        key={i}
                        type="button"
                        className={`puma-indicator-segment ${activeImgIndex === i ? 'active' : ''}`}
                        onClick={() => setActiveImgIndex(i)}
                        aria-label={`Photo ${i + 1}`}
                      />
                    ))}
                  </div>
                )}

                {/* Thumbnails row avec Drag & Drop et reorganisation */}
                {selectedProduct.images.length > 0 && (
                  <div className="thumbnail-row">
                    {selectedProduct.images.map((imgUrl, idx) => (
                      <div 
                        key={idx} 
                        className={`thumb-item-wrap ${draggedImgIdx === idx ? 'dragging' : ''} ${dragOverIdx === idx ? 'drag-over' : ''}`}
                        draggable={qaMode}
                        onDragStart={(e) => {
                          if (!qaMode) return;
                          e.dataTransfer.setData('text/plain', String(idx));
                          e.dataTransfer.effectAllowed = 'move';
                          setDraggedImgIdx(idx);
                        }}
                        onDragEnter={(e) => {
                          e.preventDefault();
                          if (draggedImgIdx !== null && draggedImgIdx !== idx) {
                            setDragOverIdx(idx);
                          }
                        }}
                        onDragOver={(e) => {
                          e.preventDefault();
                          e.dataTransfer.dropEffect = 'move';
                        }}
                        onDragLeave={() => {
                          if (dragOverIdx === idx) setDragOverIdx(null);
                        }}
                        onDrop={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          let from = draggedImgIdx;
                          const rawData = e.dataTransfer.getData('text/plain');
                          if (rawData !== '' && !isNaN(rawData)) {
                            from = parseInt(rawData, 10);
                          }
                          handleDropReorder(idx, from);
                          setDragOverIdx(null);
                        }}
                        title={qaMode ? "Glisser-déposer pour changer l'ordre (Déplacer en 1ère)" : ""}
                      >
                        <button 
                          type="button"
                          className={`thumb-btn ${activeImgIndex === idx ? 'active' : ''}`}
                          onClick={() => setActiveImgIndex(idx)}
                        >
                          <img src={imgUrl} alt={`Thumbnail ${idx + 1}`} draggable={false} />
                          {idx === 0 && <span className="thumb-cover-badge">1ère</span>}
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                {/* Mode QA Toolbar (Mobile Only - untouched on phone) */}
                {qaMode && renderQaGalleryToolbar('qa-gallery-toolbar--mobile')}
              </div>

              {/* Colonne Droite: Info Produit & Options */}
              <div className="modal-info-col">
                {isAdmin && qaMode ? (
                  /* =================================================== */
                  /* MODE ADMIN QA : EXACTEMENT KIF KANAT SANS MODIF     */
                  /* =================================================== */
                  <div className="qa-admin-panel-wrap animate-fade-in">
                    <div className="qa-edit-details-box">
                      <div className="qa-edit-header">
                        <span className="qa-edit-badge">✏️ Modification Rapide Titre & Prix</span>
                      </div>

                      <div className="qa-input-group">
                        <label>Nom du Produit (Titre) :</label>
                        <input 
                          type="text" 
                          className="qa-input-text" 
                          value={editTitle} 
                          onChange={e => setEditTitle(e.target.value)}
                          placeholder="Titre du produit..."
                        />
                      </div>

                      <div className="qa-input-group" style={{ marginTop: '0.5rem' }}>
                        <label>Prix (MAD) :</label>
                        <div className="qa-price-row">
                          <input 
                            type="text" 
                            className="qa-input-text qa-input-price" 
                            value={editPrice} 
                            onChange={e => setEditPrice(e.target.value)}
                            placeholder="250.00"
                          />
                          <button 
                            className="qa-btn-save-details"
                            onClick={handleSaveTitleAndPrice}
                            disabled={isSavingDetails}
                          >
                            <Save size={14} />
                            <span>{isSavingDetails ? 'Enregistrement...' : 'Enregistrer Titre & Prix'}</span>
                          </button>
                        </div>
                      </div>

                      {/* Section Signaler comme Anomalie Caisse */}
                      <div className="qa-anomaly-box animate-fade-in" style={{ marginTop: '1rem' }}>
                        <div className="qa-anomaly-header">
                          <AlertTriangle size={15} color="#f59e0b" />
                          <span>Signaler comme Anomalie Caisse (GestCaisse)</span>
                        </div>
                        <p className="qa-anomaly-hint">
                          Si cet article est mal classé en caisse (ex: T-shirt ou Veste dans Capotcha), écrivez la raison ci-dessous pour le masquer du site et l'enregistrer dans le rapport anomalies.
                        </p>
                        <div className="qa-anomaly-form">
                          <input
                            type="text"
                            className="qa-anomaly-comment-input"
                            placeholder="Raison / Commentaire (ex: C'est un T-Shirt Asics, pas un Hoodie)..."
                            value={anomalyComment}
                            onChange={e => setAnomalyComment(e.target.value)}
                            onKeyDown={e => {
                              if (e.key === 'Enter') handleSendToAnomalies();
                            }}
                          />
                          <button
                            className="qa-btn-send-to-anomaly"
                            onClick={handleSendToAnomalies}
                            disabled={isSendingAnomaly}
                            title="Envoyer aux anomalies et retirer du catalogue public"
                          >
                            <AlertTriangle size={14} />
                            <span>{isSendingAnomaly ? 'Envoi...' : 'Envoyer aux Anomalies'}</span>
                          </button>
                        </div>
                      </div>

                      {/* Spécifications SKU & Barcode pour l'admin */}
                      {/* Spécifications SKU & Barcode pour l'admin */}
                      <div className="sku-spec-row" style={{ marginTop: '1.25rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.4rem' }}>
                        <span className="spec-label">
                          RÉFÉRENCE STYLE (SKU){selectedProduct.all_skus && selectedProduct.all_skus.length > 1 ? ` (${selectedProduct.all_skus.length} FUSIONNÉS)` : ''} :
                        </span>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem', alignItems: 'center' }}>
                          {selectedProduct.all_skus && selectedProduct.all_skus.length > 1 ? (
                            selectedProduct.all_skus.map((s, idx) => (
                              <span key={idx} className="spec-code" style={{
                                background: 'rgba(59, 130, 246, 0.14)',
                                color: '#60a5fa',
                                border: '1px solid rgba(59, 130, 246, 0.35)',
                                fontWeight: '800',
                                letterSpacing: '0.3px',
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '4px'
                              }}>
                                <span style={{ fontSize: '0.65rem', opacity: 0.7 }}>SKU {idx + 1}:</span> {s}
                              </span>
                            ))
                          ) : (
                            <span className="spec-code">{selectedProduct.all_skus?.[0] || selectedProduct.sku}</span>
                          )}
                        </div>
                      </div>

                      {/* Spécification Code-barres GestCaisse avec édition/ajout manuel */}
                      <div className="sku-spec-row" style={{ marginTop: '0.6rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', background: 'rgba(255,255,255,0.02)', padding: '0.5rem 0.75rem', borderRadius: '6px', border: '1px solid rgba(255,255,255,0.06)' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                          <Barcode size={15} color="#10b981" />
                          <span className="spec-label" style={{ fontWeight: '700', fontSize: '0.78rem' }}>
                            CODE-BARRES GESTCAISSE{selectedProduct.barcodes && selectedProduct.barcodes.length > 1 ? ` (${selectedProduct.barcodes.length})` : ''} :
                          </span>
                        </div>

                        {editingBarcodePid === selectedProduct.id ? (
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                            <input 
                              type="text"
                              className="add-model-input"
                              style={{ padding: '0.2rem 0.5rem', fontSize: '0.8rem', width: '150px', height: '28px', border: '1px solid #10b981' }}
                              placeholder="9992026..."
                              value={barcodeInputValue}
                              onChange={e => setBarcodeInputValue(e.target.value)}
                              onKeyDown={e => { if (e.key === 'Enter') handleSaveBarcode(selectedProduct); }}
                              autoFocus
                            />
                            <button 
                              type="button"
                              style={{ background: '#10b981', color: '#fff', border: 'none', padding: '0.25rem 0.55rem', borderRadius: '4px', fontSize: '0.75rem', cursor: 'pointer', fontWeight: 'bold' }}
                              onClick={() => handleSaveBarcode(selectedProduct)}
                              disabled={isSavingBarcode}
                              title="Enregistrer le code-barres"
                            >
                              {isSavingBarcode ? '...' : '✓'}
                            </button>
                            <button 
                              type="button"
                              style={{ background: '#475569', color: '#fff', border: 'none', padding: '0.25rem 0.45rem', borderRadius: '4px', fontSize: '0.75rem', cursor: 'pointer' }}
                              onClick={() => setEditingBarcodePid(null)}
                              title="Annuler"
                            >
                              ✕
                            </button>
                          </div>
                        ) : (
                          <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
                            {selectedProduct.barcodes && selectedProduct.barcodes.length > 0 ? (
                              selectedProduct.barcodes.map((bc, idx) => {
                                let sizeTag = '';
                                if (selectedProduct.sizeDetails) {
                                  const matchSz = Object.keys(selectedProduct.sizeDetails).find(sz => selectedProduct.sizeDetails[sz]?.barcode === bc);
                                  if (matchSz) sizeTag = ` (${matchSz})`;
                                }
                                return (
                                  <span key={idx} className="spec-code" style={{ 
                                    color: '#10b981', 
                                    background: 'rgba(16, 185, 129, 0.12)', 
                                    border: '1px solid rgba(16, 185, 129, 0.3)', 
                                    letterSpacing: '0.5px', 
                                    fontFamily: 'monospace', 
                                    fontWeight: '700' 
                                  }}>
                                    {bc}{sizeTag}
                                  </span>
                                );
                              })
                            ) : (
                              <span className="spec-code" style={{ color: '#94a3b8' }}>Non renseigné</span>
                            )}
                            <button
                              type="button"
                              style={{
                                background: 'transparent',
                                border: '1px solid #3b82f6',
                                color: '#3b82f6',
                                borderRadius: '4px',
                                padding: '0.2rem 0.5rem',
                                fontSize: '0.72rem',
                                fontWeight: '600',
                                cursor: 'pointer',
                                display: 'flex',
                                alignItems: 'center',
                                gap: '3px'
                              }}
                              onClick={() => {
                                setEditingBarcodePid(selectedProduct.id);
                                setBarcodeInputValue(selectedProduct.barcodes && selectedProduct.barcodes.length > 0 ? selectedProduct.barcodes[0] : '');
                              }}
                              title="Ajouter ou modifier le code-barres pour la caisse"
                            >
                              <Edit3 size={11} />
                              {selectedProduct.barcodes && selectedProduct.barcodes.length > 0 ? 'Modifier' : '+ Ajouter'}
                            </button>
                          </div>
                        )}
                      </div>

                      {/* Spécification Quantité Stock Caisse (Admin Only) */}
                      <div className="sku-spec-row" style={{ marginTop: '0.55rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: 'rgba(16, 185, 129, 0.06)', padding: '0.45rem 0.75rem', borderRadius: '6px', border: '1px solid rgba(16, 185, 129, 0.2)' }}>
                        <span className="spec-label" style={{ fontWeight: '700', fontSize: '0.78rem' }}>📦 QUANTITÉ EN STOCK (CAISSE) :</span>
                        <span className="spec-code" style={{
                          color: (selectedProduct.stockQty || 0) >= 1 ? '#10b981' : '#ef4444',
                          background: (selectedProduct.stockQty || 0) >= 1 ? 'rgba(16, 185, 129, 0.14)' : 'rgba(239, 68, 68, 0.14)',
                          border: (selectedProduct.stockQty || 0) >= 1 ? '1px solid rgba(16, 185, 129, 0.35)' : '1px solid rgba(239, 68, 68, 0.35)',
                          fontWeight: '800'
                        }}>
                          {selectedProduct.stockQty !== null && selectedProduct.stockQty !== undefined ? `${selectedProduct.stockQty} pcs` : 'Non suivi'}
                        </span>
                      </div>

                      {/* Tailles originales & quantités pour l'admin */}
                      <div className="modal-size-section" style={{ marginTop: '1.25rem' }}>
                        <div className="size-header">
                          <span>Tailles & Quantités en Stock (GestCaisse) :</span>
                        </div>
                        <div className="sizes-grid" style={{ marginTop: '0.5rem' }}>
                          {(() => {
                            const stockKeys = selectedProduct.stockSizes ? Object.keys(selectedProduct.stockSizes).filter(k => k !== 'Unique') : [];
                            const mergedSizes = Array.from(new Set([...(selectedProduct.sizes || []), ...stockKeys]));
                            if (mergedSizes.length === 0) {
                              return (
                                <button className="size-btn active">
                                  Taille Unique {selectedProduct.stockQty !== null && selectedProduct.stockQty !== undefined ? `(${selectedProduct.stockQty})` : ''}
                                </button>
                              );
                            }
                            return mergedSizes.map(size => {
                              const szQty = selectedProduct.stockSizes ? (selectedProduct.stockSizes[size] ?? selectedProduct.stockSizes[size.replace('.', ',')] ?? selectedProduct.stockSizes[size.replace(',', '.')]) : undefined;
                              const isZero = szQty !== undefined && szQty <= 0;
                              return (
                                <button
                                  key={size}
                                  className={`size-btn ${selectedSize === size ? 'active' : ''}`}
                                  style={isZero ? { opacity: 0.55, borderColor: 'rgba(239, 68, 68, 0.45)' } : {}}
                                  onClick={() => setSelectedSize(size)}
                                >
                                  <span>{size}</span>
                                  {szQty !== undefined && (
                                    <span style={{
                                      marginLeft: '5px',
                                      fontSize: '0.75em',
                                      fontWeight: '800',
                                      color: szQty >= 1 ? '#10b981' : '#ef4444'
                                    }}>
                                      ({szQty})
                                    </span>
                                  )}
                                </button>
                              );
                            });
                          })()}
                        </div>
                      </div>

                      {/* Outils Photo & Studio IA (PC / Desktop uniquement - sous les tailles) */}
                      {qaMode && (
                        <div className="qa-desktop-tools-section">
                          <div className="size-header" style={{ marginBottom: '0.45rem' }}>
                            <span>🛠️ Outils Photo & Studio IA :</span>
                          </div>
                          {renderQaGalleryToolbar('qa-gallery-toolbar--desktop')}
                        </div>
                      )}
                    </div>
                  </div>
                ) : (
                  /* =================================================== */
                  /* VUE CLIENT : STYLE PUMA CLEAN & USER FRIENDLY       */
                  /* =================================================== */
                  <div className="client-view-panel-wrap animate-fade-in">
                    <h2 className="modal-title">{selectedProduct.name}</h2>
                    <div className="puma-price-row">
                      <div className="modal-price">
                        {selectedProduct.price} <span className="currency">MAD</span>
                      </div>
                      <span className="puma-tax-label">(Prix incl. TVA • Paiement Sécurisé à la Livraison)</span>
                    </div>

                    {/* SKU & Caisse Badges */}
                    <div className="modal-specs-bar">
                      <div className="spec-item">
                        <span className="spec-label">SKU STYLE :</span>
                        <span className="spec-value">{selectedProduct.sku}</span>
                      </div>

                    </div>

                    {/* Tailles Smooth Capsules (Style Puma / Under Armour) */}
                    <div className="modal-size-section">
                      <div className="size-header-row">
                        <span className="size-label">Size</span>
                        <button 
                          type="button" 
                          className="size-guide-btn" 
                          onClick={() => alert("Guide des Tailles : S (88-96cm) | M (96-104cm) | L (104-112cm) | XL (112-124cm) | XXL (124-136cm)")}
                        >
                          Size & Fit Guide
                        </button>
                      </div>
                      <div className="sizes-pills-grid">
                        {selectedProduct.sizes && selectedProduct.sizes.length > 0 ? (
                          selectedProduct.sizes.map(size => (
                            <button
                              key={size}
                              type="button"
                              className={`size-capsule-btn ${selectedSize === size ? 'active' : ''}`}
                              onClick={() => setSelectedSize(size)}
                            >
                              {size}
                            </button>
                          ))
                        ) : (
                          <button type="button" className="size-capsule-btn active">Taille Unique</button>
                        )}
                      </div>
                    </div>

                    <div className="modal-actions-stack">
                      <button 
                        className="btn-primary" 
                        style={{ width: '100%', padding: '1.1rem' }}
                        onClick={() => {
                          handleAddToBag(selectedProduct, selectedSize);
                          setSelectedProduct(null);
                        }}
                      >
                        AJOUTER AU PANIER • {selectedProduct.price} MAD
                      </button>

                      <button 
                        className="btn-whatsapp" 
                        style={{ width: '100%', padding: '1rem' }}
                        onClick={() => {
                          const previewLink = `https://bestbrand007.com/p.php?id=${selectedProduct.id}`;
                          const msg = `${previewLink}\n\nSalam Best Brand! Bghit n-commander:\n\n*${selectedProduct.name}*\nSize: ${selectedSize}\nPrice: ${selectedProduct.price} MAD\nRef: ${selectedProduct.sku}`;
                          window.open(`https://wa.me/${WHATSAPP_PHONE}?text=${encodeURIComponent(msg)}`, '_blank');
                        }}
                      >
                        <MessageCircle size={18} /> ORDER DIRECTLY ON WHATSAPP
                      </button>
                    </div>

                    <div className="modal-guarantees">
                      <div className="guarantee-item">
                        <ShieldCheck size={18} />
                        <span>Produit 100% Authentique Certifié</span>
                      </div>
                      <div className="guarantee-item">
                        <Truck size={18} />
                        <span>Livraison Express Partout au Maroc (24h à 48h)</span>
                      </div>
                      <div className="guarantee-item">
                        <RotateCcw size={18} />
                        <span>Paiement Sécurisé à la Livraison (Cash on Delivery)</span>
                      </div>
                    </div>
                  </div>
                )}

              </div>
            </div>
          </div>
        </div>
        );
      })()}

      {/* Shopping Bag Slide-Over Drawer */}
      {isCartOpen && (
        <div className="cart-drawer-overlay animate-fade-in" onClick={() => setIsCartOpen(false)}>
          <div className="cart-drawer animate-slide-right" onClick={e => e.stopPropagation()}>
            <div className="cart-header">
              <h2>MY BAG ({totalCartCount})</h2>
              <button className="modal-close-btn" onClick={() => setIsCartOpen(false)}>
                <X size={20} />
              </button>
            </div>

            <div className="cart-body">
              {cart.length === 0 ? (
                <div className="empty-cart-view">
                  <ShoppingBag size={48} style={{ opacity: 0.3, marginBottom: '1rem' }} />
                  <p>Your bag is currently empty.</p>
                  <button 
                    className="btn-secondary" 
                    style={{ marginTop: '1rem' }}
                    onClick={() => setIsCartOpen(false)}
                  >
                    Explore Collections
                  </button>
                </div>
              ) : (
                <div className="cart-items-list">
                  {cart.map(item => (
                    <div key={item.cartItemId} className="cart-item">
                      <img 
                        src={item.product.images[0]} 
                        alt={item.product.name}
                        className="cart-item-img"
                      />
                      <div className="cart-item-info">
                        <h4>{item.product.name}</h4>
                        <div className="cart-item-meta">
                          <span>Size: <strong>{item.size}</strong></span>
                          {isAdmin && (
                            <>
                              <span>•</span>
                              <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{item.product.sku}</span>
                            </>
                          )}
                        </div>
                        <div className="cart-item-price">
                          {(parseFloat(item.product.price) * item.quantity).toFixed(2)} MAD
                        </div>
                        <div className="cart-item-qty">
                          <button type="button" onClick={() => updateCartQty(item.cartItemId, -1)} aria-label="Decrease quantity"><Minus size={14} /></button>
                          <span>{item.quantity}</span>
                          <button type="button" onClick={() => updateCartQty(item.cartItemId, 1)} aria-label="Increase quantity"><Plus size={14} /></button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Order Confirmation Screen */}
            {orderSuccess ? (
              <div className="cart-footer order-success-banner">
                <CheckCircle2 size={36} color="#10b981" />
                <h3>ORDER CONFIRMED!</h3>
                <p>Order ID: <strong>{orderSuccess.orderId}</strong></p>
                <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0.5rem 0' }}>
                  Thank you <strong>{orderSuccess.fullName}</strong>! Our team will contact you at <strong>{orderSuccess.phone}</strong> to confirm delivery to <strong>{orderSuccess.city}</strong>.
                </p>
                <button 
                  className="btn-primary" 
                  style={{ width: '100%', marginTop: '0.75rem' }}
                  onClick={() => {
                    setOrderSuccess(null);
                    setIsCartOpen(false);
                  }}
                >
                  CONTINUE SHOPPING
                </button>
              </div>
            ) : cart.length > 0 && (
              <div className="cart-footer">
                <div className="cart-subtotal-row">
                  <span>Estimated Subtotal:</span>
                  <strong>{totalCartPrice} MAD</strong>
                </div>

                {showCodForm ? (
                  <form onSubmit={handleCodSubmit} className="cod-form-container">
                    <div className="cod-form-header">
                      <h3><Truck size={18} /> CASH ON DELIVERY</h3>
                    </div>

                    <div className="cod-input-group">
                      <label>Full Name *</label>
                      <input 
                        type="text" 
                        required 
                        placeholder="Ex: Mohamed Alami" 
                        className="cod-input"
                        value={codData.fullName}
                        onChange={e => setCodData({ ...codData, fullName: e.target.value })}
                      />
                    </div>

                    <div className="cod-input-group">
                      <label>Phone / WhatsApp *</label>
                      <input 
                        type="tel" 
                        required 
                        placeholder="Ex: 06 12 34 56 78" 
                        className="cod-input"
                        value={codData.phone}
                        onChange={e => setCodData({ ...codData, phone: e.target.value })}
                      />
                    </div>

                    <div className="cod-input-group">
                      <label>City *</label>
                      <select 
                        className="cod-select"
                        value={codData.city}
                        onChange={e => setCodData({ ...codData, city: e.target.value })}
                      >
                        <option value="Casablanca">Casablanca</option>
                        <option value="Rabat">Rabat</option>
                        <option value="Marrakech">Marrakech</option>
                        <option value="Tanger">Tanger</option>
                        <option value="Fès">Fès</option>
                        <option value="Agadir">Agadir</option>
                        <option value="Meknès">Meknès</option>
                        <option value="Oujda">Oujda</option>
                        <option value="Kénitra">Kénitra</option>
                        <option value="Tétouan">Tétouan</option>
                        <option value="Other city">Other city</option>
                      </select>
                    </div>

                    <div className="cod-input-group">
                      <label>Delivery Address</label>
                      <input 
                        type="text" 
                        placeholder="Neighborhood, Street, Apartment..." 
                        className="cod-input"
                        value={codData.address}
                        onChange={e => setCodData({ ...codData, address: e.target.value })}
                      />
                    </div>

                    <button 
                      type="submit" 
                      className="btn-primary" 
                      style={{ width: '100%', padding: '1rem', marginTop: '0.5rem' }}
                    >
                      <CheckCircle2 size={18} /> CONFIRM ORDER • {totalCartPrice} MAD
                    </button>

                    <button 
                      type="button" 
                      className="btn-cod" 
                      style={{ width: '100%', padding: '0.7rem' }}
                      onClick={() => setShowCodForm(false)}
                    >
                      <ArrowLeft size={16} /> Back to options
                    </button>
                  </form>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <button 
                      className="btn-whatsapp" 
                      style={{ width: '100%', padding: '1.05rem' }}
                      onClick={() => handleWhatsAppOrder()}
                    >
                      <MessageCircle size={20} /> ORDER ON WHATSAPP
                    </button>

                    <button 
                      className="btn-cod" 
                      style={{ width: '100%', padding: '0.95rem' }}
                      onClick={() => setShowCodForm(true)}
                    >
                      <Truck size={18} /> PAIEMENT À LA LIVRAISON (FORMULAIRE)
                    </button>

                    <button 
                      className="btn-secondary" 
                      style={{ width: '100%', padding: '0.65rem', fontSize: '0.78rem', color: 'var(--text-muted)', border: 'none' }}
                      onClick={() => {
                        window.location.href = 'https://ghostwhite-chamois-737385.hostingersite.com/checkout/';
                      }}
                    >
                      Ou passer par la caisse en ligne standard →
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* SerpApi Google Search Big Visual Modal Overlay */}
      {qaMode && qaDrawerOpen && (
        <div className="modal-overlay animate-fade-in" style={{ zIndex: 999999 }} onClick={() => setQaDrawerOpen(false)}>
          <div className="modal-content serpapi-modal-card animate-scale-up" onClick={e => e.stopPropagation()}>
            {/* Header */}
            <div className="serpapi-modal-header">
              <div className="serpapi-modal-title">
                <Sparkles size={20} color="#38bdf8" />
                <span>Photos Officielles SerpApi Google (20 Résultats)</span>
              </div>
              <button className="modal-close-btn" onClick={() => setQaDrawerOpen(false)} title="Fermer">
                <X size={20} />
              </button>
            </div>

            {/* Body */}
            <div className="serpapi-modal-body">
              {/* Search Query Input */}
              <div className="serpapi-query-wrap">
                <input 
                  type="text" 
                  className="serpapi-query-input"
                  value={qaSearchQuery} 
                  onChange={e => setQaSearchQuery(e.target.value)}
                  placeholder="Recherche SerpApi (ex: Nike IH4286-010, Adidas GZ5866)..."
                  onKeyDown={e => {
                    if (e.key === 'Enter') {
                      fetchQaCandidates(selectedProduct, qaSearchQuery);
                    }
                  }}
                />
                <button 
                  className="serpapi-requery-btn"
                  onClick={() => fetchQaCandidates(selectedProduct, qaSearchQuery)}
                  disabled={qaLoading}
                  title="Relancer la recherche Google Images"
                >
                  <RefreshCw size={15} className={qaLoading ? "animate-spin" : ""} />
                  <span>Rechercher</span>
                </button>
              </div>

              {qaLoading ? (
                <div style={{ padding: '5rem 0', textAlign: 'center', color: '#94a3b8' }}>
                  <div style={{ display: 'inline-block', width: 44, height: 44, border: '3px solid rgba(56, 189, 248, 0.2)', borderTopColor: '#38bdf8', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
                  <p style={{ marginTop: '1.25rem', fontSize: '1rem', fontWeight: 700, color: '#e2e8f0' }}>
                    Recherche des 20 photos officielles en cours via SerpApi...
                  </p>
                </div>
              ) : qaCandidates.length === 0 ? (
                <div style={{ padding: '5rem 0', textAlign: 'center', color: '#94a3b8' }}>
                  <p style={{ fontSize: '1rem' }}>Aucune photo candidate trouvée pour cette requête.</p>
                </div>
              ) : (
                <>
                  {/* Navigation and Quick Tools */}
                  <div className="serpapi-nav-bar">
                    <div className="serpapi-page-tabs">
                      <button
                        type="button"
                        className={`serpapi-page-btn ${qaCandidatePage === 1 ? 'active' : ''}`}
                        onClick={() => setQaCandidatePage(1)}
                      >
                        <span>Page 1 (1 - {Math.min(10, qaCandidates.length)})</span>
                      </button>

                      <button
                        type="button"
                        className={`serpapi-page-btn ${qaCandidatePage === 2 ? 'active' : ''}`}
                        onClick={() => setQaCandidatePage(2)}
                        disabled={qaCandidates.length <= 10}
                      >
                        <span>Page 2 (11 - {Math.min(20, qaCandidates.length)})</span>
                      </button>
                    </div>

                    <div className="serpapi-tools-group">
                      <button
                        type="button"
                        className="serpapi-tool-btn"
                        onClick={() => {
                          const startIdx = (qaCandidatePage - 1) * 10;
                          const pageUrls = qaCandidates.slice(startIdx, startIdx + 10).map(c => c.url);
                          setSelectedCandidateUrls(prev => Array.from(new Set([...prev, ...pageUrls])));
                        }}
                      >
                        <Check size={13} />
                        <span>Tout cocher (Page {qaCandidatePage})</span>
                      </button>

                      {selectedCandidateUrls.length > 0 && (
                        <button
                          type="button"
                          className="serpapi-tool-btn"
                          onClick={() => setSelectedCandidateUrls([])}
                        >
                          <X size={13} />
                          <span>Tout décocher</span>
                        </button>
                      )}

                      <div className="serpapi-selection-badge">
                        <span>
                          {selectedCandidateUrls.length > 0 
                            ? `✓ ${selectedCandidateUrls.length} sélectionnée(s)` 
                            : '0 sélectionnée'}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* 10 Choix de la Page Active en GRILLE GÉANTE CLAIRE */}
                  {(() => {
                    const startIdx = (qaCandidatePage - 1) * 10;
                    const pageChoices = qaCandidates.slice(startIdx, startIdx + 10);
                    return (
                      <div className="serpapi-big-grid">
                        {pageChoices.map((cand, idxInPage) => {
                          const globalIdx = startIdx + idxInPage;
                          const isSelected = selectedCandidateUrls.includes(cand.url);
                          return (
                            <div 
                              key={cand.url + '_' + globalIdx}
                              className={`serpapi-choice-card ${isSelected ? 'selected' : ''}`}
                              onClick={() => {
                                setSelectedCandidateUrls(prev => 
                                  prev.includes(cand.url) 
                                    ? prev.filter(u => u !== cand.url) 
                                    : [...prev, cand.url]
                                );
                              }}
                            >
                              <div className="serpapi-choice-top">
                                <div className={`serpapi-choice-checkbox ${isSelected ? 'checked' : ''}`}>
                                  {isSelected && <Check size={13} strokeWidth={3} />}
                                </div>
                                <span className="serpapi-choice-num">#{globalIdx + 1}</span>
                              </div>

                              <div className="serpapi-choice-img-box">
                                <img 
                                  src={cand.thumb_url || cand.url} 
                                  alt={cand.title || `Choix ${globalIdx + 1}`}
                                  className="serpapi-choice-thumb"
                                  onError={(e) => {
                                    if (cand.url && e.target.src !== cand.url) {
                                      e.target.src = cand.url;
                                    }
                                  }}
                                />
                              </div>

                              <span className="serpapi-choice-source" title={cand.source || cand.url}>
                                {cand.source || (cand.url ? cand.url.split('/')[2].replace('www.', '') : '')}
                              </span>

                              <div className="serpapi-choice-btn">
                                {isSelected ? '✓ Sélectionné' : '+ Choisir cette photo'}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    );
                  })()}
                </>
              )}
            </div>

            {/* Footer Submit Bar */}
            <div className="serpapi-modal-footer">
              <button
                type="button"
                className="serpapi-btn-cancel"
                onClick={() => setQaDrawerOpen(false)}
              >
                Fermer
              </button>

              <button
                type="button"
                className="serpapi-btn-submit"
                disabled={selectedCandidateUrls.length === 0 || qaActionLoading}
                onClick={handleSubmitBatchCandidates}
              >
                {qaActionLoading ? (
                  <>
                    <div style={{ display: 'inline-block', width: 18, height: 18, border: '2px solid rgba(255,255,255,0.3)', borderTopColor: '#ffffff', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
                    <span>Ajout & Upload de {selectedCandidateUrls.length} photo(s) au produit...</span>
                  </>
                ) : (
                  <>
                    <Check size={18} strokeWidth={3} />
                    <span>
                      {selectedCandidateUrls.length === 0 
                        ? 'Sélectionnez des photos ci-dessus' 
                        : `Ajouter les ${selectedCandidateUrls.length} photo(s) au produit`}
                    </span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Anomalies Caisse Modal (@CAISSE_ERRORS.txt) */}
      {showAnomaliesModal && (
        <div className="modal-overlay animate-fade-in" style={{ zIndex: 99999 }} onClick={() => setShowAnomaliesModal(false)}>
          <div className="modal-content anomalies-modal-card animate-scale-up" onClick={e => e.stopPropagation()}>
            <div className="anomalies-modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <div className="anomalies-icon-circle">
                  <AlertTriangle size={24} color="#f59e0b" />
                </div>
                <div>
                  <h2 style={{ fontFamily: 'var(--font-athletic)', fontSize: '1.4rem', color: '#fff', margin: 0 }}>
                    REGISTRE DES ANOMALIES CAISSE
                  </h2>
                  <p style={{ margin: '0.2rem 0 0', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    Fichier source: <code>@CAISSE_ERRORS.txt</code> • Articles maintenus en <strong>DRAFT</strong>
                  </p>
                </div>
              </div>
              <button className="modal-close-btn" onClick={() => setShowAnomaliesModal(false)}>
                <X size={20} />
              </button>
            </div>

            {/* Family Tabs & Search */}
            <div className="anomalies-filter-bar">
              <div className="anomalies-tabs">
                {[
                  { id: 'all', label: 'Toutes', count: anomalies.length },
                  ...FAMILIES_19.map(f => ({
                    id: f.id,
                    label: f.label,
                    count: anomalies.filter(a => {
                      const fam = (a.family || '').toLowerCase();
                      return f.keywords.some(k => fam.includes(k)) || fam.includes(f.id) || (f.gestFamily && fam.includes(f.gestFamily.toLowerCase()));
                    }).length
                  }))
                ].map(tab => (
                  <button
                    key={tab.id}
                    className={`anomaly-tab-btn ${anomalyFamilyFilter === tab.id ? 'active' : ''}`}
                    onClick={() => setAnomalyFamilyFilter(tab.id)}
                  >
                    <span>{tab.label}</span>
                    <span className="tab-pill">{tab.count}</span>
                  </button>
                ))}
              </div>

              <div className="anomalies-search-wrap">
                <Search size={14} color="var(--text-muted)" />
                <input
                  type="text"
                  placeholder="Filtrer SKU, raison..."
                  value={anomalySearch}
                  onChange={e => setAnomalySearch(e.target.value)}
                  className="anomalies-search-input"
                />
                {anomalySearch && (
                  <button className="clear-btn" onClick={() => setAnomalySearch('')}>
                    <X size={12} />
                  </button>
                )}
              </div>
            </div>

            {/* Anomalies List */}
            <div className="anomalies-list-container">
              {anomalies
                .filter(a => {
                  if (anomalyFamilyFilter !== 'all') {
                    const famObj = FAMILIES_19.find(f => f.id === anomalyFamilyFilter);
                    if (famObj) {
                      const fam = (a.family || '').toLowerCase();
                      const matches = famObj.keywords.some(k => fam.includes(k)) || fam.includes(famObj.id) || (famObj.gestFamily && fam.includes(famObj.gestFamily.toLowerCase()));
                      if (!matches) return false;
                    }
                  }
                  if (anomalySearch.trim()) {
                    const q = anomalySearch.trim().toLowerCase();
                    return a.sku.toLowerCase().includes(q) ||
                           a.diagnostic.toLowerCase().includes(q) ||
                           a.family.toLowerCase().includes(q) ||
                           (a.details && a.details.toLowerCase().includes(q));
                  }
                  return true;
                })
                .map((a, idx) => (
                  <div key={idx} className="anomaly-card">
                    <div className="anomaly-card-top">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                        <span className="anomaly-sku">{a.sku}</span>
                        <span className="anomaly-family-badge">{a.family}</span>
                      </div>
                      <span className="anomaly-status-badge">🔴 DRAFT</span>
                    </div>

                    <div className="anomaly-diag">
                      <strong>Diagnostic:</strong> {a.diagnostic}
                    </div>

                    {a.details && (
                      <div className="anomaly-details">
                        <strong>Détails:</strong> {a.details}
                      </div>
                    )}

                    {a.action && (
                      <div className="anomaly-action">
                        <strong>Action Caisse:</strong> {a.action}
                      </div>
                    )}
                  </div>
                ))}
            </div>
          </div>
        </div>
      )}

      {/* Footer */}
      <footer className="site-footer">
        <div className="container-max footer-inner">
          <div className="footer-col-main">
            <div className="brand-logo footer-brand" onClick={() => { setSelectedCategory('all'); setSearchQuery(''); }}>
              <img src="/logo.jpg" alt="BEST BRAND" className="brand-logo-img" />
              <h2 className="footer-title">BEST BRAND</h2>
            </div>
            <p className="footer-desc">
              Boutique officielle de streetwear & sportswear haute performance. Articles certifiés authentiques, directement synchronisés avec le système de caisse GestCaisse.
            </p>
          </div>

          <div className="footer-col">
            <h4 className="footer-heading">Collections</h4>
            <p className="footer-link" onClick={() => setSelectedCategory('all')}>Toutes les sorties</p>
            <p className="footer-link" onClick={() => setSelectedCategory('sneakers')}>Sneakers</p>
            <p className="footer-link" onClick={() => setSelectedCategory('t-shirts')}>T-Shirts</p>
            <p className="footer-link" onClick={() => setSelectedCategory('hoodies')}>Hoodies</p>
          </div>

          <div className="footer-col">
            <h4 className="footer-heading">Infrastructure</h4>
            <p>• SMART GestCaisse POS Sync</p>
            <p>• WooCommerce Headless REST API</p>
            <p>• Hostinger Cloud Infrastructure</p>
          </div>
        </div>
      </footer>
      {/* Modal Déverrouillage Admin PIN */}
      {showAdminPinModal && (
        <div className="modal-overlay animate-fade-in" style={{ zIndex: 999999 }} onClick={() => setShowAdminPinModal(false)}>
          <div className="admin-pin-card animate-scale-up" onClick={e => e.stopPropagation()}>
            <div className="admin-pin-header">
              <div className="admin-pin-icon-wrap">
                <Lock size={22} color="#60a5fa" />
              </div>
              <h3>Accès Espace Administrateur</h3>
              <p>Entrez le code secret pour accéder aux retouches directes (Photos, Titres, Prix).</p>
            </div>

            <form onSubmit={handleAdminPinSubmit} className="admin-pin-form">
              <input 
                type="password"
                className="admin-pin-input"
                placeholder="Code PIN (ex: 1234)"
                autoFocus
                value={adminPinInput}
                onChange={e => setAdminPinInput(e.target.value)}
              />
              <div className="admin-pin-actions">
                <button type="button" className="admin-pin-cancel" onClick={() => setShowAdminPinModal(false)}>
                  Annuler
                </button>
                <button type="submit" className="admin-pin-submit">
                  Déverrouiller
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* Modal Arrivage & Sync SmartBase */}
      {syncResultModal && (
        <div className="modal-overlay animate-fade-in" style={{ zIndex: 999997 }} onClick={() => setSyncResultModal(null)}>
          <div className="modal-content animate-scale-up" style={{ maxWidth: '820px', maxHeight: '90vh', overflowY: 'auto', background: '#0f172a', border: '1px solid #334155', borderRadius: '16px', padding: '1.75rem', color: '#f8fafc' }} onClick={e => e.stopPropagation()}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderBottom: '1px solid #1e293b', paddingBottom: '1rem', marginBottom: '1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
                <div style={{ width: 44, height: 44, borderRadius: '50%', background: 'rgba(16, 185, 129, 0.15)', display: 'flex', alignItems: 'center', justifyContent: 'center', border: '1px solid rgba(16, 185, 129, 0.3)' }}>
                  <CheckCircle2 size={24} color="#10b981" />
                </div>
                <div>
                  <h2 style={{ fontSize: '1.35rem', fontWeight: 800, margin: 0, color: '#ffffff' }}>
                    SYNCHRONISATION SMARTBASE RÉUSSIE
                  </h2>
                  <p style={{ margin: '0.2rem 0 0', fontSize: '0.8rem', color: '#94a3b8' }}>
                    Base: <code>C:\SMART gestcaisse\SMARTBASE-2026</code> • Date: {syncResultModal.date_display}
                  </p>
                </div>
              </div>
              <button className="modal-close-btn" onClick={() => setSyncResultModal(null)} style={{ background: 'transparent', border: 'none', color: '#94a3b8', cursor: 'pointer', padding: '0.4rem' }}>
                <X size={22} />
              </button>
            </div>

            {/* KPI Cards */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.85rem', marginBottom: '1.5rem' }}>
              <div style={{ background: '#1e293b', padding: '1rem', borderRadius: '12px', borderLeft: '4px solid #10b981' }}>
                <div style={{ fontSize: '0.75rem', color: '#94a3b8', fontWeight: 600 }}>NOUVEAUX ARTICLES (STOCK &gt;= 1)</div>
                <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#10b981', marginTop: '0.25rem' }}>{syncResultModal.new_articles_in_stock_count}</div>
              </div>
              <div style={{ background: '#1e293b', padding: '1rem', borderRadius: '12px', borderLeft: '4px solid #3b82f6' }}>
                <div style={{ fontSize: '0.75rem', color: '#94a3b8', fontWeight: 600 }}>NOUVEAUX MODÈLES</div>
                <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#3b82f6', marginTop: '0.25rem' }}>{syncResultModal.new_models_count}</div>
              </div>
              <div style={{ background: '#1e293b', padding: '1rem', borderRadius: '12px', borderLeft: '4px solid #06b6d4' }}>
                <div style={{ fontSize: '0.75rem', color: '#94a3b8', fontWeight: 600 }}>SNEAKERS EN STOCK</div>
                <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#06b6d4', marginTop: '0.25rem' }}>{syncResultModal.new_sneakers_articles_count}</div>
              </div>
              <div style={{ background: '#1e293b', padding: '1rem', borderRadius: '12px', borderLeft: '4px solid #f59e0b' }}>
                <div style={{ fontSize: '0.75rem', color: '#94a3b8', fontWeight: 600 }}>NON PUBLIÉS (À SCRAPER)</div>
                <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#f59e0b', marginTop: '0.25rem' }}>{syncResultModal.new_non_pub_count}</div>
              </div>
            </div>

            {/* Excel Download Action Banner */}
            <div style={{ background: 'linear-gradient(135deg, rgba(16, 185, 129, 0.12) 0%, rgba(5, 150, 105, 0.18) 100%)', border: '1px solid rgba(16, 185, 129, 0.35)', borderRadius: '12px', padding: '1.1rem 1.25rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.5rem' }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: '0.95rem', color: '#34d399' }}>
                  📊 Rapport Excel Officiel Généré
                </div>
                <div style={{ fontSize: '0.8rem', color: '#cbd5e1', marginTop: '0.2rem' }}>
                  Format officiel 10 colonnes avec tri Stock &gt;= 1 en haut et couleurs par modèle.
                </div>
              </div>
              <a
                href="/api/smartbase/download_excel"
                download="RAPPORT_ARRIVAGE_SMARTBASE.xlsx"
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  padding: '0.65rem 1.25rem',
                  borderRadius: '10px',
                  background: 'linear-gradient(135deg, #10b981 0%, #059669 100%)',
                  color: '#ffffff',
                  textDecoration: 'none',
                  fontWeight: 700,
                  fontSize: '0.85rem',
                  boxShadow: '0 4px 12px rgba(16, 185, 129, 0.4)',
                  transition: 'transform 0.15s ease'
                }}
              >
                <FileText size={17} />
                <span>Télécharger Rapport Excel (.xlsx)</span>
              </a>
            </div>

            {/* Detected Models List */}
            <div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                <span style={{ fontSize: '0.85rem', fontWeight: 700, color: '#cbd5e1', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                  Aperçu des Nouveautés Détectées ({syncResultModal.new_models?.length || 0} Modèles)
                </span>
                <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
                  Stock Web mis à jour automatiquement
                </span>
              </div>
              <div style={{ maxHeight: '280px', overflowY: 'auto', border: '1px solid #1e293b', borderRadius: '10px', background: '#0b1120' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
                  <thead>
                    <tr style={{ background: '#1e293b', color: '#94a3b8', textAlign: 'left' }}>
                      <th style={{ padding: '0.6rem 0.8rem' }}>Modèle (SKU)</th>
                      <th style={{ padding: '0.6rem 0.8rem' }}>Stock</th>
                      <th style={{ padding: '0.6rem 0.8rem' }}>Tailles</th>
                      <th style={{ padding: '0.6rem 0.8rem' }}>Prix</th>
                      <th style={{ padding: '0.6rem 0.8rem' }}>Statut Web</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(syncResultModal.new_models || []).slice(0, 50).map((m, idx) => (
                      <tr key={idx} style={{ borderBottom: '1px solid #1e293b' }}>
                        <td style={{ padding: '0.55rem 0.8rem', fontWeight: 700, color: '#f8fafc' }}>{m.sku}</td>
                        <td style={{ padding: '0.55rem 0.8rem' }}>
                          <span style={{ padding: '0.2rem 0.5rem', borderRadius: '6px', background: 'rgba(16, 185, 129, 0.15)', color: '#34d399', fontWeight: 700 }}>
                            {m.total_stock} pcs
                          </span>
                        </td>
                        <td style={{ padding: '0.55rem 0.8rem', color: '#cbd5e1' }}>{m.sizes.join(', ')}</td>
                        <td style={{ padding: '0.55rem 0.8rem', fontWeight: 700, color: '#f8fafc' }}>{m.price} MAD</td>
                        <td style={{ padding: '0.55rem 0.8rem' }}>
                          <span style={{
                            padding: '0.2rem 0.55rem',
                            borderRadius: '6px',
                            fontSize: '0.72rem',
                            fontWeight: 700,
                            background: m.web_status === 'PUBLISH' ? 'rgba(59, 130, 246, 0.2)' : m.web_status === 'DRAFT' ? 'rgba(245, 158, 11, 0.2)' : 'rgba(148, 163, 184, 0.15)',
                            color: m.web_status === 'PUBLISH' ? '#60a5fa' : m.web_status === 'DRAFT' ? '#fbbf24' : '#94a3b8'
                          }}>
                            {m.web_status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Modal Footer */}
            <div style={{ marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid #1e293b', display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                className="btn-cancel"
                onClick={() => setSyncResultModal(null)}
                style={{ padding: '0.55rem 1.25rem', borderRadius: '8px', background: '#334155', color: '#fff', border: 'none', fontWeight: 600, cursor: 'pointer' }}
              >
                Fermer
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal Ajouter Nouveau Modèle Manuellement */}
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

                {/* Code-barres GestCaisse */}
                <div>
                  <label className="add-model-label" style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <Barcode size={14} color="#10b981" />
                    4. Code-barres GestCaisse
                  </label>
                  <input 
                    type="text"
                    placeholder="Ex: 9992026193809..."
                    className="add-model-input"
                    value={newModelBarcode}
                    onChange={e => setNewModelBarcode(e.target.value)}
                  />
                </div>

                {/* Statut de Publication */}
                <div>
                  <label className="add-model-label">5. Statut WooCommerce</label>
                  <select 
                    className="add-model-select"
                    value={newModelStatus}
                    onChange={e => setNewModelStatus(e.target.value)}
                  >
                    <option value="publish">En Ligne (PUBLISH)</option>
                    <option value="draft">Brouillon (DRAFT)</option>
                  </select>
                </div>

                {/* Nom / Titre du Modèle */}
                <div className="form-group-full">
                  <label className="add-model-label">6. Titre / Désignation Commerciale *</label>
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
                  <label className="add-model-label">7. Pointures / Tailles Disponibles</label>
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

      {/* Google Lens Camera & Library Picker Modal */}
      {lensPickerOpen && (
        <div className="modal-overlay animate-fade-in" style={{ zIndex: 999999 }} onClick={() => setLensPickerOpen(false)}>
          <div className="lens-picker-card animate-slide-up" onClick={e => e.stopPropagation()}>
            <div className="lens-picker-header">
              <div className="lens-google-badge">
                <span style={{ color: '#4285F4' }}>G</span>
                <span style={{ color: '#EA4335' }}>o</span>
                <span style={{ color: '#FBBC05' }}>o</span>
                <span style={{ color: '#4285F4' }}>g</span>
                <span style={{ color: '#34A853' }}>l</span>
                <span style={{ color: '#EA4335' }}>e</span>
                <span style={{ marginLeft: '4px', fontWeight: 800 }}>Lens</span>
              </div>
              <button className="lens-close-btn" onClick={() => setLensPickerOpen(false)}>
                <X size={20} />
              </button>
            </div>

            {targetProductForLens ? (
              <div className="lens-picker-target-box">
                <div className="lens-target-pill">Corriger photos de l'article :</div>
                <div className="lens-target-title">{targetProductForLens.name}</div>
                <div className="lens-target-sub">SKU: <strong>{targetProductForLens.sku}</strong></div>
              </div>
            ) : (
              <div className="lens-picker-target-box">
                <div className="lens-target-title">Scanner avec Google Lens</div>
                <div className="lens-target-sub">Prenez une photo en direct ou choisissez depuis votre galerie</div>
              </div>
            )}

            {/* Camera Viewfinder View */}
            <div className="lens-viewfinder-box">
              <div className="lens-viewfinder-reticle">
                <div className="reticle-corner top-left"></div>
                <div className="reticle-corner top-right"></div>
                <div className="reticle-corner bottom-left"></div>
                <div className="reticle-corner bottom-right"></div>
                <Camera size={44} className="reticle-icon animate-pulse" />
                <p>Cadrez le produit ou l'étiquette</p>
              </div>

              {/* Controls Bar: Shutter in Center, Gallery / Library on Bottom Right */}
              <div className="lens-camera-controls-bar">
                <div className="lens-ctrl-left">
                  <button 
                    type="button" 
                    className="lens-picker-cancel-btn"
                    onClick={() => setLensPickerOpen(false)}
                  >
                    Annuler
                  </button>
                </div>

                {/* Center: Main Camera Shutter Button */}
                <div className="lens-ctrl-center">
                  <button
                    type="button"
                    className="lens-shutter-btn"
                    onClick={handleTriggerCamera}
                    title="Prendre une photo (Caméra directe)"
                  >
                    <div className="lens-shutter-inner">
                      <Camera size={26} color="#ffffff" />
                    </div>
                  </button>
                  <span className="shutter-caption">Caméra</span>
                </div>

                {/* Bottom Right: Image Library Button ("dak bibleutech dyal image ela limn ta7t") */}
                <div className="lens-ctrl-right">
                  <button
                    type="button"
                    className="lens-library-btn"
                    onClick={handleTriggerGallery}
                    title="Choisir depuis la bibliothèque / galerie de photos"
                  >
                    <div className="lens-library-icon-wrap">
                      <Images size={22} color="#60a5fa" />
                    </div>
                    <span className="library-caption">Galerie</span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Google Lens Loading Overlay */}
      {lensScanning && (
        <div className="lens-loading-overlay animate-fade-in">
          <div className="lens-loading-card">
            <div className="lens-spinner"></div>
            <div className="lens-loading-text">
              <h4>Analyse Google Lens en direct...</h4>
              <p>Recherche du modèle officiel et extraction des 10 angles...</p>
            </div>
          </div>
        </div>
      )}

      {/* Google Lens Multi-Angle Modal */}
      {lensModalOpen && lensResult && (
        <div className="modal-overlay animate-fade-in" style={{ zIndex: 999999 }} onClick={() => setLensModalOpen(false)}>
          <div className="lens-modal-content" onClick={e => e.stopPropagation()}>
            <div className="lens-modal-header">
              <div className="lens-brand-badge-wrap">
                <span className="lens-google-badge">
                  <span style={{ color: '#4285F4' }}>G</span>
                  <span style={{ color: '#EA4335' }}>o</span>
                  <span style={{ color: '#FBBC05' }}>o</span>
                  <span style={{ color: '#4285F4' }}>g</span>
                  <span style={{ color: '#34A853' }}>l</span>
                  <span style={{ color: '#EA4335' }}>e</span>
                  <span style={{ marginLeft: '4px', fontWeight: 800 }}>Lens</span>
                </span>
                <span className="lens-detected-badge">Modèle Détecté</span>
              </div>
              <button className="lens-close-btn" onClick={() => { setLensModalOpen(false); setTargetProductForLens(null); }}>
                <X size={20} />
              </button>
            </div>

            <div className="lens-product-info-box">
              {targetProductForLens && (
                <div className="lens-target-banner">
                  <div className="lens-target-pill">🎯 Article à Corriger :</div>
                  <div className="lens-target-title">{targetProductForLens.name}</div>
                  <div className="lens-target-sub">SKU: <strong>{targetProductForLens.sku}</strong> • {targetProductForLens.images?.length || 0} photo(s) existante(s)</div>
                </div>
              )}
              <h3 className="lens-detected-title">
                {targetProductForLens ? `Détecté par Google Lens : ${lensResult.detected_title || 'Article'}` : (lensResult.detected_title || 'Article Identifié')}
              </h3>
              <div className="lens-meta-chips">
                {lensResult.detected_sku && (
                  <span className="lens-chip-sku">
                    <strong>SKU Détecté:</strong> {lensResult.detected_sku}
                  </span>
                )}
                {lensResult.detected_brand && (
                  <span className="lens-chip-brand">
                    <strong>Marque:</strong> {lensResult.detected_brand}
                  </span>
                )}
                <span className="lens-chip-count">
                  🎯 {lensResult.images?.length || 0} angles distincts (sans doublon)
                </span>
              </div>
            </div>

            <div className="lens-modal-instructions">
              {targetProductForLens ? (
                <span>Sélectionnez les angles pour remplacer ou compléter les photos de ce produit :</span>
              ) : (
                <span>Sélectionnez les angles souhaités pour votre fiche produit :</span>
              )}
            </div>

            <div className="lens-images-grid">
              {(lensResult.images || []).map((img, idx) => {
                const isSelected = lensSelectedImages.includes(img.url);
                return (
                  <div 
                    key={idx} 
                    className={`lens-image-card ${isSelected ? 'selected' : ''}`}
                    onClick={() => {
                      if (isSelected) {
                        setLensSelectedImages(lensSelectedImages.filter(u => u !== img.url));
                      } else {
                        setLensSelectedImages([...lensSelectedImages, img.url]);
                      }
                    }}
                  >
                    <div className="lens-thumb-wrap">
                      <img src={img.url} alt={img.angle} loading="lazy" />
                      <span className="lens-angle-badge">{img.angle}</span>
                      <div className={`lens-checkbox ${isSelected ? 'checked' : ''}`}>
                        {isSelected && <Check size={14} color="#ffffff" strokeWidth={3} />}
                      </div>
                    </div>
                    <div className="lens-card-source">
                      <span>{img.source || 'Boutique Officielle'}</span>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="lens-modal-footer">
              <div className="lens-footer-summary">
                <strong>{lensSelectedImages.length}</strong> / {lensResult.images?.length || 0} photos sélectionnées
                <button 
                  type="button" 
                  className="lens-btn-select-all"
                  onClick={() => {
                    if (lensSelectedImages.length === (lensResult.images?.length || 0)) {
                      setLensSelectedImages([]);
                    } else {
                      setLensSelectedImages((lensResult.images || []).map(i => i.url));
                    }
                  }}
                >
                  {lensSelectedImages.length === (lensResult.images?.length || 0) ? 'Tout désélectionner' : 'Tout sélectionner'}
                </button>
              </div>

              <div className="lens-footer-actions">
                <button 
                  type="button" 
                  className="btn-model-cancel" 
                  onClick={() => { setLensModalOpen(false); setTargetProductForLens(null); }}
                  disabled={lensStudioProcessing}
                >
                  Fermer
                </button>

                {targetProductForLens ? (
                  <>
                    <button 
                      type="button" 
                      className="lens-btn-append"
                      onClick={() => handleReplaceProductImagesWithLens(false)}
                      disabled={lensStudioProcessing || lensSelectedImages.length === 0}
                      title="Ajouter ces angles aux photos actuelles"
                    >
                      <Plus size={16} />
                      <span>Ajouter ({lensSelectedImages.length})</span>
                    </button>
                    <button 
                      type="button" 
                      className="lens-btn-replace"
                      onClick={() => handleReplaceProductImagesWithLens(true)}
                      disabled={lensStudioProcessing || lensSelectedImages.length === 0}
                      title="Remplacer les mauvaises photos par les angles sélectionnés en Studio HD"
                    >
                      {lensStudioProcessing ? (
                        <>Formatage Studio HD...</>
                      ) : (
                        <>
                          <RefreshCw size={16} className={lensStudioProcessing ? "animate-spin" : ""} />
                          <span>🔄 Remplacer les photos ({lensSelectedImages.length}) 🚀</span>
                        </>
                      )}
                    </button>
                  </>
                ) : (
                  <button 
                    type="button" 
                    className="lens-btn-apply"
                    onClick={handleApplyLensToProduct}
                  >
                    <Sparkles size={16} />
                    <span>Créer / Associer Fiche Produit 🚀</span>
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Product Merge / 2-in-1 Modal */}
      {mergeModalOpen && mergeSourceProduct && mergeTargetProduct && (
        <div className="modal-overlay animate-fade-in" style={{ zIndex: 9999999 }} onClick={() => !isMerging && setMergeModalOpen(false)}>
          <div className="merge-modal-container" onClick={e => e.stopPropagation()}>
            <div className="merge-modal-header">
              <div className="merge-modal-title-wrap">
                <div className="merge-icon-badge">
                  <Link2 size={22} color="#10b981" />
                </div>
                <div>
                  <h2 style={{ margin: 0, fontSize: '1.2rem', color: '#ffffff', fontWeight: 800 }}>Fusionner 2 Produits en 1 (2 en 1)</h2>
                  <p style={{ margin: '3px 0 0', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    Regrouper le stock, les tailles, les codes-barres et les photos dans le modèle maître
                  </p>
                </div>
              </div>
              <button className="modal-close-btn" disabled={isMerging} onClick={() => setMergeModalOpen(false)}>
                <X size={20} />
              </button>
            </div>

            <div className="merge-modal-body">
              <div className="merge-comparison-grid">
                {/* SOURCE CARD (To be absorbed & deleted) */}
                <div className="merge-card merge-card-source">
                  <div className="merge-card-header">
                    <span className="merge-badge-source">Produit à fusionner (Sera retiré)</span>
                  </div>
                  <div className="merge-card-content">
                    <img 
                      src={mergeSourceProduct.images[0] || 'https://via.placeholder.com/150'} 
                      alt={mergeSourceProduct.name} 
                      className="merge-card-thumb"
                    />
                    <div className="merge-card-info">
                      <h4 title={mergeSourceProduct.name}>{mergeSourceProduct.name}</h4>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">SKU:</span>
                        <code className="merge-sku-tag">{mergeSourceProduct.sku || 'N/A'}</code>
                      </div>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">Prix:</span>
                        <strong className="merge-price-val">{mergeSourceProduct.price} MAD</strong>
                      </div>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">Stock:</span>
                        <span className="merge-stock-pill">{mergeSourceProduct.stockQty ?? 1} pc(s)</span>
                      </div>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">Tailles:</span>
                        <span>{mergeSourceProduct.sizes?.join(', ') || 'TU'}</span>
                      </div>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">Photos:</span>
                        <span>{mergeSourceProduct.images?.length || 0} photo(s)</span>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="merge-arrow-divider">
                  <div className="merge-arrow-circle">
                    <ArrowRight size={22} color="#10b981" />
                  </div>
                  <span style={{ fontSize: '0.72rem', color: '#10b981', fontWeight: 700, marginTop: '4px' }}>Fusionner dans</span>
                </div>

                {/* TARGET CARD (Master product kept) */}
                <div className="merge-card merge-card-target">
                  <div className="merge-card-header">
                    <span className="merge-badge-target">⭐ Modèle Maître (Conservé en ligne)</span>
                  </div>
                  <div className="merge-card-content">
                    <img 
                      src={mergeTargetProduct.images[0] || 'https://via.placeholder.com/150'} 
                      alt={mergeTargetProduct.name} 
                      className="merge-card-thumb"
                    />
                    <div className="merge-card-info">
                      <h4 title={mergeTargetProduct.name}>{mergeTargetProduct.name}</h4>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">SKU:</span>
                        <code className="merge-sku-tag">{mergeTargetProduct.sku || 'N/A'}</code>
                      </div>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">Prix:</span>
                        <strong className="merge-price-val">{mergeTargetProduct.price} MAD</strong>
                      </div>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">Stock:</span>
                        <span className="merge-stock-pill">{mergeTargetProduct.stockQty ?? 1} pc(s)</span>
                      </div>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">Tailles:</span>
                        <span>{mergeTargetProduct.sizes?.join(', ') || 'TU'}</span>
                      </div>
                      <div className="merge-meta-row">
                        <span className="merge-meta-label">Photos:</span>
                        <span>{mergeTargetProduct.images?.length || 0} photo(s)</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* MERGE CONFIGURATION SECTION */}
              <div className="merge-options-box">
                <h3 style={{ margin: '0 0 10px', fontSize: '0.95rem', color: '#f3f4f6', fontWeight: 800 }}>⚙️ Configuration de la Fusion</h3>
                
                <div className="merge-option-group">
                  <label className="merge-option-label">
                    Titre final du modèle en ligne :
                  </label>
                  <input 
                    type="text" 
                    className="merge-input"
                    value={mergeChosenTitle}
                    onChange={e => setMergeChosenTitle(e.target.value)}
                    placeholder="Nom affiché du produit..."
                  />
                </div>

                <div className="merge-option-group" style={{ marginTop: '12px' }}>
                  <label className="merge-option-label">
                    📷 Choix des Photos (Quelle galerie conserver ?) :
                  </label>
                  <div className="merge-price-pills">
                    <button
                      type="button"
                      className={`merge-price-pill ${mergePhotoChoice === 'target' ? 'active' : ''}`}
                      onClick={() => setMergePhotoChoice('target')}
                      title="Conserver uniquement les photos du modèle maître et supprimer celles de la source"
                    >
                      ⭐ Photos Maître Uniquement ({mergeTargetProduct.images?.length || 0})
                    </button>
                    <button
                      type="button"
                      className={`merge-price-pill ${mergePhotoChoice === 'both' ? 'active' : ''}`}
                      onClick={() => setMergePhotoChoice('both')}
                      title="Combiner toutes les photos des 2 produits"
                    >
                      ➕ Combiner les 2 ({[...new Set([...(mergeTargetProduct.images || []), ...(mergeSourceProduct.images || [])])].length})
                    </button>
                    <button
                      type="button"
                      className={`merge-price-pill ${mergePhotoChoice === 'source' ? 'active' : ''}`}
                      onClick={() => setMergePhotoChoice('source')}
                      title="Conserver uniquement les photos du produit source"
                    >
                      🔄 Photos Source Uniquement ({mergeSourceProduct.images?.length || 0})
                    </button>
                  </div>
                </div>

                <div className="merge-option-group" style={{ marginTop: '12px' }}>
                  <label className="merge-option-label">
                    Prix de vente final :
                  </label>
                  <div className="merge-price-pills">
                    <button
                      type="button"
                      className={`merge-price-pill ${parseFloat(mergeChosenPrice) === parseFloat(mergeTargetProduct.price) ? 'active' : ''}`}
                      onClick={() => setMergeChosenPrice(mergeTargetProduct.price)}
                    >
                      Garder {mergeTargetProduct.price} MAD (Prix Maître)
                    </button>
                    {parseFloat(mergeSourceProduct.price) !== parseFloat(mergeTargetProduct.price) && (
                      <button
                        type="button"
                        className={`merge-price-pill ${parseFloat(mergeChosenPrice) === parseFloat(mergeSourceProduct.price) ? 'active' : ''}`}
                        onClick={() => setMergeChosenPrice(mergeSourceProduct.price)}
                      >
                        Garder {mergeSourceProduct.price} MAD (Prix Source)
                      </button>
                    )}
                    <div className="merge-custom-price-wrap">
                      <input
                        type="number"
                        step="10"
                        className="merge-custom-price-input"
                        value={mergeChosenPrice}
                        onChange={e => setMergeChosenPrice(e.target.value)}
                        placeholder="Personnalisé"
                      />
                      <span>MAD</span>
                    </div>
                  </div>
                </div>

                <div className="merge-summary-preview" style={{ marginTop: '15px' }}>
                  <div className="merge-summary-col">
                    <span className="summary-label">📊 Stock Combiné :</span>
                    <strong className="summary-val" style={{ color: '#10b981' }}>
                      {(parseFloat(mergeTargetProduct.stockQty || 0) || 0) + (parseFloat(mergeSourceProduct.stockQty || 0) || 0) || 2} pièces au total
                    </strong>
                  </div>
                  <div className="merge-summary-col">
                    <span className="summary-label">📷 Photos sélectionnées :</span>
                    <strong className="summary-val" style={{ color: '#38bdf8' }}>
                      {mergePhotoChoice === 'target' 
                        ? `${mergeTargetProduct.images?.length || 0} photos (Maître)` 
                        : (mergePhotoChoice === 'source' 
                            ? `${mergeSourceProduct.images?.length || 0} photos (Source)` 
                            : `${[...new Set([...(mergeTargetProduct.images || []), ...(mergeSourceProduct.images || [])])].length} photos (Combinées)`)}
                    </strong>
                  </div>
                  <div className="merge-summary-col">
                    <span className="summary-label">🏷️ Codes-barres Caisse :</span>
                    <strong className="summary-val">
                      Les 2 références seront liées à ce produit
                    </strong>
                  </div>
                </div>
              </div>
            </div>

            <div className="merge-modal-footer">
              <button 
                type="button"
                className="merge-btn-secondary"
                disabled={isMerging}
                onClick={() => setMergeModalOpen(false)}
              >
                Annuler
              </button>
              <button 
                type="button"
                className="merge-btn-primary"
                disabled={isMerging}
                onClick={handleConfirmMerge}
              >
                {isMerging ? (
                  <>
                    <RefreshCw size={16} className="animate-spin" />
                    <span>Fusion en cours...</span>
                  </>
                ) : (
                  <>
                    <Link2 size={16} />
                    <span>Confirmer la Fusion (2 en 1) 🚀</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
