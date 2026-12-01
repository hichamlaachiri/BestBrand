import json
import re
from pathlib import Path

sync_manager_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\sync_manager.py")
with open(sync_manager_path, "r", encoding="utf-8") as f:
    code = f.read()

# Helper function definition to add if not present
helper_func = '''
def normalize_sku_key(s: str) -> str:
    """Normalizes SKU for matching (removes hyphens, spaces, uppercase)."""
    return re.sub(r'[^A-Z0-9]', '', str(s).upper())
'''

# Replacement for check_for_changes_and_sync
old_check_func_regex = r'    def check_for_changes_and_sync\(self\):.*?(?=\n    def )'

new_check_func = '''    def check_for_changes_and_sync(self):
        """Scans local database in real-time and synchronizes additions, size changes, and deletions."""
        catalog = get_local_catalog()
        if not catalog:
            return

        current_hash = compute_catalog_hash(catalog)
        with self.lock:
            last_hash = self.state.get("last_hash", "")
            queue = list(self.state.get("offline_queue", []))

        # 1. Process queued items first if connection is available
        if queue and self.client.is_configured():
            log(f"\\n🔄 Local Sync Agent: Processing {len(queue)} queued offline updates...")
            remaining_queue = []
            for q_item in queue:
                ok = self._sync_product_item(q_item)
                if not ok:
                    remaining_queue.append(q_item)
            with self.lock:
                self.state["offline_queue"] = remaining_queue
                self._save_state()

        # 2. Check if local catalog changed (Hash changed or first run)
        if current_hash != last_hash:
            log(f"\\n⚡ [REAL-TIME 24/7] Changement détecté f SMART CAISSE! (Base de données modifiée)")
            grouped = get_grouped_catalog()
            synced_dict = self.state.get("synced_products", {})

            # Normalized map of all active models in Caisse right now
            caisse_active_norm = {normalize_sku_key(k): (k, v) for k, v in grouped.items()}

            # A. Detect Deleted Models (Published online on WooCommerce but deleted from Smart Caisse)
            online_skus = self.client.get_all_online_skus()
            deleted_count = 0
            for on_sku in online_skus:
                norm_on = normalize_sku_key(on_sku)
                if norm_on not in caisse_active_norm:
                    # Model has been deleted from Smart Caisse!
                    log(f"  🗑️ SMART CAISSE: Modèle supprime détecté: '{on_sku}'!")
                    log(f"  🌐 WooCommerce: Passage en 'Draft' (Masqué du site en ligne)...")
                    try:
                        self.client.upsert_product({
                            "sku": on_sku,
                            "status": "draft",
                            "stock_status": "outofstock"
                        })
                        if on_sku in synced_dict:
                            del synced_dict[on_sku]
                        deleted_count += 1
                        log(f"  ✅ Succès: Le produit '{on_sku}' a été retiré du site web automatiquement.")
                    except Exception as e:
                        log(f"  ⚠️ Erreur lors du masquage de '{on_sku}': {e}")

            # B. Detect Additions & Size/Price/Barcode updates
            changed_count = 0
            for parent_sku, model_data in grouped.items():
                last_info = synced_dict.get(parent_sku)
                cur_sizes = sorted([str(v.get("size", "")).strip() for v in model_data.get("variations", []) if str(v.get("size", "")).strip()])
                cur_price = model_data.get("price")

                is_new = not last_info
                price_changed = last_info and last_info.get("price") != cur_price
                sizes_changed = last_info and last_info.get("sizes") != cur_sizes

                if is_new or price_changed or sizes_changed:
                    if sizes_changed:
                        log(f"  📏 SMART CAISSE: Tailles modifiées pour '{parent_sku}': {cur_sizes}")
                    elif price_changed:
                        log(f"  💰 SMART CAISSE: Prix modifié pour '{parent_sku}': {cur_price} MAD")
                    elif is_new:
                        log(f"  🆕 SMART CAISSE: Nouveau modèle ajouté: '{parent_sku}'")

                    ok = self._sync_product_item(model_data)
                    if ok:
                        synced_dict[parent_sku] = {
                            "price": cur_price,
                            "sizes": cur_sizes,
                            "synced_at": time.time()
                        }
                        changed_count += 1

            # C. Sync barcodes.json for instant search
            try:
                from pathlib import Path
                bc_file = BASE_DIR / "frontend" / "public" / "barcodes.json"
                if bc_file.parent.exists():
                    all_bcs = {}
                    for p_sku, m_info in grouped.items():
                        norm_p = normalize_sku_key(p_sku)
                        all_bcs[p_sku] = [p_sku]
                        for v in m_info.get("variations", []):
                            bc = v.get("barcode", "").strip()
                            if bc:
                                all_bcs[bc] = p_sku
                    with open(bc_file, "w", encoding="utf-8") as f:
                        json.dump(all_bcs, f)
            except Exception:
                pass

            with self.lock:
                self.state["synced_products"] = synced_dict
                self.state["last_hash"] = current_hash
                self.state["last_synced_at"] = time.time()
                self._save_state()

            log(f"✅ Synchronisation temps-réel terminée: {changed_count} modèles mis à jour, {deleted_count} modèles supprimés masqués.")'''

# Add helper if needed
if "def normalize_sku_key" not in code:
    code = helper_func + code

# Replace check_for_changes_and_sync
new_code, n = re.subn(old_check_func_regex, new_check_func, code, flags=re.DOTALL)
if n > 0:
    # Also adjust sync interval in _sync_loop to 5 seconds
    new_code = new_code.replace(
        "interval = max(60, SYNC_INTERVAL_SECONDS) if LOW_RESOURCE_MODE else SYNC_INTERVAL_SECONDS",
        "interval = 5  # Real-time 24/7 fast listener"
    )
    with open(sync_manager_path, "w", encoding="utf-8") as f:
        f.write(new_code)
    print("Successfully updated sync_manager.py with real-time 24/7 listener!")
else:
    print("Regex replacement failed, n=0")
