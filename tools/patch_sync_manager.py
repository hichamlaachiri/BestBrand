import re
from pathlib import Path

sync_manager_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\sync_manager.py")
with open(sync_manager_path, "r", encoding="utf-8") as f:
    code = f.read()

# Let's inspect check_for_changes_and_sync
old_sync_logic = '''        # 2. Check if local catalog changed
        if current_hash != last_hash:
            log(f"\\n⚡ Database Change Detected in GestCaisse! (Hash changed)")
            grouped = get_grouped_catalog()
            synced_dict = self.state.get("synced_products", {})

            changed_count = 0
            for parent_sku, model_data in grouped.items():
                last_info = synced_dict.get(parent_sku)
                # If never synced or price changed
                if not last_info or last_info.get("price") != model_data.get("price"):
                    self._sync_product_item(model_data)
                    changed_count += 1

            with self.lock:
                self.state["last_hash"] = current_hash
                self.state["last_synced_at"] = time.time()
                self._save_state()

            log(f"✅ Real-time Sync completed. {changed_count} models updated.")'''

new_sync_logic = '''        # 2. Check if local catalog changed
        if current_hash != last_hash:
            log(f"\\n⚡ Database Change Detected in GestCaisse! (Hash changed)")
            grouped = get_grouped_catalog()
            synced_dict = self.state.get("synced_products", {})

            # A. Detect Deleted Models (Present in synced_products but deleted from GestCaisse)
            deleted_count = 0
            for synced_sku, sync_info in list(synced_dict.items()):
                if synced_sku not in grouped:
                    log(f"  🗑️ Detected deleted model from GestCaisse: '{synced_sku}'. Unpublishing from website...")
                    try:
                        self.client.upsert_product({
                            "sku": synced_sku,
                            "status": "draft",
                            "stock_status": "outofstock"
                        })
                        del synced_dict[synced_sku]
                        deleted_count += 1
                        log(f"  ✅ Product '{synced_sku}' switched to Draft (Hidden from storefront).")
                    except Exception as e:
                        log(f"  ⚠️ Error unpublishing deleted model '{synced_sku}': {e}")

            # B. Detect Additions & Size/Price/Barcode updates
            changed_count = 0
            for parent_sku, model_data in grouped.items():
                last_info = synced_dict.get(parent_sku)
                cur_sizes = sorted([str(v.get("size", "")).strip() for v in model_data.get("variations", []) if str(v.get("size", "")).strip()])
                cur_price = model_data.get("price")

                # Trigger sync if: never synced OR price changed OR sizes/variations added (e.g. added XL)
                is_new = not last_info
                price_changed = last_info and last_info.get("price") != cur_price
                sizes_changed = last_info and last_info.get("sizes") != cur_sizes

                if is_new or price_changed or sizes_changed:
                    if sizes_changed:
                        log(f"  📏 Detected size variation change for '{parent_sku}': {cur_sizes}")
                    elif price_changed:
                        log(f"  💰 Detected price change for '{parent_sku}': {cur_price} MAD")
                    elif is_new:
                        log(f"  🆕 Detected brand new model added in GestCaisse: '{parent_sku}'")

                    ok = self._sync_product_item(model_data)
                    if ok:
                        synced_dict[parent_sku] = {
                            "price": cur_price,
                            "sizes": cur_sizes,
                            "synced_at": time.time()
                        }
                        changed_count += 1

            with self.lock:
                self.state["synced_products"] = synced_dict
                self.state["last_hash"] = current_hash
                self.state["last_synced_at"] = time.time()
                self._save_state()

            log(f"✅ Real-time Sync completed. {changed_count} models updated, {deleted_count} deleted models unpublished.")'''

if old_sync_logic in code:
    code = code.replace(old_sync_logic, new_sync_logic)
    with open(sync_manager_path, "w", encoding="utf-8") as f:
        f.write(code)
    print("Updated sync_manager.py with complete Deletion & Size-addition logic!")
else:
    print("Could not match old_sync_logic pattern in sync_manager.py")
