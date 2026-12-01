from pathlib import Path
import re

sync_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\backend\sync\sync_manager.py")
with open(sync_path, "r", encoding="utf-8") as f:
    code = f.read()

# Replace the unpublish logic in check_for_changes_and_sync
old_unpublish = '''                        # Unpublish online product
                        target_sku = d_parent
                        # If WooCommerce has a hyphenated version, search for it
                        existing_p = self.client.get_product_by_sku(target_sku)
                        if not existing_p:
                            for cand in [target_sku.replace(" ", "-"), target_sku.replace("-", " ")]:
                                existing_p = self.client.get_product_by_sku(cand)
                                if existing_p:
                                    target_sku = cand
                                    break
                        try:
                            self.client.upsert_product({
                                "sku": target_sku,
                                "status": "draft",
                                "stock_status": "outofstock"
                            })
                            log(f"    ✅ Modèle '{target_sku}' passé en BROUILLON (Masqué du site web automatiquement).")
                        except Exception as e:
                            log(f"    ⚠️ Erreur lors du masquage de '{target_sku}': {e}")'''

new_unpublish = '''                        # Unpublish online product: Find ALL variants matching SKU (hyphen, space, exact)
                        norm_d = normalize_sku_key(d_parent)
                        candidates = [d_parent, d_parent.replace(" ", "-"), d_parent.replace("-", " "), re.sub(r'\\s+', ' ', d_parent).strip()]
                        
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
                            log(f"    ℹ️ Aucun produit en ligne trouvé pour '{d_parent}'.")'''

if old_unpublish in code:
    code = code.replace(old_unpublish, new_unpublish)
    with open(sync_path, "w", encoding="utf-8") as f:
        f.write(code)
    print("Successfully patched sync_manager.py with robust unpublish logic!")
else:
    print("Could not match old_unpublish block")
