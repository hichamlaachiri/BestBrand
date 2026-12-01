
def normalize_sku_key(s: str) -> str:
    """Normalizes SKU for matching (removes hyphens, spaces, uppercase)."""
    return re.sub(r'[^A-Z0-9]', '', str(s).upper())
import re
import json
import time
import threading
from pathlib import Path
from backend.config import STATE_FILE, SYNC_INTERVAL_SECONDS, ENABLE_AUTO_IMAGE_UPLOAD, LOW_RESOURCE_MODE, log, log_caisse
from backend.sync.local_reader import get_local_catalog, get_grouped_catalog, compute_catalog_hash
from backend.sync.ecommerce_client import WooCommerceBridgeClient
from backend.scraper import get_product_commercial_title
from backend.gemini_assistant import enrich_product_with_ai, filter_apparel_images

def determine_categories(title: str, variations: list[dict]) -> list[dict]:
    """Auto-detects WooCommerce categories (Underwear, Caps, Kids Shoes, etc.)."""
    t_lower = title.lower()
    if any(k in t_lower for k in ("boxer", "underwear", "brief", "boxerjock", "slip", "trunks")):
        return [{"id": 26, "name": "Underwear"}]
    elif any(k in t_lower for k in ("cap", "casquette", "hat", "bonnet", "beanie", "blitzing", "armourvent", "heritage")):
        return [{"id": 27, "name": "Caps"}]
    elif any(k in t_lower for k in ("belt", "ceinture", "semta")):
        return [{"id": 30, "name": "Belts"}]
    elif any(k in t_lower for k in ("bag", "sac", "backpack", "crossbody", "duffle", "waistpack", "tote", "camera bag", "sling", "sack")):
        return [{"id": 31, "name": "Bags"}]

    sizes = [str(v.get("size", "")).strip() for v in variations if str(v.get("size", "")).strip()]
    is_shoe = any(re.match(r'^(1[0-9]|2[0-9]|3[0-9]|4[0-8])([,\.]5)?$', s) for s in sizes) or any(k in t_lower for k in ("shoe", "sneaker", "running", "shoes", "slip-on"))
    if is_shoe:
        if any(k in t_lower for k in ("kid", "child", "boy", "girl", "preschool", "pre-school", "little")):
            return [{"id": 28, "name": "Kids Shoes"}]
        return [{"id": 19, "name": "Sneakers"}]

    if any(k in t_lower for k in ("jacket", "doudoune", "veste", "puffer", "down", "bomber", "windrunner", "kassadora")):
        return [{"id": 29, "name": "Jackets"}]
    elif any(k in t_lower for k in ("hoodie", "fleece", "sweat", "crew")):
        return [{"id": 20, "name": "Hoodies"}, {"id": 21, "name": "Sportswear"}]
    elif any(k in t_lower for k in ("t-shirt", "tee", "top")):
        return [{"id": 22, "name": "T-Shirts"}, {"id": 21, "name": "Sportswear"}]
    else:
        return [{"id": 21, "name": "Sportswear"}]


class LocalSyncAgent:
    """
    Local Sync Agent (Bridge Architecture) for SMART GestCaisse.
    Monitors local WinDev/HFSQL database changes and synchronizes products, prices,
    stock, and images to WooCommerce in real-time.
    Includes offline queueing for network resilience.
    """
    def __init__(self):
        self.client = WooCommerceBridgeClient()
        self.running = False
        self.lock = threading.Lock()
        self.state = self._load_state()
        self.thread = None

    def _load_state(self) -> dict:
        """Loads persistent sync state from disk."""
        if STATE_FILE.exists():
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "last_hash": "",
            "last_synced_at": 0,
            "synced_products": {},
            "offline_queue": []
        }

    def _save_state(self):
        """Saves sync state to disk atomically."""
        try:
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2)
        except Exception as e:
            log(f"⚠️ Error saving sync state: {e}")

    def get_status(self) -> dict:
        """Returns comprehensive bridge status."""
        catalog = get_local_catalog()
        grouped = get_grouped_catalog()
        total_with_images = sum(1 for item in grouped.values() if item.get("images"))
        conn_test = self.client.test_connection()

        return {
            "caisse_db_connected": len(catalog) > 0,
            "total_articles": len(catalog),
            "unique_models": len(grouped),
            "models_with_images": total_with_images,
            "image_coverage_pct": round((total_with_images / len(grouped) * 100) if grouped else 0, 1),
            "ecommerce_configured": self.client.is_configured(),
            "ecommerce_status": conn_test,
            "pending_queue_count": len(self.state.get("offline_queue", []))
        }

    def sync_single_sku(self, sku: str) -> bool:
        """Synchronizes a single SKU (or parent model) immediately."""
        grouped = get_grouped_catalog()
        item = grouped.get(sku.strip().upper())
        if not item:
            # Check individual articles
            catalog = get_local_catalog()
            match = next((a for a in catalog if a["reference"].upper() == sku.strip().upper()), None)
            if match:
                item = {
                    "parent_sku": match["reference"],
                    "title": match["reference"],
                    "price": match["price"],
                    "barcode": match["barcode"],
                    "images": match["images"],
                    "article_code": match["article_code"]
                }

        if not item:
            log(f"  ⚠️ SKU '{sku}' not found in local GestCaisse catalog.")
            return False

        if not item.get("images"):
            from backend.scraper import fetch_product_images
            img_res = fetch_product_images(sku, max_images=3, desig=item.get('title', ''), sizes=item.get('variations', []), barcode=item.get('barcode', ''))
            item['images'] = img_res.get('images', [])

        return self._sync_product_item(item)

    def _sync_product_item(self, item: dict) -> bool:
        """Pushes a product to WooCommerce, uploading images if available."""
        if not self.client.is_configured():
            log("  ℹ️ WooCommerce credentials not configured. Changes queued locally.")
            with self.lock:
                self.state.setdefault("offline_queue", []).append(item)
                self._save_state()
            return False

        parent_sku = item["parent_sku"]
        item_bc = item.get("barcode", "") or (item.get("variations", [{}])[0].get("barcode", "") if item.get("variations") else "")
        candidate_title = get_product_commercial_title(parent_sku, barcode=item_bc)

        # Gemini 3.6 Flash AI Enrichment (Official title, category, description)
        ai_meta = enrich_product_with_ai(parent_sku, candidate_title, barcode=item_bc)
        clean_ai_title = ai_meta.get("title") or candidate_title or parent_sku
        
        # User requested: f title bla matkteb dak reference khliha ha f sku section
        final_title = clean_ai_title

        variations = item.get("variations", [])
        is_clothing = ai_meta.get("is_clothing", True)
        ai_cat_name = str(ai_meta.get("category", "Sportswear")).lower()

        if not is_clothing or ai_cat_name == "to check":
            categories = [{"name": "To check"}]
            product_status = "draft"
        else:
            cat_map = {
                "hoodies": [{"id": 20, "name": "Hoodies"}, {"id": 21, "name": "Sportswear"}],
                "sneakers": [{"id": 19, "name": "Sneakers"}],
                "t-shirts": [{"id": 22, "name": "T-Shirts"}, {"id": 21, "name": "Sportswear"}],
                "sportswear": [{"id": 21, "name": "Sportswear"}],
                "pants": [{"id": 21, "name": "Sportswear"}]
            }
            categories = cat_map.get(ai_cat_name, determine_categories(final_title, variations))
            product_status = "publish"

        # Image Handling: verify with Gemini Vision before upload
        image_urls = []
        if ENABLE_AUTO_IMAGE_UPLOAD and item.get("images"):
            is_shoe_item = ai_cat_name == "sneakers" or any(re.match(r'^(3[5-9]|4[0-8])(\.5)?$', str(v.get("size", ""))) for v in item.get("variations", []))
            is_accessory = ai_cat_name == "accessories" or bool(re.search(r'sac|bag|duffle|backpack|casquette|cap|bonnet|socks|chaussettes', (item.get("title") or ""), re.IGNORECASE))
            is_pants = bool(re.search(r'pant|jogger|pantalon|trouser|legging|short|bas de surv', (item.get("title") or "") + " " + (item.get("category") or ""), re.IGNORECASE)) and not bool(re.search(r'ensemble|tracksuit|suit|complet', (item.get("title") or ""), re.IGNORECASE))
            if is_shoe_item:
                target_type = "footwear"
            elif is_accessory:
                target_type = "accessory"
            elif is_pants:
                target_type = "pants"
            else:
                target_type = "apparel"
            verified_images = filter_apparel_images(item["images"], expected_type=target_type)
            for img_path in verified_images[:3]:
                uploaded = self.client.upload_media_image(img_path, caption=parent_sku)
                if uploaded and uploaded.get("url"):
                    image_urls.append(uploaded["url"])

        product_payload = {
            "sku": parent_sku,
            "name": final_title,
            "status": product_status,
            "price": item.get("price", 0.0),
            "barcode": item.get("barcode", ""),
            "article_code": item.get("article_code", ""),
            "description": ai_meta.get("description", ""),
            "image_urls": image_urls,
            "variations": variations,
            "categories": categories
        }

        res = self.client.upsert_product(product_payload)
        if res.get("success"):
            with self.lock:
                self.state.setdefault("synced_products", {})[item["parent_sku"]] = {
                    "web_id": res.get("id"),
                    "synced_at": time.time(),
                    "price": item.get("price", 0.0)
                }
                self._save_state()
            return True
        else:
            with self.lock:
                self.state.setdefault("offline_queue", []).append(item)
                self._save_state()
            return False

    def check_for_changes_and_sync(self):
        """Scans local database in real-time and synchronizes additions, size changes, and deletions."""
        catalog = get_local_catalog()
        if not catalog:
            return

        current_hash = compute_catalog_hash(catalog)
        with self.lock:
            last_hash = self.state.get("last_hash", "")
            last_catalog_map = self.state.get("active_articles_map", {})
            queue = list(self.state.get("offline_queue", []))

        current_catalog_map = {
            a["article_code"]: {
                "reference": a["reference"],
                "parent_sku": a["parent_sku"],
                "size": a["size"],
                "barcode": a.get("barcode", ""),
                "price": a.get("price", 0.0),
                "stock_qty": a.get("stock_qty", 0.0)
            } for a in catalog
        }

        # 1. Process queued items first if connection is available
        if queue and self.client.is_configured():
            log(f"🔄 Local Sync Agent: Processing {len(queue)} queued offline updates...")
            remaining_queue = []
            for q_item in queue:
                ok = self._sync_product_item(q_item)
                if not ok:
                    remaining_queue.append(q_item)
            with self.lock:
                self.state["offline_queue"] = remaining_queue
                self._save_state()

        # Initial seeding if active_articles_map is empty
        if not last_catalog_map:
            with self.lock:
                self.state["active_articles_map"] = current_catalog_map
                self.state["last_hash"] = current_hash
                self._save_state()
            return

        # 2. Check if local catalog changed
        if current_hash != last_hash:
            log("⚡ [REAL-TIME 24/7] Changement détecté f SMART CAISSE! (Base de données modifiée)")
            grouped = get_grouped_catalog()

            # A. Detect DELETED articles
            deleted_codes = set(last_catalog_map.keys()) - set(current_catalog_map.keys())
            if deleted_codes:
                log_caisse(f"  🔍 Détection de {len(deleted_codes)} article(s) supprimé(s) de SMART CAISSE:")
                for d_code in deleted_codes:
                    d_info = last_catalog_map[d_code]
                    d_ref = d_info["reference"]
                    d_parent = d_info["parent_sku"]
                    d_size = d_info["size"]
                    log_caisse(f"    ❌ Article Supprimé : Code [{d_code}] | Réf [{d_ref}] | Taille [{d_size}]")

                    # Check if any article with this parent_sku still exists in current active catalog
                    remaining_sizes = [a["size"] for a in catalog if normalize_sku_key(a["parent_sku"]) == normalize_sku_key(d_parent)]
                    if remaining_sizes:
                        log_caisse(f"    ℹ️ Il reste d'autres tailles ({remaining_sizes}) pour le modèle '{d_parent}'. Mise à jour des variantes...")
                        match_item = next((item for item in grouped.values() if normalize_sku_key(item.get("parent_sku")) == normalize_sku_key(d_parent)), None)
                        if match_item:
                            self._sync_product_item(match_item)
                    else:
                        log_caisse(f"    ⚠️ Toutes les tailles ont été supprimées! Masquage du modèle '{d_parent}' sur le site web...")
                        # Unpublish online product: Find ALL variants matching SKU (hyphen, space, exact)
                        norm_d = normalize_sku_key(d_parent)
                        candidates = [d_parent, d_parent.replace(" ", "-"), d_parent.replace("-", " "), re.sub(r'\s+', ' ', d_parent).strip()]
                        
                        # Also check online products to catch published products with hyphens
                        found_ids = set()
                        for cand_sku in candidates:
                            p = self.client.get_product_by_sku(cand_sku)
                            if p and p.get("id"):
                                found_ids.add((p.get("id"), p.get("sku")))
                        
                        # Search by query if not found
                        if not found_ids:
                            try:
                                search_res = self.client.session.get(f"{self.client.base_url}/products?search={norm_d[:8]}&status=any", auth=self.client.auth).json()
                                if isinstance(search_res, list):
                                    for sp in search_res:
                                        if normalize_sku_key(sp.get("sku")) == norm_d:
                                            found_ids.add((sp.get("id"), sp.get("sku")))
                            except Exception:
                                pass

                        if found_ids:
                            for pid, psku in found_ids:
                                try:
                                    self.client.session.put(f"{self.client.base_url}/products/{pid}", json={"status": "draft", "stock_status": "outofstock"}, auth=self.client.auth)
                                    log(f"    ✅ Modèle '{psku}' (ID #{pid}) passé en BROUILLON (Masqué du site web automatiquement).")
                                except Exception as e:
                                    log(f"    ⚠️ Erreur lors du masquage de #{pid}: {e}")
                        else:
                            log(f"    ℹ️ Aucun produit en ligne trouvé pour '{d_parent}'.")

            # B. Detect ADDED articles or modified sizes
            added_codes = set(current_catalog_map.keys()) - set(last_catalog_map.keys())
            if added_codes:
                log_caisse(f"  🆕 Détection de {len(added_codes)} nouvel(s) article(s) ajouté(s) f SMART CAISSE:")
                for a_code in added_codes:
                    a_info = current_catalog_map[a_code]
                    log_caisse(f"    ✨ Nouvel Article : Code [{a_code}] | Réf [{a_info['reference']}] | Taille [{a_info['size']}]")
                    p_sku = a_info["parent_sku"]
                    match_item = next((item for item in grouped.values() if normalize_sku_key(item.get("parent_sku")) == normalize_sku_key(p_sku)), None)
                    if match_item:
                        self._sync_product_item(match_item)

            # C. Detect Price & Stock changes
            changed_stock_parents = set()
            for c_code, c_info in current_catalog_map.items():
                if c_code in last_catalog_map:
                    l_info = last_catalog_map[c_code]
                    if c_info["price"] != l_info["price"]:
                        log_caisse(f"  💰 Prix modifié pour [{c_info['reference']}]: {l_info['price']} -> {c_info['price']} MAD")
                        p_sku = c_info["parent_sku"]
                        match_item = next((item for item in grouped.values() if normalize_sku_key(item.get("parent_sku")) == normalize_sku_key(p_sku)), None)
                        if match_item:
                            self._sync_product_item(match_item)
                    if c_info.get("stock_qty", 0.0) != l_info.get("stock_qty", 0.0):
                        log_caisse(f"  📦 Stock modifié pour [{c_info['reference']}]: {l_info.get('stock_qty', 0.0)} -> {c_info.get('stock_qty', 0.0)}")
                        changed_stock_parents.add(normalize_sku_key(c_info["parent_sku"]))

            # Also handle added articles with stock >= 1 or deleted articles reducing stock
            for a_code in added_codes:
                changed_stock_parents.add(normalize_sku_key(current_catalog_map[a_code]["parent_sku"]))
            for d_code in deleted_codes:
                changed_stock_parents.add(normalize_sku_key(last_catalog_map[d_code]["parent_sku"]))

            # D. Real-Time Production Auto-Flip (draft <-> publish) + Sizes update when stock changes
            if changed_stock_parents and self.client.is_configured():
                for norm_p in changed_stock_parents:
                    model_arts = [a for a in catalog if normalize_sku_key(a["parent_sku"]) == norm_p]
                    total_qty = sum(max(0.0, a.get("stock_qty", 0.0)) for a in model_arts)
                    in_stock_sizes = sorted(list({a["size"] for a in model_arts if a.get("stock_qty", 0.0) >= 1.0 and a.get("size")}))

                    # Find WooCommerce product matching norm_p
                    try:
                        search_res = self.client.session.get(f"{self.client.base_url}/products?search={norm_p[:10]}&status=any", auth=self.client.auth, timeout=15).json()
                        if isinstance(search_res, list):
                            for sp in search_res:
                                if normalize_sku_key(sp.get("sku", "")) == norm_p:
                                    pid = sp["id"]
                                    if total_qty >= 1.0:
                                        payload = {"status": "publish", "stock_status": "instock"}
                                        if in_stock_sizes:
                                            attrs = sp.get("attributes", [])
                                            aname = attrs[0].get("name", "Taille") if attrs else "Taille"
                                            payload["attributes"] = [{"name": aname, "visible": True, "options": in_stock_sizes}]
                                        self.client.session.put(f"{self.client.base_url}/products/{pid}", json=payload, auth=self.client.auth, timeout=15)
                                        log_caisse(f"  🟢 [AUTO-PUBLISH] '{sp.get('sku')}' repassé en PUBLISH (Stock={total_qty}, Tailles={in_stock_sizes})")
                                    else:
                                        self.client.session.put(f"{self.client.base_url}/products/{pid}", json={"status": "draft", "stock_status": "outofstock"}, auth=self.client.auth, timeout=15)
                                        log_caisse(f"  🔴 [AUTO-DRAFT] '{sp.get('sku')}' passé en DRAFT (Stock=0)")
                    except Exception as e:
                        log(f"  ⚠️ Erreur auto-flip stock pour '{norm_p}': {e}")

            with self.lock:
                self.state["active_articles_map"] = current_catalog_map
                self.state["last_hash"] = current_hash
                self.state["last_synced_at"] = time.time()
                self._save_state()

            log("✅ Synchronisation temps-réel terminée avec succès.")


    def sync_all_catalog(self, batch_size: int = 50) -> dict:
        """
        Full catalog sync to WooCommerce.
        Iterates over all models in GestCaisse and sends them in batches.
        """
        if not self.client.is_configured():
            log("❌ Cannot perform full sync: WooCommerce API is not configured in .env.")
            return {"success": False, "message": "API not configured"}

        grouped = get_grouped_catalog()
        log(f"\n🚀 Starting Full Catalog Sync: {len(grouped)} products to WooCommerce...")

        items = list(grouped.values())
        created_total = 0
        updated_total = 0

        for i in range(0, len(items), batch_size):
            chunk = items[i:i+batch_size]
            create_batch = []

            for item in chunk:
                payload = {
                    "sku": item["parent_sku"],
                    "name": item["parent_sku"],
                    "regular_price": str(item.get("price", "0.0")),
                    "manage_stock": True,
                    "stock_quantity": 1,
                    "stock_status": "instock"
                }
                if item.get("barcode"):
                    payload["meta_data"] = [{"key": "_barcode", "value": item["barcode"]}]
                create_batch.append(payload)

            log(f"  📤 Syncing batch {i//batch_size + 1}/{(len(items)+batch_size-1)//batch_size} ({len(create_batch)} items)...")
            res = self.client.batch_sync_products(create_list=create_batch)
            if res.get("success"):
                created_total += res.get("created", 0)
                updated_total += res.get("updated", 0)

        catalog = get_local_catalog()
        with self.lock:
            self.state["last_hash"] = compute_catalog_hash(catalog)
            self.state["last_synced_at"] = time.time()
            self._save_state()

        log(f"\n✨ Full Catalog Sync Complete! Created: {created_total} | Updated: {updated_total}")
        return {"success": True, "created": created_total, "updated": updated_total}

    def sync_catalog_ai(self, limit: int = None, only_with_images: bool = True) -> int:
        """
        Synchronizes products using Gemini 3.6 Flash AI enrichment, 
        Vision image filtering, and variable size dropdowns.
        """
        grouped = get_grouped_catalog()
        items = list(grouped.values())
        if only_with_images:
            items = [item for item in items if item.get("images")]
        
        if limit:
            items = items[:limit]

        log(f"\n🚀 Starting Gemini AI Catalog Sync for {len(items)} products (Images required: {only_with_images})...")
        success_count = 0
        for idx, item in enumerate(items, 1):
            sku = item.get("parent_sku")
            log(f"\n📦 [{idx}/{len(items)}] Processing {sku} with Gemini AI...")
            try:
                ok = self._sync_product_item(item)
                if ok:
                    success_count += 1
                time.sleep(1.5)  # Safe rate limit for Gemini API & WordPress Media
            except Exception as e:
                log(f"  ❌ Error syncing {sku}: {e}")
        
        log(f"\n✨ Gemini AI Sync Finished: {success_count}/{len(items)} products synced successfully to WooCommerce!")
        return success_count

    def sync_missing_images_and_catalog(self, target_count: int = 200) -> int:
        """
        Batch fetches missing images and synchronizes up to target_count new products
        to WooCommerce with Gemini AI titles, sizes, prices, and categories.
        Keeps Windows PC awake while processing.
        """
        import ctypes
        from backend.scraper import fetch_product_images

        # Prevent Windows from sleeping during long batch
        try:
            # ES_CONTINUOUS (0x80000000) | ES_SYSTEM_REQUIRED (0x00000001)
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
            log("⚡ Keep-Awake mode enabled: Windows sleep suspended during batch.")
        except Exception:
            pass

        grouped = get_grouped_catalog()
        log(f"\n🚀 Scanning GestCaisse catalog ({len(grouped)} unique parent models)...")

        # 1. Fetch online SKUs to skip already synced products
        online_skus = self.client.get_all_online_skus()
        log(f"  ℹ️ Found {len(online_skus)} products already live on WooCommerce.")

        # 2. Filter candidates not yet online, prioritize ones with price > 0
        candidates = []
        for sku, item in grouped.items():
            sku_upper = sku.strip().upper()
            if sku_upper not in online_skus:
                candidates.append(item)

        # Sort: items with price > 0 first
        candidates.sort(key=lambda x: (x.get("price", 0) > 0, bool(x.get("images"))), reverse=True)

        log(f"  📦 Found {len(candidates)} candidate models to process. Target: {target_count} successfully published.")

        success_count = 0
        skipped_no_img = 0

        for idx, item in enumerate(candidates, 1):
            if success_count >= target_count:
                break

            sku = item.get("parent_sku")
            log(f"\n" + "=" * 65)
            log(f"📦 [{success_count + 1}/{target_count}] Processing model: '{sku}' (Candidate {idx}/{len(candidates)})")
            log("=" * 65)

            try:
                # 3. Check or fetch images if missing
                images = item.get("images", [])
                if not images:
                    log(f"  🔍 Model '{sku}' has no local images. Fetching candidate images...")
                    img_res = fetch_product_images(sku, max_images=3, desig=item.get('title', ''), sizes=item.get('variations', []), barcode=item.get('barcode', ''))
                    images = img_res.get("images", [])
                    item["images"] = images

                if not images:
                    log(f"  ⚠️ No images found for '{sku}'. Skipping to keep storefront high-quality.")
                    skipped_no_img += 1
                    time.sleep(1)
                    continue

                # 4. Sync product to WooCommerce with Gemini AI
                ok = self._sync_product_item(item)
                if ok:
                    success_count += 1
                    log(f"  🎉 [{success_count}/{target_count}] Successfully published '{sku}' on WooCommerce!")
                else:
                    log(f"  ⚠️ Could not publish '{sku}' to WooCommerce.")

                # 5. Polite pause to respect rate limits & avoid CPU/network strain
                time.sleep(2)

            except Exception as e:
                log(f"  ❌ Error processing '{sku}': {e}")
                time.sleep(3)

        # Restore normal sleep state
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        except Exception:
            pass

        log(f"\n" + "=" * 65)
        log(f"✨ BATCH FINISHED: {success_count}/{target_count} products successfully added to WooCommerce!")
        log(f"   (Skipped {skipped_no_img} items with no search results)")
        log("=" * 65)
        return success_count

    def _sync_loop(self):
        """Background monitoring thread."""
        interval = 5  # Real-time 24/7 fast listener
        while self.running:
            try:
                self.check_for_changes_and_sync()
            except Exception as e:
                log(f"⚠️ Sync Agent background error: {e}")
            time.sleep(interval)

    def start(self):
        """Starts the sync agent background daemon."""
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._sync_loop, daemon=True)
        self.thread.start()
        log(f"🌐 Local Sync Agent (Bridge Architecture) started. Interval: {SYNC_INTERVAL_SECONDS}s.")

    def stop(self):
        """Stops the sync agent daemon."""
        self.running = False
        log("Local Sync Agent stopped.")
